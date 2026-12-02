"""Collects every Russian UI string: frontend tx("...") keys and backend system texts
(f-strings become {0}, {1} patterns). Output: scripts/keys_front.json, scripts/keys_back.json"""
import ast
import json
import pathlib
import re

ROOT = pathlib.Path("/app")
CYR = re.compile(r"[\u0400-\u04FF]")

front = set()
for f in (ROOT / "frontend/src").rglob("*.ts*"):
    if "components/ui" in str(f):
        continue
    src = f.read_text()
    for m in re.finditer(r'\btx\(("(?:[^"\\]|\\.)*")', src):
        s = json.loads(m.group(1))
        if CYR.search(s):
            front.add(s)

BACK_FILES = [*(ROOT / "backend/api").glob("*.py"), *[ROOT / "backend" / p for p in [
    "services/ai/health.py", "services/ai/llm.py", "services/instagram/client.py", "services/telegram/client.py",
    "services/bookings/service.py", "services/bookings/edit.py", "services/bookings/reminders.py",
    "services/conversations/manage.py", "services/conversations/pipeline.py", "services/conversations/service.py",
    "services/knowledge/rag.py", "tasks/handlers.py", "api/deps.py"]]]


def pattern(node: ast.JoinedStr) -> str:
    out, n = "", 0
    for v in node.values:
        if isinstance(v, ast.Constant):
            out += str(v.value)
        else:
            out += "{%d}" % n
            n += 1
    return out


back = set()
for f in BACK_FILES:
    tree = ast.parse(f.read_text())
    doc_nodes = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and node.body:
            first = node.body[0]
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant):
                doc_nodes.add(id(first.value))
    inner = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.JoinedStr):
            for v in node.values:
                inner.add(id(v))
    for node in ast.walk(tree):
        if isinstance(node, ast.JoinedStr):
            s = pattern(node)
            literal = re.sub(r"\{\d+\}", "", s)
            if len(CYR.findall(literal)) >= 4:
                back.add(s)
        elif isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in doc_nodes and id(node) not in inner:
            if CYR.search(node.value) and len(node.value) < 400:
                back.add(node.value)

(ROOT / "frontend/scripts/keys_front.json").write_text(json.dumps(sorted(front), ensure_ascii=False, indent=0))
(ROOT / "frontend/scripts/keys_back.json").write_text(json.dumps(sorted(back), ensure_ascii=False, indent=0))
print(len(front), len(back))
