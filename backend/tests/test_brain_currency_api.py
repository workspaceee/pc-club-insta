import subprocess, time, requests, uuid, sys
U = "https://emergent-deploy-153--2bdsd1sq.preview.emergentagent.com/api"
T = subprocess.check_output([sys.executable, "tests/clerk_token.py"], cwd="/app/backend").decode().strip()
H = {"Authorization": "Bearer " + T}
res = []
def chk(n, c, extra=""):
    res.append(c); print(("PASS" if c else "FAIL"), n, extra if not c else "")

orig_brain = requests.get(U + "/settings/brain", headers=H).json()
orig_biz = requests.get(U + "/settings/business", headers=H).json()
try:
    r = requests.get(U + "/settings/brain", headers=H); d = r.json()
    toggles = "client_cancel client_modify availability_answers price_quotes thanks_replies offtopic_reply side_answers guard_prices guard_claims guard_contacts guard_loops honest_bot answer_booking_info".split()
    nums = "cancel_min_minutes_before modify_min_minutes_before abuse_handoff_after repeat_handoff_after".split()
    chk("brain GET keys", r.status_code == 200 and all(k in d for k in toggles + nums), str(d))
    r = requests.put(U + "/settings/brain", headers=H, json={"honest_bot": False, "cancel_min_minutes_before": 30, "bogus_key": 1})
    chk("brain PUT", r.status_code == 200, r.text)
    d = requests.get(U + "/settings/brain", headers=H).json()
    chk("brain persisted", d["honest_bot"] is False and d["cancel_min_minutes_before"] == 30 and "bogus_key" not in d, str(d))
    requests.put(U + "/settings/brain", headers=H, json={k: orig_brain[k] for k in orig_brain})
    d = requests.get(U + "/settings/brain", headers=H).json()
    chk("brain restored", d == orig_brain, str(d))

    r = requests.get(U + "/settings/brain/rulebook", headers=H); d = r.json()
    print([ (g.get("key") or g.get("id"), len(g.get("rules", []))) for g in d], list(d[0].keys()))
    chk("rulebook 6 groups", len(d) == 6 and all(g.get("rules") for g in d))
    print("rules total", sum(len(g["rules"]) for g in d))

    r = requests.get(U + "/settings/currencies", headers=H); d = r.json()
    chk("currencies 17", len(d) == 17 and all(k in d[0] for k in ("code", "symbol", "name", "position")), str(len(d)))

    base = {k: v for k, v in orig_biz.items()}
    r = requests.put(U + "/settings/business", headers=H, json={**base, "currency_code": "KZT", "currency": ""})
    chk("KZT put", r.status_code == 200 and r.json().get("currency") == "₸", r.text[:300])
    r = requests.put(U + "/settings/business", headers=H, json={**base, "currency_code": "XXX"})
    chk("XXX 422", r.status_code == 422, str(r.status_code))
    r = requests.put(U + "/settings/business", headers=H, json={**base, "currency_code": "RUB", "currency": "₽", "currency_position": "weird"})
    chk("pos invalid -> after", r.status_code == 200 and r.json().get("currency_position") == "after", r.text[:300])
    r = requests.put(U + "/settings/business", headers=H, json={**base, "price_decimals": 5})
    chk("decimals 5 -> 2", r.status_code == 200 and r.json().get("price_decimals") == 2, r.text[:300])
    r = requests.get(U + "/settings/business", headers=H)
    chk("persist decimals", r.json().get("price_decimals") == 2)

    # simulator thanks
    sid = "TEST_" + uuid.uuid4().hex[:8]
    r = requests.post(U + "/simulator/messages", headers=H, json={"session_id": sid, "text": "спасибо большое!", "external_id": "TEST_ext_" + sid})
    print("sim post", r.status_code, r.text[:200])
    time.sleep(6)
    r = requests.get(U + f"/simulator/{sid}", headers=H); d = r.json()
    print(str(d)[:1500])
    msgs = d.get("messages", [])
    ai = [m for m in msgs if m.get("sender") in ("ai", "bot", "AI") or m.get("role") == "ai"]
    runs = d.get("ai_runs", [])
    chk("thanks reply", bool(runs) and runs[0].get("outcome", {}).get("code") == "thanks", str(runs)[:300])
finally:
    r = requests.put(U + "/settings/business", headers=H, json=orig_biz)
    print("restore biz", r.status_code, r.json().get("currency_code"), r.json().get("currency"), r.json().get("currency_position"), r.json().get("price_decimals"))
    requests.put(U + "/settings/brain", headers=H, json=orig_brain)
print(sum(res), "/", len(res))
