"""SMS notification + graceful degradation tests (iteration 12)."""
import os
import time
import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "https://member-track-21.preview.emergentagent.com").rstrip("/")
API = f"{BASE_URL}/api"
ADMIN = {"email": "owner@fitzone.in", "password": "Admin@123"}
MEMBER = {"email": "rahul@example.com", "password": "User@123"}


def _login(creds):
    r = requests.post(f"{API}/auth/login", json=creds)
    assert r.status_code == 200, r.text
    return r.json()["token"]


@pytest.fixture(scope="session")
def admin_token():
    return _login(ADMIN)


@pytest.fixture(scope="session")
def member_token():
    return _login(MEMBER)


def H(t):
    return {"Authorization": f"Bearer {t}"}


# ---- Integrations status: sms=False, whatsapp=True ----
def test_integrations_status_sms_false():
    r = requests.get(f"{API}/integrations/status")
    assert r.status_code == 200
    d = r.json()
    assert "whatsapp" in d and "sms" in d
    assert d["sms"] is False, f"sms should be false (TWILIO_SMS_FROM blank), got {d}"
    assert d["whatsapp"] is True


# ---- SMS test endpoint auth ----
def test_sms_test_no_auth():
    r = requests.post(f"{API}/admin/sms/test", json={"phone": "+919876543210"})
    assert r.status_code in (401, 403)


def test_sms_test_member_forbidden(member_token):
    r = requests.post(f"{API}/admin/sms/test", json={"phone": "+919876543210"}, headers=H(member_token))
    assert r.status_code == 403


def test_sms_test_admin_friendly_400(admin_token):
    r = requests.post(f"{API}/admin/sms/test", json={"phone": "+919876543210"}, headers=H(admin_token))
    assert r.status_code == 400, r.text
    detail = r.json().get("detail", "")
    assert "SMS is not configured" in detail
    assert "TWILIO_SMS_FROM" in detail


# ---- WhatsApp diagnostics: new sms fields, channel per row, phones masked ----
def test_diagnostics_new_fields(admin_token):
    r = requests.get(f"{API}/admin/whatsapp/diagnostics", headers=H(admin_token))
    assert r.status_code == 200, r.text
    d = r.json()
    for k in ("enabled", "sms_enabled", "sender", "sms_sender", "sandbox", "attempts"):
        assert k in d, f"missing {k}"
    assert d["sms_enabled"] is False
    assert d["sms_sender"] == ""
    assert isinstance(d["attempts"], list)
    for a in d["attempts"]:
        assert "channel" in a, f"attempt row missing channel: {a}"
        assert a["channel"] in ("whatsapp", "sms")
        # phone must be masked (contains **** if long enough)
        ph = str(a.get("phone", ""))
        if len(ph) > 6:
            assert "****" in ph, f"phone not masked: {ph}"


def test_diagnostics_requires_admin(member_token):
    r = requests.get(f"{API}/admin/whatsapp/diagnostics", headers=H(member_token))
    assert r.status_code == 403


def test_diagnostics_no_auth():
    r = requests.get(f"{API}/admin/whatsapp/diagnostics")
    assert r.status_code in (401, 403)


# ---- Graceful degradation: notification flows still return 200 quickly ----
def _fitzone_gid(admin_token):
    gyms = requests.get(f"{API}/admin/gyms", headers=H(admin_token)).json()
    for g in gyms:
        if "FitZone" in (g.get("name") or ""):
            return g["gym_id"]
    return gyms[0]["gym_id"]


def test_owner_notice_fanout_latency(admin_token):
    gid = _fitzone_gid(admin_token)
    start = time.time()
    r = requests.post(f"{API}/posts", json={
        "gym_id": gid, "title": f"TEST SMS Fanout {int(time.time())}",
        "description": "Iter12 fanout latency check",
        "category": "Equipment", "post_type": "announcement",
    }, headers=H(admin_token))
    elapsed = time.time() - start
    assert r.status_code in (200, 201), r.text
    assert elapsed < 20, f"fanout took {elapsed:.1f}s (>20s)"
    pid = r.json()["post_id"]
    requests.delete(f"{API}/admin/posts/{pid}", headers=H(admin_token))


def test_member_issue_and_resolve(admin_token, member_token):
    mems = requests.get(f"{API}/me/memberships", headers=H(member_token)).json()
    gid = mems[0]["gym_id"]
    r = requests.post(f"{API}/posts", json={
        "gym_id": gid, "title": f"TEST SMS Issue {int(time.time())}",
        "description": "iter12", "category": "Equipment", "post_type": "issue",
    }, headers=H(member_token))
    assert r.status_code in (200, 201), r.text
    pid = r.json()["post_id"]
    r2 = requests.patch(f"{API}/admin/posts/{pid}/status",
                        json={"status": "resolved", "response": "fixed"}, headers=H(admin_token))
    assert r2.status_code == 200, r2.text
    requests.delete(f"{API}/admin/posts/{pid}", headers=H(admin_token))


def test_cron_reminders(admin_token):
    secret = os.environ.get("WEBHOOK_CRON_SECRET") or "ce41b7a90d2f4c6e8b53a17fd9e0c284b6f3a5d17c9e2b48a06d5f1e3c7b9a42"
    start = time.time()
    r = requests.post(f"{API}/cron/reminders", headers={"Authorization": f"Bearer {secret}"})
    elapsed = time.time() - start
    assert r.status_code == 200, r.text
    assert elapsed < 30


def test_member_unread_increments(admin_token, member_token):
    mems = requests.get(f"{API}/me/memberships", headers=H(member_token)).json()
    gid = mems[0]["gym_id"]
    requests.post(f"{API}/notifications/read-all", headers=H(member_token))
    before = requests.get(f"{API}/notifications", headers=H(member_token)).json().get("unread", 0)
    r = requests.post(f"{API}/posts", json={
        "gym_id": gid, "title": f"TEST SMS Unread {int(time.time())}",
        "description": "iter12", "category": "Equipment", "post_type": "announcement",
    }, headers=H(admin_token))
    assert r.status_code in (200, 201)
    pid = r.json()["post_id"]
    after = requests.get(f"{API}/notifications", headers=H(member_token)).json().get("unread", 0)
    assert after > before, f"unread not bumped: {before} -> {after}"
    requests.delete(f"{API}/admin/posts/{pid}", headers=H(admin_token))
