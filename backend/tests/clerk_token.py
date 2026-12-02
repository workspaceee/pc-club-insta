"""Dev helper: create (or reuse) a Clerk test user and print a fresh session token.
Usage: python tests/clerk_token.py [email]   (preview / development instance only)"""
import json
import os
import sys
import urllib.error
import urllib.request

from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(__file__), "..", ".env"))
SK = os.environ["CLERK_SECRET_KEY"]


def bapi(path, body=None, method="POST"):
    req = urllib.request.Request("https://api.clerk.com/v1" + path, data=json.dumps(body).encode() if body is not None else None,
                                 method=method, headers={"Authorization": "Bearer " + SK, "Content-Type": "application/json",
                                                         "User-Agent": "emergent-test"})
    return json.load(urllib.request.urlopen(req))


def user_for(email):
    found = bapi("/users?email_address=" + urllib.request.quote(email), method="GET")
    if found:
        return found[0]
    return bapi("/users", {"email_address": [email], "password": "Test-pass-12345!", "skip_password_checks": True})


if __name__ == "__main__":
    email = sys.argv[1] if len(sys.argv) > 1 else "owner+clerk_test@example.com"
    u = user_for(email)
    if len(sys.argv) > 2 and sys.argv[2] == "ticket":
        print(bapi("/sign_in_tokens", {"user_id": u["id"], "expires_in_seconds": 3600})["token"])
    else:
        s = bapi("/sessions", {"user_id": u["id"]})
        print(bapi(f"/sessions/{s['id']}/tokens", {"expires_in_seconds": 3600})["jwt"])
