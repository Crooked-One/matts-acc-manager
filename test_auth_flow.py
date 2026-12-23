"""End-to-end check of the login flow, from the first sign-in on. It chooses a password for the
dev server, so delete ./data/auth.json first. Run with the dev server up:
    python test_auth_flow.py
"""
import os
import httpx

BASE = "http://localhost:8383"


def main():
    # 1. Unauthenticated visit lands on the login page
    client = httpx.Client(base_url=BASE, follow_redirects=True)
    r = client.get("/")
    print(f"1. Unauth GET /            -> {r.status_code} | login page: {'login-card' in r.text}")

    # 2. Unauthenticated API call gets a 401
    anon = httpx.Client(base_url=BASE, follow_redirects=True)
    r = anon.get("/api/status")
    print(f"2. Unauth GET /api/status  -> {r.status_code}")

    # 3. Login with the defaults leads to the page that asks for a new password
    r = client.post("/login", data={"username": "admin", "password": "admin"})
    print(f"3. POST /login admin/admin -> {r.status_code} | new password page: {'Choose a new password' in r.text}")

    # 4. Nothing else works before that
    r = client.get("/api/auth/me")
    print(f"4. GET /api/auth/me        -> {r.status_code} {r.text}")

    # 5. Choose the password
    r = client.post("/api/auth/first-password", json={
        "new_password": "racecar99",
        "confirm_password": "racecar99",
    })
    print(f"5. POST first-password     -> {r.text} | now signed in: {client.get('/api/auth/me').text}")

    # 6. The password file is persisted to the data dir
    print(f"6. auth.json created: {os.path.exists('./data/auth.json')}")

    # 7. Sign out, then sign back in with the NEW password
    client.get("/logout")
    fresh = httpx.Client(base_url=BASE, follow_redirects=True)
    r = fresh.post("/login", data={"username": "admin", "password": "racecar99"})
    print(f"7. Re-login with new pass  -> {r.status_code} | dashboard: {'Dashboard' in r.text}")

    # 8. A wrong password bounces back to the login page
    wrong = httpx.Client(base_url=BASE, follow_redirects=True)
    r = wrong.post("/login", data={"username": "admin", "password": "nope"})
    print(f"8. Wrong password          -> back to login: {'login-card' in r.text}")


if __name__ == "__main__":
    main()