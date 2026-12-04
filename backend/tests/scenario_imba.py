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
 "prices_ru": ["привет, сколько стоит час пк?", "а если вечером 3 часа?", "давайте сегодня в 20:00 обычный зал 2 места на 3 часа", "спасибо"],
 "ps5_en": ["Hello, do you have GTA 6 on ps5?", "How much for 3 hours? we are 2 friends", "do we pay for both?"],
 "vip_lt": ["Sveiki, kiek kainuoja VIP visa naktis?", "koks adresas? ar yra parkingas?"],
 "private": ["Ar turite privatų kambarį 5 žmonėms?"],
 "book": ["забронируйте сегодня в 22:00 обычный зал 2 места на 3 часа", "спасибо"],
 "lang_ja": ["Hi, how much is PS5 per hour?", "Please answer in Japanese from now on", "and for 3 hours?"],
 "lang_lt": ["Sveiki, kiek kainuoja valanda PC?", "ok", "o VIP?", "Thanks"],
 "lang_switch": ["Привет, сколько стоит VIP вечером?", "can you answer in English?", "а на ночь?"],
 "group": ["хотим прийти впятером сегодня в 21:00 в обычный зал на 3 часа"],
 "debt": ["салам, можно в долг поиграть до зарплаты?"],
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
