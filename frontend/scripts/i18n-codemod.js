/* One-off codemod: wraps Russian UI strings in tx(...). Run: node scripts/i18n-codemod.js [--dry]
   Splices source by AST positions so formatting is preserved. */
const fs = require("fs");
const path = require("path");
const parser = require("@babel/parser");
const traverse = require("@babel/traverse").default;

const ROOT = path.join(__dirname, "..", "src");
const CYR = /[\u0400-\u04FF]/;
const SKIP_ATTR = new Set(["value", "key", "data-testid", "className", "id", "type", "href", "to", "name", "layoutId", "testId", "lang"]);
const NODE_IDS = /^(children|icon|right|action|footer|sub|hint|title|label|el|node)$/;
const DRY = process.argv.includes("--dry");

function files(dir) {
  return fs.readdirSync(dir, { withFileTypes: true }).flatMap((d) => {
    const p = path.join(dir, d.name);
    if (d.isDirectory()) return p.includes(`${path.sep}components${path.sep}ui`) ? [] : files(p);
    return /\.(tsx|ts)$/.test(d.name) && !/i18n\.ts$/.test(d.name) ? [p] : [];
  });
}

const q = (s) => JSON.stringify(s);
// Russian string literals inside a placeholder expression get their own tx(), except comparisons
const wrapVar = (code) => code.replace(/(===|!==|==|!=)?(\s*)("(?:[^"\\]|\\.)*[\u0400-\u04FF](?:[^"\\]|\\.)*")/g,
  (m, op, sp, lit) => (op ? m : `${sp}tx(${lit})`));
const norm = (s) => s.replace(/\s*\n\s*/g, " ");

function hasJSX(node) {
  let found = false;
  (function walk(n) {
    if (!n || found || typeof n !== "object") return;
    if (n.type && n.type.startsWith("JSX")) { found = true; return; }
    for (const k of Object.keys(n)) if (!["loc", "start", "end", "leadingComments", "trailingComments"].includes(k)) {
      const v = n[k];
      Array.isArray(v) ? v.forEach(walk) : v && typeof v === "object" && v.type && walk(v);
    }
  })(node);
  return found;
}
const simpleExpr = (e) => !hasJSX(e) && !(e.type === "Identifier" && NODE_IDS.test(e.name)) && e.type !== "JSXEmptyExpression";

function insideTx(p) {
  return !!p.findParent((pp) => pp.isCallExpression() && pp.node.callee.type === "Identifier" && pp.node.callee.name === "tx");
}

let total = 0;
for (const file of files(ROOT)) {
  const src = fs.readFileSync(file, "utf8");
  if (!CYR.test(src)) continue;
  const ast = parser.parse(src, { sourceType: "module", plugins: ["typescript", "jsx"] });
  const edits = []; // {start,end,text}
  const covered = []; // ranges already replaced
  const isCovered = (s, e) => covered.some(([a, b]) => s >= a && e <= b);
  const add = (start, end, text) => { if (!isCovered(start, end)) { edits.push({ start, end, text }); covered.push([start, end]); } };

  traverse(ast, {
    // 1) runs of JSX text + simple expressions inside elements -> one tx("… {0} …", [..])
    "JSXElement|JSXFragment"(p) {
      const kids = p.node.children;
      let run = [];
      const flush = () => {
        const textHas = run.some((k) => k.type === "JSXText" && CYR.test(k.value)) || run.some((k) => k.type === "JSXExpressionContainer" && k.expression.type === "StringLiteral" && CYR.test(k.expression.value));
        if (run.length && textHas) {
          // trim leading/trailing whitespace-only text
          while (run.length && run[0].type === "JSXText" && !run[0].value.trim()) run.shift();
          while (run.length && run[run.length - 1].type === "JSXText" && !run[run.length - 1].value.trim()) run.pop();
          if (run.length) {
            let str = "", vars = [], ok = true;
            run.forEach((k, i) => {
              if (k.type === "JSXText") {
                let v = norm(k.value);
                if (i === 0) v = v.replace(/^\s+/, "");
                if (i === run.length - 1) v = v.replace(/\s+$/, "");
                if (/[&{}]/.test(v)) ok = false;
                str += v;
              } else if (k.expression.type === "StringLiteral") str += k.expression.value;
              else { str += `{${vars.length}}`; vars.push(wrapVar(src.slice(k.expression.start, k.expression.end))); }
            });
            if (ok && CYR.test(str)) {
              const first = run[0], last = run[run.length - 1];
              let start = first.start, end = last.end;
              // keep surrounding whitespace of text nodes
              if (first.type === "JSXText") start += first.value.length - first.value.replace(/^\s+/, "").length;
              if (last.type === "JSXText") end -= last.value.length - last.value.replace(/\s+$/, "").length;
              add(start, end, `{tx(${q(str)}${vars.length ? `, [${vars.join(", ")}]` : ""})}`);
            }
          }
        }
        run = [];
      };
      for (const k of kids) {
        if (k.type === "JSXText" || (k.type === "JSXExpressionContainer" && simpleExpr(k.expression))) run.push(k);
        else flush();
      }
      flush();
    },
    StringLiteral(p) {
      const v = p.node.value;
      if (!CYR.test(v) || insideTx(p)) return;
      const par = p.parent;
      if (par.type === "ImportDeclaration" || par.type === "TSLiteralType" || par.type === "SwitchCase") return;
      if ((par.type === "ObjectProperty" || par.type === "ObjectMethod") && par.key === p.node) return;
      if (par.type === "BinaryExpression" && ["===", "!==", "==", "!="].includes(par.operator)) return;
      if (par.type === "CallExpression" && par.callee.type === "MemberExpression" && ["includes", "startsWith", "endsWith", "indexOf"].includes(par.callee.property.name)) return;
      if (par.type === "JSXAttribute") {
        if (SKIP_ATTR.has(par.name.name)) return;
        add(p.node.start, p.node.end, `{tx(${q(v)})}`);
        return;
      }
      if (par.type === "JSXExpressionContainer" && p.parentPath.parent.type !== "JSXAttribute") return; // handled by JSX runs
      if (par.type === "JSXExpressionContainer" && p.parentPath.parent.type === "JSXAttribute" && SKIP_ATTR.has(p.parentPath.parent.name.name)) return;
      add(p.node.start, p.node.end, `tx(${q(v)})`);
    },
    TemplateLiteral(p) {
      const n = p.node;
      if (!n.quasis.some((qq) => CYR.test(qq.value.cooked || "")) || insideTx(p)) return;
      if (p.parent.type === "TaggedTemplateExpression") return;
      const attr = p.findParent((pp) => pp.isJSXAttribute());
      if (attr && SKIP_ATTR.has(attr.node.name.name)) return;
      let str = "";
      const vars = [];
      n.quasis.forEach((qq, i) => {
        str += qq.value.cooked;
        if (i < n.expressions.length) { str += `{${i}}`; vars.push(wrapVar(src.slice(n.expressions[i].start, n.expressions[i].end))); }
      });
      add(n.start, n.end, `tx(${q(str)}${vars.length ? `, [${vars.join(", ")}]` : ""})`);
    },
  });

  if (!edits.length) continue;
  // apply outermost edits only, from the end
  edits.sort((a, b) => a.start - b.start || b.end - a.end);
  const outer = [];
  for (const e of edits) if (!outer.some((o) => e.start >= o.start && e.end <= o.end)) outer.push(e);
  let out = src;
  for (const e of outer.sort((a, b) => b.start - a.start)) out = out.slice(0, e.start) + e.text + out.slice(e.end);
  if (!/from "@\/lib\/i18n"/.test(out)) {
    const imports = [...out.matchAll(/^import [^;]+;\s*$/gm)];
    const last = imports[imports.length - 1];
    const at = last ? last.index + last[0].length : 0;
    out = out.slice(0, at) + `\nimport { tx } from "@/lib/i18n";` + out.slice(at);
  } else if (!/\btx\b[^;]*from "@\/lib\/i18n"/.test(out)) {
    out = out.replace(/import \{([^}]*)\} from "@\/lib\/i18n";/, (m, g) => `import {${g}, tx } from "@/lib/i18n";`);
  }
  total += outer.length;
  console.log(`${path.relative(ROOT, file)}: ${outer.length}`);
  if (!DRY) fs.writeFileSync(file, out);
}
console.log("total", total);
