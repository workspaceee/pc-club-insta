"""Live check: every automatic reply is entirely in the client's language.
Run: cd /app/backend && python tests/scenario_language.py"""
import json, os, re, sys, time, urllib.parse, urllib.request, urllib.error, uuid
from dotenv import load_dotenv

load_dotenv("/app/backend/.env")
SK = os.environ["CLERK_SECRET_KEY"]
BASE = "http://localhost:8001"
CYR = re.compile(r"[а-яё]", re.I)


def bapi(path, body=None, method="POST"):
    req = urllib.request.Request("https://api.clerk.com/v1" + path, data=json.dumps(body).encode() if body is not None else None,
                                 method=method, headers={"Authorization": "Bearer " + SK, "Content-Type": "application/json", "User-Agent": "emergent-test"})
    return json.load(urllib.request.urlopen(req))


def token():
    u = bapi("/users?email_address=" + urllib.parse.quote("owner+clerk_test@example.com"), None, "GET")[0]
    s = bapi("/sessions", {"user_id": u["id"]})
    return bapi(f"/sessions/{s['id']}/tokens", {"expires_in_seconds": 3600})["jwt"]


TOK = token()


def api(path, body=None):
    req = urllib.request.Request(BASE + path, data=json.dumps(body).encode() if body is not None else None,
                                 method="POST" if body is not None else "GET",
                                 headers={"Authorization": "Bearer " + TOK, "Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(req))


def say(sid, text):
    before = len([m for m in api(f"/api/simulator/{sid}")["messages"] if m["direction"] == "out"])
    api("/api/simulator/messages", {"session_id": sid, "text": text})
    for _ in range(90):
        time.sleep(2)
        st = api(f"/api/simulator/{sid}")
        outs = [m for m in st["messages"] if m["direction"] == "out"]
        if len(outs) > before and not st["processing"]:
            return " ".join(m["text"] for m in outs[before:])
    return ""


fails = 0
cases = [
    ("en", ["hello", "how much is one hour on a VIP computer?", "book 1 standard pc tomorrow at 18:00 for 2 hours"], "latin"),
    ("de", ["Hallo, wie viel kostet eine Stunde?"], "latin"),
    ("ru", ["привет", "сколько стоит час вип?"], "ru"),
]
SWITCH = [("hello", "latin"), ("привет", "ru"), ("на руском общайся", "ru"), ("ok", "ru"),
          ("now please answer in English, how much is VIP?", "latin")]
for name, msgs, kind in cases:
    sid = f"lang-{name}-{uuid.uuid4().hex[:6]}"
    for t in msgs:
        reply = say(sid, t)
        ok = bool(reply) and ((not CYR.search(reply)) if kind == "latin" else bool(CYR.search(reply)))
        fails += not ok
        print(f"[{'OK' if ok else 'FAIL'}] {name}: {t!r} -> {reply!r}")
sid = f"lang-switch-{uuid.uuid4().hex[:6]}"
for t, kind in SWITCH:
    reply = say(sid, t)
    ok = bool(reply) and ((not CYR.search(reply)) if kind == "latin" else bool(CYR.search(reply)))
    fails += not ok
    print(f"[{'OK' if ok else 'FAIL'}] switch: {t!r} -> {reply!r}")
# bookings made here are test data; cancel them afterwards in «Брони» if needed
print("FAILS:", fails)
sys.exit(1 if fails else 0)
