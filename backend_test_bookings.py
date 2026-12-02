import os, subprocess, sys, time, uuid, requests
from datetime import datetime, timedelta

BASE = [l.split("=", 1)[1].strip() for l in open("/app/frontend/.env") if l.startswith("REACT_APP_BACKEND_URL")][0]
CRON = [l.split("=", 1)[1].strip().strip('"') for l in open("/app/backend/.env") if l.startswith("WEBHOOK_CRON_SECRET")][0]
tok = subprocess.run(["python", "tests/clerk_token.py"], cwd="/app/backend", capture_output=True, text=True).stdout.strip().splitlines()[-1]
H = {"Authorization": f"Bearer {tok}"}
res = []
created = []


def chk(name, ok, extra=""):
    res.append(ok)
    print(("PASS " if ok else "FAIL ") + name, extra if not ok else "")


def api(m, p, **kw):
    return requests.request(m, BASE + "/api" + p, headers=kw.pop("headers", H), timeout=60, **kw)


cats = api("GET", "/categories").json()
print([(c["name"], c["capacity"], c.get("active")) for c in cats])
vip = next((c for c in cats if "VIP" in c["name"]), cats[0])
other = next(c for c in cats if c["id"] != vip["id"])
cap = vip["capacity"]
day = (datetime.now() + timedelta(days=20)).strftime("%Y-%m-%d")

# create
r = api("POST", "/bookings", json=dict(category_id=vip["id"], quantity=3, date=day, start_time="14:00", duration_minutes=120,
                                       customer_name="TEST_edit", customer_contact="+70000000000", note="TEST_", status="confirmed"))
chk("create", r.status_code == 200, r.text)
b = r.json(); bid = b["id"]; created.append(bid)
base = dict(category_id=vip["id"], quantity=3, date=day, start_time="14:00", duration_minutes=120, customer_name="TEST_edit",
            customer_contact="+70000000000", note="TEST_", status="confirmed", notify_client=False)

# 401
chk("PUT no token 401", requests.put(f"{BASE}/api/bookings/{bid}", json=base).status_code == 401)
# self-exclusion 3 -> cap
r = api("PUT", f"/bookings/{bid}", json={**base, "quantity": cap})
chk(f"edit to full capacity {cap} (self excluded)", r.status_code == 200, r.text)
if r.status_code == 200:
    j = r.json()
    chk("response keys", all(k in j for k in ("warnings", "changes", "notified")) and j["quantity"] == cap, str(j))
# over capacity
r = api("PUT", f"/bookings/{bid}", json={**base, "quantity": cap + 1})
chk("over capacity 409 code=capacity", r.status_code == 409 and r.json()["detail"]["code"] == "capacity", r.text)
# estimated_total recompute
r = api("PUT", f"/bookings/{bid}", json={**base, "quantity": 2, "duration_minutes": 60})
j = r.json()
chk("edit 2 seats 60min", r.status_code == 200 and j["duration_minutes"] == 60 and j["quantity"] == 2, r.text)
t1 = j.get("estimated_total")
r = api("PUT", f"/bookings/{bid}", json={**base, "quantity": 2, "duration_minutes": 180})
t2 = r.json().get("estimated_total")
print("estimated totals 60min/180min:", t1, t2)
chk("estimated_total recomputed (changes with duration)", t1 is not None and t2 is not None and t2 != t1)
# overbooking vs other booking
r2 = api("POST", "/bookings", json=dict(category_id=vip["id"], quantity=cap, date=day, start_time="20:00", duration_minutes=60,
                                        customer_name="TEST_other", status="confirmed"))
if r2.status_code == 200:
    oid = r2.json()["id"]; created.append(oid)
    r = api("PUT", f"/bookings/{bid}", json={**base, "start_time": "19:30", "duration_minutes": 60, "quantity": 1})
    chk("overbooking 409 unavailable", r.status_code == 409 and r.json()["detail"]["code"] == "unavailable", r.text)
    # availability with exclude_id
    q = dict(category_id=vip["id"], date=day, start_time="20:00", duration_minutes=60, quantity=2)
    a = api("GET", "/bookings/availability", params=q).json()
    chk("availability free=0 w/o exclude", a["free"] == 0 and "estimated_total" in a, str(a))
    a2 = api("GET", "/bookings/availability", params={**q, "exclude_id": oid}).json()
    chk("availability exclude_id frees", a2["free"] == cap, str(a2))
else:
    chk("create full-cap other booking", False, r2.text)
# out-of-hours warning
r = api("PUT", f"/bookings/{bid}", json={**base, "start_time": "03:00", "duration_minutes": 60, "quantity": 1})
chk("out of hours -> 200 + warnings", r.status_code == 200 and len(r.json()["warnings"]) > 0, r.text)
# reset reminder/late on time change
chk("time change resets reminder_state/late_eta", r.json().get("reminder_state") in (None,) and r.json().get("late_eta") in (None,))
# category change
r = api("PUT", f"/bookings/{bid}", json={**base, "category_id": other["id"], "quantity": 1})
chk("category change", r.status_code == 200 and r.json()["category_id"] == other["id"] and any("категория" in c for c in r.json()["changes"]), r.text)
# invalid
chk("bad status 422", api("PUT", f"/bookings/{bid}", json={**base, "status": "zzz"}).status_code == 422)
chk("bad date 422", api("PUT", f"/bookings/{bid}", json={**base, "date": "bad"}).status_code == 422)
chk("404 unknown", api("PUT", "/bookings/nope", json=base).status_code == 404)
chk("bad category 404", api("PUT", f"/bookings/{bid}", json={**base, "category_id": "nope"}).status_code == 404)
# cancel via PUT frees seats
r = api("PUT", f"/bookings/{bid}", json={**base, "status": "cancelled", "category_id": vip["id"], "quantity": 1})
chk("cancel via PUT", r.status_code == 200 and r.json()["status"] == "cancelled", r.text)
lst = api("GET", "/bookings", params={"date": day}).json()
chk("list contains with estimated_total number", all(isinstance(x.get("estimated_total"), (int, float)) for x in lst if x["id"] in created), str([x.get("estimated_total") for x in lst]))
# persistence
g = [x for x in lst if x["id"] == bid]
chk("persisted cancelled", g and g[0]["status"] == "cancelled")
# patch
r = api("PATCH", f"/bookings/{oid}", json={"status": "cancelled"}) if r2.status_code == 200 else None
chk("PATCH cancel", r is not None and r.status_code == 200)
# remind on manual booking w/o conversation -> 409
chk("remind manual -> 409", api("POST", f"/bookings/{bid}/remind").status_code == 409)

# cron
chk("cron no auth 401", requests.post(f"{BASE}/api/cron/reminders").status_code == 401)
chk("cron bad auth 401", requests.post(f"{BASE}/api/cron/reminders", headers={"Authorization": "Bearer x"}).status_code == 401)
r = requests.post(f"{BASE}/api/cron/reminders", headers={"Authorization": f"Bearer {CRON}"}, json={})
chk("cron ok", r.status_code == 200 and r.json().get("accepted") is True, r.text)

# settings reads
for p in ("/settings/booking_rules", "/settings/templates", "/settings/risk"):
    rr = api("GET", p)
    print(p, rr.status_code, rr.text[:300])

# conversation flow via simulator
sid = "TEST_" + uuid.uuid4().hex[:8]
r = api("POST", "/simulator/messages", json={"session_id": sid, "text": "Привет, какие у вас цены?"})
chk("sim send", r.status_code == 200, r.text)
cid = r.json()["conversation_id"]
for _ in range(20):
    time.sleep(2)
    s = api("GET", f"/simulator/{sid}").json()
    if not s["processing"] and any(m["direction"] == "out" for m in s["messages"]):
        break
chk("AI replied", any(m["direction"] == "out" for m in s["messages"]))
r = api("POST", f"/conversations/{cid}/reply", json={"text": "TEST_ Менеджер отвечает"})
chk("manager reply", r.status_code == 200, r.text)
s = api("GET", f"/conversations/{cid}").json()
print("status after reply:", str(s)[:200])
n_out = len([m for m in api("GET", f"/simulator/{sid}").json()["messages"] if m["direction"] == "out"])
api("POST", "/simulator/messages", json={"session_id": sid, "text": "А круглосуточно работаете?"})
time.sleep(8)
s = api("GET", f"/simulator/{sid}").json()
n_out2 = len([m for m in s["messages"] if m["direction"] == "out"])
chk("AI silent while human active", n_out2 == n_out, f"{n_out}->{n_out2}")
chk("conv status human", s["conversation"]["status"] in ("human_active",) or "human" in s["conversation"]["status"], s["conversation"]["status"])
r = api("POST", f"/conversations/{cid}/resume", json={"answer_pending": True})
chk("resume answer", r.status_code == 200 and r.json().get("answering", 0) >= 1, r.text[:300])
for _ in range(20):
    time.sleep(2)
    s = api("GET", f"/simulator/{sid}").json()
    if len([m for m in s["messages"] if m["direction"] == "out"]) > n_out2 and not s["processing"]:
        break
chk("AI answered pending after resume", len([m for m in s["messages"] if m["direction"] == "out"]) > n_out2)
print("RESULT", sum(res), "/", len(res), "created", created, "sim", sid)
