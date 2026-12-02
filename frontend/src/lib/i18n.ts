/* Panel language (RU / EN), chosen by each person and remembered on this device.
   Source strings are the Russian texts; en.json maps them to English.
   Switching reloads the page so every label (including module-level constants) is rebuilt. */
import EN from "@/lib/en.json";

export type Lang = "ru" | "en";
const KEY = "cb-lang";
export const LANG: Lang = (() => {
  try { return localStorage.getItem(KEY) === "en" ? "en" : "ru"; } catch { return "ru"; }
})();
export const LOCALE = LANG === "en" ? "en-GB" : "ru-RU";
if (typeof document !== "undefined") document.documentElement.lang = LANG;

export function setLang(l: Lang) {
  try { localStorage.setItem(KEY, l); } catch { /* private mode */ }
  window.location.reload();
}

const DICT: Record<string, string> = EN as any;
const fill = (s: string, vars?: any[]) => (vars ? s.replace(/\{(\d+)\}/g, (_, i) => (vars[+i] === false ? "" : vars[+i] ?? "") + "") : s);

// dynamic texts coming from the server ("Ошибка: …") are matched by pattern
const esc = (s: string) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
const PATTERNS: { re: RegExp; en: string }[] = Object.keys(DICT)
  .filter((k) => /\{\d+\}/.test(k))
  .map((k) => ({ re: new RegExp("^" + esc(k).replace(/\\\{(\d+)\\\}/g, "([\\s\\S]*?)") + "$"), en: DICT[k], k }))
  .map(({ re, en, k }) => ({ re, en, order: (k.match(/\{(\d+)\}/g) || []).map((m) => +m.slice(1, -1)) }))
  .map(({ re, en, order }) => ({ re, en: en.replace(/\{(\d+)\}/g, (_, i) => `{${order.indexOf(+i)}}`) }));

/** Translate a panel text. `vars` fill {0}, {1}… placeholders. */
export function tx(s: string, vars?: any[]): string {
  if (LANG === "ru" || typeof s !== "string") return fill(s, vars);
  const hit = DICT[s];
  if (hit) return fill(hit, vars);
  const trimmed = s.trim();
  if (trimmed !== s && DICT[trimmed]) return s.replace(trimmed, DICT[trimmed]);
  if (!vars) {
    for (const p of PATTERNS) {
      const m = s.match(p.re);
      if (m) return fill(p.en, m.slice(1).map((v) => tx(v)));
    }
  }
  return fill(s, vars);
}
