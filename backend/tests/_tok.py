import os, json, urllib.request, urllib.parse
from dotenv import load_dotenv; load_dotenv("/app/backend/.env")
SK = os.environ["CLERK_SECRET_KEY"]
def bapi(path, body=None, method="POST"):
    req = urllib.request.Request("https://api.clerk.com/v1" + path, data=json.dumps(body).encode() if body is not None else None, method=method,
        headers={"Authorization": "Bearer " + SK, "Content-Type": "application/json", "User-Agent": "emergent-test"})
    return json.load(urllib.request.urlopen(req))
def token():
    u = bapi("/users?email_address=" + urllib.parse.quote("owner+clerk_test@example.com"), None, "GET")[0]
    s = bapi("/sessions", {"user_id": u["id"]})
    return bapi(f"/sessions/{s['id']}/tokens", {"expires_in_seconds": 3600})["jwt"]
def ticket():
    u = bapi("/users?email_address=" + urllib.parse.quote("owner+clerk_test@example.com"), None, "GET")[0]
    return bapi("/sign_in_tokens", {"user_id": u["id"], "expires_in_seconds": 900})["token"]
if __name__ == "__main__":
    print(token())
