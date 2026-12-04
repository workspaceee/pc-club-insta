"""Dev helper: AI booking -> pending -> staff decision (panel or Telegram button webhook) -> receipt to the client.
Usage: python tests/scenario_confirm.py [panel|telegram|cancel]"""
import json, subprocess, sys, time, urllib.request, asyncio, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
B = "http://localhost:8001/api"
T = subprocess.check_output([sys.executable, "tests/clerk_token.py"]).decode().strip().splitlines()[-1]
def call(m, p, d=None, headers=None):
    r = urllib.request.Request(B + p, data=json.dumps(d).encode() if d is not None else None, method=m,
                               headers={"Authorization": "Bearer " + T, "Content-Type": "application/json", **(headers or {})})
    raw = urllib.request.urlopen(r).read()
    try:
        return json.loads(raw)
    except ValueError:
        return raw
mode = (sys.argv[1:] or ["panel"])[0]
sid = f"scn-confirm-{mode}-{int(time.time())}"
def say(t):
    call("POST", "/simulator/messages", {"session_id": sid, "text": t, "external_id": f"m-{time.time()}"})
    for _ in range(60):
        time.sleep(2); s = call("GET", f"/simulator/{sid}")
        if not s.get("processing") and s["messages"][-1]["direction"] == "out": break
    print(f"> {t}\n< {s['messages'][-1]['text']}\n")
    return s
s = say("Sveiki, norėčiau rezervuoti VIP 2 vietas rytoj 18:00 3 valandoms")
conv = call("GET", f"/conversations/{s['conversation']['id']}")
b = [x for x in conv["bookings"] if x["status"] == "pending"]
assert b, "no pending booking"
b = b[0]
print("pending:", b["code"], b["category_name"], b["start_local"], b.get("estimated_total"))
if mode == "telegram":
    from dotenv import load_dotenv; load_dotenv(".env")
    from motor.motor_asyncio import AsyncIOMotorClient
    db = AsyncIOMotorClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
    async def prep():
        await db.settings.update_one({"_id": "telegram"}, {"$set": {"webhook_secret": "test-secret", "chat_id": "-100777"}}, upsert=True)
    asyncio.run(prep())
    upd = {"update_id": 1, "callback_query": {"id": "cb1", "from": {"id": 5, "username": "karolis"}, "data": f"bk:ok:{b['id']}",
                                              "message": {"message_id": 10, "chat": {"id": -100777}}}}
    bad = urllib.request.Request(B + "/telegram/webhook", data=json.dumps(upd).encode(), method="POST", headers={"Content-Type": "application/json"})
    try:
        urllib.request.urlopen(bad); print("!! webhook accepted without secret")
    except urllib.error.HTTPError as e:
        print("no secret ->", e.code)
    print("press 1:", call("POST", "/telegram/webhook", upd, {"X-Telegram-Bot-Api-Secret-Token": "test-secret"}))
    print("press 2:", call("POST", "/telegram/webhook", upd, {"X-Telegram-Bot-Api-Secret-Token": "test-secret"}))
elif mode == "cancel":
    print(call("PATCH", f"/bookings/{b['id']}", {"status": "cancelled"})["status"])
else:
    print(call("PATCH", f"/bookings/{b['id']}", {"status": "confirmed"})["status"])
time.sleep(8)
s = call("GET", f"/simulator/{sid}")
for m in s["messages"][-2:]:
    print(m["direction"], m.get("kind"), "|", m["text"], "|", m.get("attachments"))
conv = call("GET", f"/conversations/{s['conversation']['id']}")
for x in conv["bookings"]:
    print("booking:", x["code"], x["status"], x.get("decided_by"), x.get("decided_via"), x.get("receipt_lang"), x.get("receipt_token"))
    if x["status"] != "cancelled":
        call("PATCH", f"/bookings/{x['id']}", {"status": "cancelled"})
