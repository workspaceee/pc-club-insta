"""Dev helper: replay a client dialogue through the simulator and print AI replies.
Usage: python tests/scenario_chat.py  (uses a fresh Clerk test session token)"""
import json, subprocess, sys, time, urllib.request
B = "http://localhost:8001/api"
T = subprocess.check_output([sys.executable, "tests/clerk_token.py"]).decode().strip().splitlines()[-1]
def call(m, p, d=None):
    r = urllib.request.Request(B + p, data=json.dumps(d).encode() if d else None, method=m,
                               headers={"Authorization": "Bearer " + T, "Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(r))
SCRIPTS = {
 "night": ["здраствуете работаете?", "подскажите цены", "А что выгоднее на ночь", "да", "сегодня на 22:00 на", "Хорошо услышал спасибо", "2 места",
           "давайте мы будем играть с 23:00 до 2 ночи в випке 2 места на 22:00", "с 23"],
 "replace": ["забронируй 2 стандартных компа сегодня с 20:00 на 2 часа", "ой давайте лучше в випке, то же время", "спасибо"],
 "fit": ["хочу випку 1 место сегодня с 3 ночи на 5 часов", "да давайте"],
}
for name in (sys.argv[1:] or SCRIPTS):
    sid = f"scn-{name}-{int(time.time())}"
    print(f"===== {name}")
    for t in SCRIPTS[name]:
        call("POST", "/simulator/messages", {"session_id": sid, "text": t, "external_id": f"m-{time.time()}"})
        n0 = None
        for _ in range(60):
            time.sleep(2); s = call("GET", f"/simulator/{sid}")
            if not s.get("processing") and s["messages"][-1]["direction"] == "out": break
        r = s["ai_runs"][0]["outcome"] if s["ai_runs"] else {}
        print(f"> {t}\n< [{r.get('kind')}/{r.get('code')}] {s['messages'][-1]['text']}\n")
    conv = call("GET", f"/conversations/{s['conversation']['id']}")
    for b in conv["bookings"]:
        print("booking:", b["category_name"], b["quantity"], b["start_local"], b["end_local"], b["status"])
        call("PATCH", f"/bookings/{b['id']}", {"status": "cancelled"})
