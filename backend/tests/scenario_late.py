"""Dev helper: booking soon -> reminder cron -> client is late (hold) -> later (shift). Cancels its bookings at the end."""
import json, os, subprocess, sys, time, urllib.request
from datetime import timedelta
sys.path.insert(0, ".")
from dotenv import load_dotenv; load_dotenv(".env")
from services.bookings import service as bk
B = "http://localhost:8001/api"
T = subprocess.check_output([sys.executable, "tests/clerk_token.py"]).decode().strip().splitlines()[-1]
def call(m, p, d=None, tok=None):
    r = urllib.request.Request(B + p, data=json.dumps(d).encode() if d is not None else None, method=m,
                               headers={"Authorization": "Bearer " + (tok or T), "Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(r))
rules = call("GET", "/settings/booking_rules")
now = bk.club_now(rules["timezone"]); st = now + timedelta(minutes=40); st = st.replace(minute=(st.minute // 30) * 30)
if st <= now + timedelta(minutes=int(rules.get("min_lead_minutes", 0))): st += timedelta(minutes=30)
sid = f"late-{int(time.time())}"
def say(t):
    call("POST", "/simulator/messages", {"session_id": sid, "text": t, "external_id": f"m-{time.time()}"})
    for _ in range(60):
        time.sleep(2); s = call("GET", f"/simulator/{sid}")
        if not s.get("processing") and s["messages"][-1]["direction"] == "out": break
    r = s["ai_runs"][0]["outcome"] if s["ai_runs"] else {}
    print(f"> {t}\n< [{r.get('kind')}/{r.get('code')}] {s['messages'][-1]['text']}\n"); return s
s = say(f"забронируй 1 стандартный комп сегодня на {st:%H:%M} на 2 часа")
time.sleep(1)
print("cron:", call("POST", "/cron/reminders", {"run_id": sid}, tok=os.environ["WEBHOOK_CRON_SECRET"]))
time.sleep(4); s = call("GET", f"/simulator/{sid}"); print("last msg:", s["messages"][-1]["kind"], "|", s["messages"][-1]["text"], "\n")
say("опаздываю минут на 10, пробки")
say("ой, буду только через час")
conv = call("GET", f"/conversations/{s['conversation']['id']}")
for b in conv["bookings"]:
    print("booking:", b["start_local"], b["end_local"], b.get("late_eta"), b.get("reminder_state"), b["status"])
    call("PATCH", f"/bookings/{b['id']}", {"status": "cancelled"})
