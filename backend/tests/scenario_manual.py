"""Dev helper: handoff -> manager replies from panel -> client writes -> return to AI answering pending."""
import json, subprocess, sys, time, urllib.request
B = "http://localhost:8001/api"
T = subprocess.check_output([sys.executable, "tests/clerk_token.py"]).decode().strip().splitlines()[-1]
def call(m, p, d=None):
    r = urllib.request.Request(B + p, data=json.dumps(d).encode() if d is not None else None, method=m,
                               headers={"Authorization": "Bearer " + T, "Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(r))
sid = f"man-{int(time.time())}"
def wait():
    for _ in range(60):
        time.sleep(2); s = call("GET", f"/simulator/{sid}")
        if not s.get("processing"): return s
def say(t):
    call("POST", "/simulator/messages", {"session_id": sid, "text": t, "external_id": f"m-{time.time()}"}); time.sleep(2); return wait()
s = say("позовите администратора пожалуйста"); cid = s["conversation"]["id"]; print("status:", s["conversation"]["status"])
print("reply:", call("POST", f"/conversations/{cid}/reply", {"text": "Здравствуйте, это Иван, менеджер. Чем помочь?"})["state"])
s = say("сколько стоит час на PS5?"); print("status:", s["conversation"]["status"], "| last:", s["messages"][-1]["direction"], s["messages"][-1].get("processing"))
print("resume:", call("POST", f"/conversations/{cid}/resume", {"answer_pending": True})["answering"])
time.sleep(3); s = wait(); print("status:", s["conversation"]["status"], "| AI:", s["messages"][-1]["sender"], s["messages"][-1]["text"])
