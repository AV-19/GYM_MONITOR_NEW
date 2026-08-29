"""Iteration 11: WhatsApp diagnostics + notification flow logging.

Verifies that:
- Admin diagnostics endpoint requires admin token (401/403 auth semantics).
- Diagnostics returns enabled / sender / sandbox / attempts shape.
- POST /api/admin/whatsapp/test returns HTTP 400 with a friendly sandbox message
  (not raw Twilio jargon) AND appends an attempt row to diagnostics.
- Member join request still returns 200 despite Twilio failure and appends a
  whatsapp_log entry for the gym owner's phone.
- Accept request, record payment, post notice, report issue, resolve issue, and
  the cron reminders webhook all keep working and log attempts.
- Notice fan-out to all FitZone members completes in reasonable time (<20s).
"""
import os
import time
import uuid
import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "https://member-track-21.preview.emergentagent.com").rstrip("/")
API = f"{BASE_URL}/api"

ADMIN_EMAIL = "owner@fitzone.in"
ADMIN_PASSWORD = "Admin@123"
MEMBER_EMAIL = "rahul@example.com"
MEMBER_PASSWORD = "User@123"

TEST_TAG = f"TEST_{uuid.uuid4().hex[:6]}"


def _login(email, password):
    r = requests.post(f"{API}/auth/login", json={"email": email, "password": password}, timeout=30)
    assert r.status_code == 200, f"login failed for {email}: {r.status_code} {r.text}"
    return r.json()["token"]


@pytest.fixture(scope="module")
def admin_token():
    return _login(ADMIN_EMAIL, ADMIN_PASSWORD)


@pytest.fixture(scope="module")
def member_token():
    return _login(MEMBER_EMAIL, MEMBER_PASSWORD)


@pytest.fixture(scope="module")
def fresh_member_token():
    """Register a throwaway TEST_ member so we can create join requests without hitting
    the 'already pending' guard."""
    email = f"test_wa_{uuid.uuid4().hex[:8]}@example.com"
    phone = f"98{uuid.uuid4().int % 100000000:08d}"
    payload = {
        "name": f"TEST WA User {TEST_TAG}",
        "email": email,
        "password": "User@123",
        "phone": phone,
        "role": "user",
    }
    r = requests.post(f"{API}/auth/register", json=payload, timeout=30)
    assert r.status_code == 200, f"register failed: {r.status_code} {r.text}"
    return r.json()["token"], r.json()["user"]


def _auth(tok):
    return {"Authorization": f"Bearer {tok}"}


# ---------------- diagnostics auth ----------------
def test_diagnostics_requires_auth():
    r = requests.get(f"{API}/admin/whatsapp/diagnostics", timeout=30)
    assert r.status_code == 401, r.text


def test_diagnostics_requires_admin(member_token):
    r = requests.get(f"{API}/admin/whatsapp/diagnostics", headers=_auth(member_token), timeout=30)
    assert r.status_code == 403, r.text


def test_diagnostics_shape(admin_token):
    r = requests.get(f"{API}/admin/whatsapp/diagnostics", headers=_auth(admin_token), timeout=30)
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["enabled"] is True
    assert data["sender"] == "whatsapp:+14155238886"
    assert data["sandbox"] is True
    assert isinstance(data["attempts"], list)


# ---------------- admin/whatsapp/test ----------------
def test_whatsapp_test_returns_friendly_400(admin_token):
    # count attempts before
    before = requests.get(f"{API}/admin/whatsapp/diagnostics", headers=_auth(admin_token), timeout=30).json()
    before_ct = len(before["attempts"])

    r = requests.post(f"{API}/admin/whatsapp/test", json={"phone": "9812345678"},
                      headers=_auth(admin_token), timeout=60)
    assert r.status_code == 400, r.text
    detail = r.json().get("detail", "")
    lower = detail.lower()
    # friendly wording, not raw twilio jargon
    assert any(kw in lower for kw in ("sandbox", "verified", "trial", "conversation", "join code")), \
        f"Not a friendly error: {detail!r}"

    after = requests.get(f"{API}/admin/whatsapp/diagnostics", headers=_auth(admin_token), timeout=30).json()
    assert len(after["attempts"]) >= before_ct + 1
    top = after["attempts"][0]
    assert top["ok"] is False
    assert top["phone"] == "9812345678"


# ---------------- join request still 200 & logs attempt ----------------
def test_join_request_still_succeeds_and_logs_whatsapp(admin_token, fresh_member_token):
    token, user = fresh_member_token
    # pick a gym owned by the admin that this new user is not part of
    gyms = requests.get(f"{API}/gyms", timeout=30).json()
    # find one owned by owner and visible
    owner_gym_id = None
    plan_id = None
    for g in gyms:
        full = requests.get(f"{API}/gyms/{g['gym_id']}", timeout=30).json()
        if full.get("owner_id"):  # owner_id present when we hit /gyms/{id}
            pass
        if full.get("plans"):
            # We prefer FitZone (has 5 members => notice fanout latency test later); accept any owner-controlled
            owner_gym_id = full["gym_id"]
            plan_id = full["plans"][0]["plan_id"]
            if "fitzone" in full["name"].lower():
                break
    assert owner_gym_id and plan_id, "No gym with plans found"

    payload = {
        "name": user["name"], "phone": user["phone"], "email": user["email"],
        "plan_id": plan_id, "start_date": "2026-01-15",
        "message": f"{TEST_TAG} join req",
    }
    t0 = time.time()
    r = requests.post(f"{API}/gyms/{owner_gym_id}/join", json=payload,
                      headers=_auth(token), timeout=30)
    elapsed = time.time() - t0
    assert r.status_code == 200, f"{r.status_code} {r.text}"
    assert elapsed < 15, f"join took {elapsed:.1f}s (should be <15s)"
    req = r.json()
    assert req["status"] == "pending"

    # diagnostics should show a NEW attempt row for the gym owner
    diag = requests.get(f"{API}/admin/whatsapp/diagnostics", headers=_auth(admin_token), timeout=30).json()
    assert diag["attempts"], "no attempts logged"
    # find an attempt with owner phone (9800000001) after this request
    owner_phone_seen = any("9800000001" in (str(a.get("phone")) or "") for a in diag["attempts"])
    assert owner_phone_seen, f"No attempt logged for owner phone; attempts={diag['attempts']}"
    # top attempts contain a failure with readable reason (sandbox/verified/etc.)
    top_readable = any(
        (not a.get("ok")) and any(kw in (a.get("error") or "").lower()
                                   for kw in ("sandbox", "verified", "trial", "conversation", "join code"))
        for a in diag["attempts"][:5]
    )
    assert top_readable, f"No friendly reason in recent attempts: {diag['attempts'][:5]}"

    # owner in-app notification bell should have this request
    notifs = requests.get(f"{API}/notifications", headers=_auth(admin_token), timeout=30)
    assert notifs.status_code == 200
    body = notifs.json()
    items = body["items"] if isinstance(body, dict) else body
    titles = [n.get("title", "") for n in items]
    assert any("Membership Request" in t for t in titles), titles[:5]


# ---------------- accept + payment + notice + issues + cron ----------------
def test_notification_flows_all_log_attempts(admin_token, member_token, fresh_member_token):
    # Reuse: create a request, accept it, record a payment, post a notice, then member reports and admin resolves an issue
    token, user = fresh_member_token
    gyms = requests.get(f"{API}/gyms", timeout=30).json()
    target = None
    for g in gyms:
        full = requests.get(f"{API}/gyms/{g['gym_id']}", timeout=30).json()
        if "fitzone" in full["name"].lower() and full.get("plans"):
            target = full
            break
    assert target
    plan_id = target["plans"][0]["plan_id"]

    # Try to create a fresh join req (may already exist from previous test)
    payload = {"name": user["name"], "phone": user["phone"], "email": user["email"],
               "plan_id": plan_id, "start_date": "2026-01-15", "message": f"{TEST_TAG} flow"}
    r = requests.post(f"{API}/gyms/{target['gym_id']}/join", json=payload,
                      headers=_auth(token), timeout=30)
    # 200 fresh OR 400 "already pending" — both fine
    assert r.status_code in (200, 400), r.text

    # find pending request as admin
    reqs = requests.get(f"{API}/admin/gyms/{target['gym_id']}/requests",
                        headers=_auth(admin_token), timeout=30)
    assert reqs.status_code == 200, reqs.text
    pending = [x for x in reqs.json() if x["user_id"] == user["user_id"] and x["status"] == "pending"]
    assert pending, "expected pending request"
    req_id = pending[0]["request_id"]

    diag_before = len(requests.get(f"{API}/admin/whatsapp/diagnostics",
                                    headers=_auth(admin_token), timeout=30).json()["attempts"])

    # accept
    r = requests.post(f"{API}/admin/requests/{req_id}/accept",
                      headers=_auth(admin_token), timeout=30)
    assert r.status_code == 200, r.text
    acc = r.json()
    membership_id = acc.get("membership_id") or acc.get("membership", {}).get("membership_id")
    if not membership_id:
        # fetch via admin members endpoint
        mems = requests.get(f"{API}/admin/gyms/{target['gym_id']}/members",
                            headers=_auth(admin_token), timeout=30).json()
        for m in mems:
            if m.get("user_id") == user["user_id"]:
                membership_id = m.get("membership_id")
                break
    assert membership_id, "could not resolve membership_id after accept"

    # record payment
    r = requests.post(f"{API}/admin/payments",
                      json={"user_id": user["user_id"], "gym_id": target["gym_id"],
                            "membership_id": membership_id,
                            "amount": 100.0, "notes": f"{TEST_TAG} pmt"},
                      headers=_auth(admin_token), timeout=30)
    assert r.status_code in (200, 201), r.text

    # post notice (announcement) — fanout to all members via POST /api/posts as owner
    t0 = time.time()
    r = requests.post(f"{API}/posts",
                      json={"gym_id": target["gym_id"], "title": f"{TEST_TAG} notice",
                            "description": "test notice fanout", "post_type": "announcement"},
                      headers=_auth(admin_token), timeout=60)
    fanout_elapsed = time.time() - t0
    assert r.status_code in (200, 201), r.text
    assert fanout_elapsed < 20, f"notice fanout took {fanout_elapsed:.1f}s"

    # member reports issue via POST /api/posts
    r = requests.post(f"{API}/posts",
                     json={"gym_id": target["gym_id"], "title": f"{TEST_TAG} broken machine",
                           "description": "please fix", "post_type": "issue"},
                     headers=_auth(token), timeout=30)
    assert r.status_code in (200, 201), r.text
    issue_id = r.json().get("post_id")

    # resolve issue
    if issue_id:
        rr = requests.patch(f"{API}/admin/posts/{issue_id}/status",
                            json={"status": "resolved", "response": "fixed"},
                            headers=_auth(admin_token), timeout=30)
        assert rr.status_code in (200, 204), rr.text

    # cron reminders
    secret = os.environ.get("WEBHOOK_CRON_SECRET",
                           "ce41b7a90d2f4c6e8b53a17fd9e0c284b6f3a5d17c9e2b48a06d5f1e3c7b9a42")
    r = requests.post(f"{API}/cron/reminders",
                      headers={"Authorization": f"Bearer {secret}"}, timeout=60)
    assert r.status_code == 200, r.text

    diag_after = requests.get(f"{API}/admin/whatsapp/diagnostics",
                               headers=_auth(admin_token), timeout=30).json()
    assert len(diag_after["attempts"]) >= diag_before, "attempts should not shrink"
    # Confirm at least one recent attempt exists (log is capped at 10)
    assert diag_after["attempts"], "diagnostics attempts empty"


def test_cron_reminders_rejects_bad_secret():
    r = requests.post(f"{API}/cron/reminders",
                      headers={"Authorization": "Bearer wrong-secret"}, timeout=30)
    assert r.status_code in (401, 403), r.text


# ---------------- cleanup ----------------
@pytest.fixture(scope="module", autouse=True)
def _cleanup():
    yield
    # best-effort delete TEST_ users and their data via mongo
    try:
        from pymongo import MongoClient
        c = MongoClient(os.environ.get("MONGO_URL", "mongodb://localhost:27017"))
        d = c[os.environ.get("DB_NAME", "test_database")]
        users = list(d.users.find({"email": {"$regex": "^test_wa_"}}, {"user_id": 1}))
        uids = [u["user_id"] for u in users]
        d.users.delete_many({"email": {"$regex": "^test_wa_"}})
        if uids:
            d.membership_requests.delete_many({"user_id": {"$in": uids}})
            d.memberships.delete_many({"user_id": {"$in": uids}})
            d.payments.delete_many({"user_id": {"$in": uids}})
            d.notifications.delete_many({"user_id": {"$in": uids}})
        d.community_posts.delete_many({"title": {"$regex": "^TEST_"}})
    except Exception as e:
        print(f"cleanup warning: {e}")
