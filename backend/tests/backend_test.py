"""Backend API test suite for GYM MONITOR."""
import os
import time
import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "https://member-track-21.preview.emergentagent.com").rstrip("/")
API = f"{BASE_URL}/api"

ADMIN = {"email": "owner@fitzone.in", "password": "Admin@123"}
MEMBER = {"email": "rahul@example.com", "password": "User@123"}
ARJUN = {"email": "arjun@example.com", "password": "User@123"}


# ---------- Shared fixtures ----------
@pytest.fixture(scope="function")
def s():
    # Fresh session per test - avoid cookie leakage between admin/member logins
    return requests.Session()


def _login(creds):
    r = requests.post(f"{API}/auth/login", json=creds)
    assert r.status_code == 200, f"login failed: {r.status_code} {r.text}"
    return r.json()["token"]


@pytest.fixture(scope="session")
def admin_token():
    return _login(ADMIN)


@pytest.fixture(scope="session")
def member_token():
    return _login(MEMBER)


@pytest.fixture(scope="session")
def arjun_token():
    return _login(ARJUN)


def H(tok):
    return {"Authorization": f"Bearer {tok}"}


# ---------- Health ----------
def test_root_ok(s):
    r = s.get(f"{API}/")
    assert r.status_code == 200
    assert r.json().get("status") == "ok"


# ---------- Auth ----------
class TestAuth:
    def test_login_admin(self, s):
        r = s.post(f"{API}/auth/login", json=ADMIN)
        assert r.status_code == 200
        d = r.json()
        assert d["user"]["role"] == "admin"
        assert d["token"]

    def test_login_bad_creds(self, s):
        r = s.post(f"{API}/auth/login", json={"email": "owner@fitzone.in", "password": "wrong"})
        assert r.status_code in (400, 401)

    def test_me(self, s, member_token):
        r = s.get(f"{API}/auth/me", headers=H(member_token))
        assert r.status_code == 200
        assert r.json()["email"] == MEMBER["email"]

    def test_register_and_login(self, s):
        ts = int(time.time())
        payload = {
            "name": "TEST User",
            "email": f"TEST_user_{ts}@example.com",
            "phone": f"98{ts%100000000:08d}",
            "password": "Passw0rd!",
            "role": "user",
        }
        r = s.post(f"{API}/auth/register", json=payload)
        assert r.status_code == 200, r.text
        assert r.json()["token"]
        r2 = s.post(f"{API}/auth/login", json={"email": payload["email"], "password": payload["password"]})
        assert r2.status_code == 200

    def test_forgot_and_reset(self, s):
        r = s.post(f"{API}/auth/forgot-password", json={"email": MEMBER["email"]})
        assert r.status_code == 200
        # token is not returned in body for security in most impls; check dev_link
        data = r.json()
        token = data.get("token") or data.get("dev_token") or data.get("reset_token")
        if not token:
            # skip reset step - endpoint exists but token not exposed
            pytest.skip("reset token not exposed in response")
        r2 = s.post(f"{API}/auth/reset-password", json={"token": token, "password": "User@123"})
        assert r2.status_code == 200

    def test_google_session_invalid(self, s):
        r = s.post(f"{API}/auth/session", json={"session_id": "invalid"})
        assert r.status_code in (400, 401, 403)


# ---------- Gyms discovery ----------
class TestGyms:
    def test_list_gyms(self, s):
        r = s.get(f"{API}/gyms")
        assert r.status_code == 200
        data = r.json()
        assert isinstance(data, list) and len(data) >= 1
        assert "gym_id" in data[0] or "id" in data[0]

    def test_search_by_name(self, s):
        r = s.get(f"{API}/gyms", params={"search": "FitZone"})
        assert r.status_code == 200
        assert any("FitZone" in (g.get("name", "")) for g in r.json())

    def test_gym_detail(self, s):
        gyms = s.get(f"{API}/gyms").json()
        gid = gyms[0].get("gym_id") or gyms[0].get("id")
        r = s.get(f"{API}/gyms/{gid}")
        assert r.status_code == 200
        assert r.json().get("gym_id") == gid or r.json().get("id") == gid


# ---------- Membership + join flow ----------
class TestMembership:
    def test_my_memberships_member(self, s, member_token):
        r = s.get(f"{API}/me/memberships", headers=H(member_token))
        assert r.status_code == 200
        data = r.json()
        assert isinstance(data, list)
        if data:
            m = data[0]
            # enriched fields
            assert "display_status" in m or "status" in m

    def test_my_payments(self, s, member_token):
        r = s.get(f"{API}/me/payments", headers=H(member_token))
        assert r.status_code == 200
        assert isinstance(r.json(), list)


# ---------- Admin ----------
class TestAdmin:
    def get_admin_gyms(self, s, tok):
        r = s.get(f"{API}/admin/gyms", headers=H(tok))
        assert r.status_code == 200, r.text
        return r.json()

    def test_admin_gyms(self, s, admin_token):
        gyms = self.get_admin_gyms(s, admin_token)
        assert len(gyms) >= 1

    def test_admin_stats(self, s, admin_token):
        gyms = self.get_admin_gyms(s, admin_token)
        gid = gyms[0].get("gym_id") or gyms[0].get("id")
        r = s.get(f"{API}/admin/gyms/{gid}/stats", headers=H(admin_token))
        assert r.status_code == 200
        d = r.json()
        for k in ["total_members", "active_members"]:
            assert k in d, f"missing {k} in stats: {d}"

    def test_admin_members(self, s, admin_token):
        gyms = self.get_admin_gyms(s, admin_token)
        gid = gyms[0].get("gym_id") or gyms[0].get("id")
        r = s.get(f"{API}/admin/gyms/{gid}/members", headers=H(admin_token))
        assert r.status_code == 200
        assert isinstance(r.json(), list)

    def test_admin_payments(self, s, admin_token):
        gyms = self.get_admin_gyms(s, admin_token)
        gid = gyms[0].get("gym_id") or gyms[0].get("id")
        r = s.get(f"{API}/admin/gyms/{gid}/payments", headers=H(admin_token))
        assert r.status_code == 200

    def test_admin_issues(self, s, admin_token):
        gyms = self.get_admin_gyms(s, admin_token)
        gid = gyms[0].get("gym_id") or gyms[0].get("id")
        r = s.get(f"{API}/admin/gyms/{gid}/issues", headers=H(admin_token))
        assert r.status_code == 200

    def test_admin_requests(self, s, admin_token):
        gyms = self.get_admin_gyms(s, admin_token)
        gid = gyms[0].get("gym_id") or gyms[0].get("id")
        r = s.get(f"{API}/admin/gyms/{gid}/requests", headers=H(admin_token))
        assert r.status_code == 200

    def test_admin_reports_ranges(self, s, admin_token):
        gyms = self.get_admin_gyms(s, admin_token)
        gid = gyms[0].get("gym_id") or gyms[0].get("id")
        for rng in ["today", "week", "month", "last_month"]:
            r = s.get(f"{API}/admin/gyms/{gid}/reports", params={"range": rng}, headers=H(admin_token))
            assert r.status_code == 200, f"range {rng}: {r.status_code} {r.text}"


# ---------- Role protection ----------
class TestRoleProtection:
    def test_user_cannot_access_admin(self, s, member_token):
        r = s.get(f"{API}/admin/gyms", headers=H(member_token))
        assert r.status_code in (401, 403)

    def test_unauth_admin_endpoints(self, s):
        r = s.get(f"{API}/admin/gyms")
        assert r.status_code in (401, 403)


# ---------- Notifications ----------
class TestNotifications:
    def test_list_notifications(self, s, admin_token):
        r = s.get(f"{API}/notifications", headers=H(admin_token))
        assert r.status_code == 200
        data = r.json()
        # accepts either list or {items, unread}
        items = data if isinstance(data, list) else data.get("items")
        assert isinstance(items, list)

    def test_mark_all_read(self, s, admin_token):
        r = s.post(f"{API}/notifications/read-all", headers=H(admin_token))
        assert r.status_code == 200


# ---------- Community posts (member) ----------
class TestCommunity:
    def test_get_posts_from_own_gym(self, s, member_token):
        mems = s.get(f"{API}/me/memberships", headers=H(member_token)).json()
        if not mems:
            pytest.skip("no memberships")
        gid = mems[0].get("gym_id")
        r = s.get(f"{API}/gyms/{gid}/posts", headers=H(member_token))
        assert r.status_code == 200
        assert isinstance(r.json(), list)

    def test_multi_gym_isolation_posts(self, s, member_token, admin_token):
        # Get all gyms admin owns; pick one member is NOT in
        mems = s.get(f"{API}/me/memberships", headers=H(member_token)).json()
        my_gids = {m.get("gym_id") for m in mems}
        gyms = s.get(f"{API}/admin/gyms", headers=H(admin_token)).json()
        other = next((g for g in gyms if (g.get("gym_id") or g.get("id")) not in my_gids), None)
        if not other:
            pytest.skip("no other gym for isolation test")
        gid = other.get("gym_id") or other.get("id")
        r = s.get(f"{API}/gyms/{gid}/posts", headers=H(member_token))
        assert r.status_code in (401, 403), f"expected 403, got {r.status_code}"


# ---------- Feed + Notices (owner announcement + member feed) ----------
class TestFeedAndNotices:
    def test_member_feed_returns_gym_posts(self, s, member_token):
        r = s.get(f"{API}/me/feed", headers=H(member_token))
        assert r.status_code == 200
        data = r.json()
        assert isinstance(data, list)

    def test_owner_notice_flow(self, s, admin_token, member_token):
        # find fitzone gym (rahul is a member of it)
        mems = s.get(f"{API}/me/memberships", headers=H(member_token)).json()
        assert mems, "member has no memberships"
        gid = mems[0]["gym_id"]
        # owner posts notice
        title = f"TEST Notice {int(time.time())}"
        payload = {"gym_id": gid, "title": title,
                   "description": "Leg press under maintenance",
                   "category": "equipment", "post_type": "announcement"}
        r = s.post(f"{API}/posts", json=payload, headers=H(admin_token))
        assert r.status_code in (200, 201), r.text
        post = r.json()
        assert post["post_type"] == "announcement"
        assert post["author_role"] == "admin"
        assert post["status"] == "resolved"  # notices don't have open/in_progress
        pid = post["post_id"]
        # member feed contains it
        feed = s.get(f"{API}/me/feed", headers=H(member_token)).json()
        found = next((p for p in feed if p["post_id"] == pid), None)
        assert found is not None, "notice not in member feed"
        assert found["post_type"] == "announcement"
        assert found["author_role"] == "admin"
        assert found["gym_name"]
        # member notifications contain announcement
        notifs = s.get(f"{API}/notifications", headers=H(member_token)).json()
        items = notifs if isinstance(notifs, list) else notifs.get("items", [])
        assert any("Notice from" in (n.get("title", "") or "") for n in items), \
            "member did not receive announcement notification"

    def test_member_issue_notifies_owner(self, s, admin_token, member_token):
        mems = s.get(f"{API}/me/memberships", headers=H(member_token)).json()
        gid = mems[0]["gym_id"]
        title = f"TEST Broken cable {int(time.time())}"
        payload = {"gym_id": gid, "title": title,
                   "description": "Cable machine wire snapped",
                   "category": "equipment", "post_type": "issue"}
        r = s.post(f"{API}/posts", json=payload, headers=H(member_token))
        assert r.status_code in (200, 201), r.text
        post = r.json()
        assert post["post_type"] == "issue"
        assert post["author_role"] == "user"
        assert post["status"] == "open"
        # owner gets notification
        notifs = s.get(f"{API}/notifications", headers=H(admin_token)).json()
        items = notifs if isinstance(notifs, list) else notifs.get("items", [])
        assert any(title in (n.get("body", "") or n.get("message", "") or "")
                   or "New Community Issue" in (n.get("title", "") or "")
                   for n in items)

    def test_like_and_comment_persist(self, s, member_token):
        mems = s.get(f"{API}/me/memberships", headers=H(member_token)).json()
        gid = mems[0]["gym_id"]
        # create post
        r = s.post(f"{API}/posts", json={
            "gym_id": gid, "title": f"TEST Likepost {int(time.time())}",
            "description": "test", "category": "other", "post_type": "issue"
        }, headers=H(member_token))
        assert r.status_code in (200, 201)
        pid = r.json()["post_id"]
        # like
        r2 = s.post(f"{API}/posts/{pid}/like", headers=H(member_token))
        assert r2.status_code == 200
        assert r2.json()["like_count"] == 1
        assert r2.json()["liked_by_me"] is True
        # comment
        rc = s.post(f"{API}/posts/{pid}/comments",
                    json={"comment": "TEST comment"}, headers=H(member_token))
        assert rc.status_code in (200, 201), rc.text
        # fetch comments
        gc = s.get(f"{API}/posts/{pid}/comments", headers=H(member_token))
        assert gc.status_code == 200
        assert any((c.get("comment") or c.get("text")) == "TEST comment" for c in gc.json())
        # confirm
        rf = s.post(f"{API}/posts/{pid}/confirm", headers=H(member_token))
        assert rf.status_code == 200
        assert rf.json()["confirm_count"] >= 1


# ---------- Pinned notices + photo uploads ----------
class TestPinnedAndPhoto:
    def test_pinned_newest_notice_only(self, s, admin_token, member_token):
        mems = s.get(f"{API}/me/memberships", headers=H(member_token)).json()
        gid = mems[0]["gym_id"]
        t1 = f"TEST Old notice {int(time.time())}"
        r1 = s.post(f"{API}/posts", json={"gym_id": gid, "title": t1,
                                          "description": "older", "category": "Equipment",
                                          "post_type": "announcement"}, headers=H(admin_token))
        assert r1.status_code in (200, 201)
        pid1 = r1.json()["post_id"]
        time.sleep(1.1)
        t2 = f"TEST New notice {int(time.time())}"
        r2 = s.post(f"{API}/posts", json={"gym_id": gid, "title": t2,
                                          "description": "newest",  "category": "Equipment",
                                          "post_type": "announcement"}, headers=H(admin_token))
        assert r2.status_code in (200, 201)
        pid2 = r2.json()["post_id"]
        # member feed
        feed = s.get(f"{API}/me/feed", headers=H(member_token)).json()
        # only newest notice pinned per gym
        pinned_in_gym = [p for p in feed if p["gym_id"] == gid and p.get("pinned")]
        assert len(pinned_in_gym) == 1
        assert pinned_in_gym[0]["post_id"] == pid2
        # newest pinned appears first among posts of this gym
        gym_posts = [p for p in feed if p["gym_id"] == gid]
        assert gym_posts[0]["post_id"] == pid2 and gym_posts[0]["pinned"] is True
        # old notice not pinned
        old = next(p for p in feed if p["post_id"] == pid1)
        assert old.get("pinned") is False
        # also verify /gyms/{gid}/posts sorts pinned first
        gp = s.get(f"{API}/gyms/{gid}/posts", headers=H(member_token)).json()
        assert gp[0]["post_id"] == pid2 and gp[0]["pinned"] is True

    def test_upload_and_post_with_image(self, s, member_token):
        # create a small PNG in-memory
        import io, struct, zlib
        # 1x1 red PNG
        png = (b"\x89PNG\r\n\x1a\n"
               b"\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde"
               b"\x00\x00\x00\x0cIDATx\x9cc\xf8\xcf\xc0\x00\x00\x00\x03\x00\x01[\xef\x8f\xbf"
               b"\x00\x00\x00\x00IEND\xaeB`\x82")
        files = {"file": ("test.png", png, "image/png")}
        up = requests.post(f"{API}/upload", files=files, headers=H(member_token))
        assert up.status_code == 200, up.text
        d = up.json()
        assert d.get("url", "").startswith("/api/files/")
        img_url = d["url"]
        # fetch it (via absolute)
        fetch = requests.get(f"{BASE_URL}{img_url}")
        assert fetch.status_code == 200
        assert fetch.headers.get("content-type", "").startswith("image/")
        # attach in a post
        mems = s.get(f"{API}/me/memberships", headers=H(member_token)).json()
        gid = mems[0]["gym_id"]
        r = s.post(f"{API}/posts", json={"gym_id": gid, "title": f"TEST Photo {int(time.time())}",
                                          "description": "with photo", "category": "Equipment",
                                          "post_type": "issue", "image": d["path"]},
                   headers=H(member_token))
        assert r.status_code in (200, 201), r.text
        post = r.json()
        assert post.get("image") == d["path"]


# ---------- Record payment for Arjun ----------
class TestRecordPayment:
    def test_record_payment_for_arjun(self, s, admin_token, arjun_token):
        # find arjun's membership through admin members list
        gyms = s.get(f"{API}/admin/gyms", headers=H(admin_token)).json()
        arjun_mem = None
        for g in gyms:
            gid = g.get("gym_id") or g.get("id")
            members = s.get(f"{API}/admin/gyms/{gid}/members", headers=H(admin_token)).json()
            for m in members:
                if (m.get("user", {}) or {}).get("email") == ARJUN["email"] or m.get("email") == ARJUN["email"]:
                    arjun_mem = m
                    arjun_mem["_gym_id"] = gid
                    break
            if arjun_mem:
                break
        if not arjun_mem:
            pytest.skip("Arjun membership not found via admin members")
        mid = arjun_mem.get("membership_id") or arjun_mem.get("id")
        payload = {
            "gym_id": arjun_mem["_gym_id"],
            "membership_id": mid,
            "amount": 1500,
            "payment_method": "cash",
            "notes": "TEST payment via pytest",
        }
        r = s.post(f"{API}/admin/payments", json=payload, headers=H(admin_token))
        assert r.status_code in (200, 201), f"{r.status_code} {r.text}"
        # verify persisted
        gp = s.get(f"{API}/admin/gyms/{arjun_mem['_gym_id']}/payments", headers=H(admin_token)).json()
        assert any(p.get("notes") == "TEST payment via pytest" for p in gp)


# ---------- WhatsApp integration status ----------
class TestIntegrationsStatus:
    def test_status_endpoint_public_or_auth(self, s, admin_token):
        # Try unauth first; fall back to auth if 401/403
        r = s.get(f"{API}/integrations/status")
        if r.status_code in (401, 403):
            r = s.get(f"{API}/integrations/status", headers=H(admin_token))
        assert r.status_code == 200, r.text
        data = r.json()
        assert "whatsapp" in data
        # Twilio env vars are now populated => must be True
        assert data["whatsapp"] is True


# ---------- WhatsApp admin self-test endpoint ----------
class TestWhatsAppTest:
    def test_requires_auth(self, s):
        r = s.post(f"{API}/admin/whatsapp/test", json={"phone": "+918965954421"})
        assert r.status_code in (401, 403)

    def test_forbidden_for_member(self, s, member_token):
        r = s.post(f"{API}/admin/whatsapp/test", json={"phone": "+918965954421"},
                   headers=H(member_token))
        assert r.status_code == 403

    def test_admin_valid_phone_friendly_400(self, s, admin_token):
        r = s.post(f"{API}/admin/whatsapp/test", json={"phone": "+918965954421"},
                   headers=H(admin_token))
        # Trial account + no sandbox join -> friendly 400, NOT 500
        assert r.status_code == 400, f"{r.status_code} {r.text}"
        detail = (r.json().get("detail") or "").lower()
        assert "sandbox" in detail or "template" in detail or "conversation" in detail, \
            f"expected friendly message, got: {detail}"

    def test_admin_invalid_phone(self, s, admin_token):
        r = s.post(f"{API}/admin/whatsapp/test", json={"phone": "123"},
                   headers=H(admin_token))
        assert r.status_code == 400
        assert "unusable" in (r.json().get("detail") or "").lower()


# ---------- Containment: notification-producing flows must not 500 even with WhatsApp failing ----------
class TestNotificationContainmentWithWhatsApp:
    def _fitzone_gid(self, s, admin_token):
        gyms = s.get(f"{API}/admin/gyms", headers=H(admin_token)).json()
        for g in gyms:
            if "FitZone" in (g.get("name") or ""):
                return g["gym_id"]
        return gyms[0]["gym_id"]

    def test_owner_notice_fanout_under_15s(self, s, admin_token):
        gid = self._fitzone_gid(s, admin_token)
        start = time.time()
        r = s.post(f"{API}/posts", json={
            "gym_id": gid,
            "title": f"TEST WA Fanout {int(time.time())}",
            "description": "Regression check that fan-out notify does not hang",
            "category": "Equipment",
            "post_type": "announcement",
        }, headers=H(admin_token))
        elapsed = time.time() - start
        assert r.status_code in (200, 201), r.text
        assert elapsed < 15, f"notice fan-out took {elapsed:.1f}s (>15s)"
        # cleanup
        pid = r.json()["post_id"]
        s.delete(f"{API}/admin/posts/{pid}", headers=H(admin_token))

    def test_member_issue_and_status_change(self, s, admin_token, member_token):
        mems = s.get(f"{API}/me/memberships", headers=H(member_token)).json()
        gid = mems[0]["gym_id"]
        # member creates issue
        r = s.post(f"{API}/posts", json={
            "gym_id": gid, "title": f"TEST WA Issue {int(time.time())}",
            "description": "containment test", "category": "Equipment",
            "post_type": "issue",
        }, headers=H(member_token))
        assert r.status_code in (200, 201), r.text
        pid = r.json()["post_id"]
        # admin changes status
        r2 = s.patch(f"{API}/admin/posts/{pid}/status",
                     json={"status": "in_progress", "response": "looking into it"},
                     headers=H(admin_token))
        assert r2.status_code == 200, r2.text
        # cleanup
        s.delete(f"{API}/admin/posts/{pid}", headers=H(admin_token))

    def test_cron_reminders_with_whatsapp_enabled(self, s):
        secret = os.environ.get("WEBHOOK_CRON_SECRET") or "ce41b7a90d2f4c6e8b53a17fd9e0c284b6f3a5d17c9e2b48a06d5f1e3c7b9a42"
        start = time.time()
        r = s.post(f"{API}/cron/reminders", headers={"Authorization": f"Bearer {secret}"})
        elapsed = time.time() - start
        assert r.status_code == 200, r.text
        assert elapsed < 30, f"cron reminders took {elapsed:.1f}s"

    def test_member_unread_count_increases_after_notice(self, s, admin_token, member_token):
        gid = None
        mems = s.get(f"{API}/me/memberships", headers=H(member_token)).json()
        if not mems:
            pytest.skip("member has no membership")
        gid = mems[0]["gym_id"]
        # Mark all read first
        s.post(f"{API}/notifications/read-all", headers=H(member_token))
        before = s.get(f"{API}/notifications", headers=H(member_token)).json().get("unread", 0)
        r = s.post(f"{API}/posts", json={
            "gym_id": gid, "title": f"TEST WA UnreadBump {int(time.time())}",
            "description": "trigger notify", "category": "Equipment",
            "post_type": "announcement",
        }, headers=H(admin_token))
        assert r.status_code in (200, 201)
        pid = r.json()["post_id"]
        after = s.get(f"{API}/notifications", headers=H(member_token)).json().get("unread", 0)
        assert after > before, f"unread should increase (before={before}, after={after})"
        s.delete(f"{API}/admin/posts/{pid}", headers=H(admin_token))


# ---------- Location filtering on /api/gyms ----------
class TestGymsLocation:
    FITZONE = (12.9752, 77.6069)   # Bengaluru
    IRON = (28.5706, 77.3272)      # Noida

    def test_lat_lng_small_radius_returns_fitzone_only(self, s):
        r = s.get(f"{API}/gyms", params={"lat": 12.9752, "lng": 77.6069, "radius": 50})
        assert r.status_code == 200
        data = r.json()
        assert len(data) == 1
        g = data[0]
        assert "FitZone" in g.get("name", "")
        assert "distance_km" in g
        assert g["distance_km"] < 1.0

    def test_huge_radius_sorted_nearest_first(self, s):
        r = s.get(f"{API}/gyms", params={"lat": 12.9752, "lng": 77.6069, "radius": 5000})
        assert r.status_code == 200
        data = r.json()
        assert len(data) >= 2
        # sorted ascending by distance_km
        dists = [g.get("distance_km") for g in data]
        assert all(d is not None for d in dists)
        assert dists == sorted(dists)
        # FitZone first, Iron much farther
        assert "FitZone" in data[0].get("name", "")
        iron = next((g for g in data if "Iron" in g.get("name", "")), None)
        assert iron is not None
        assert iron["distance_km"] > 1000

    def test_out_of_range_still_returns_sorted(self, s):
        # nothing within 5 km of (1,1) but list must not be empty
        r = s.get(f"{API}/gyms", params={"lat": 1, "lng": 1, "radius": 5})
        assert r.status_code == 200
        data = r.json()
        assert len(data) >= 1
        dists = [g.get("distance_km") for g in data if g.get("distance_km") is not None]
        assert dists == sorted(dists)

    def test_city_noida_only_iron(self, s):
        r = s.get(f"{API}/gyms", params={"city": "noida"})
        assert r.status_code == 200
        data = r.json()
        assert len(data) == 1
        assert "Iron" in data[0].get("name", "")

    def test_city_bengaluru_only_fitzone(self, s):
        r = s.get(f"{API}/gyms", params={"city": "bengaluru"})
        assert r.status_code == 200
        data = r.json()
        assert len(data) == 1
        assert "FitZone" in data[0].get("name", "")

    def test_search_and_city_and_combine(self, s):
        r = s.get(f"{API}/gyms", params={"search": "iron", "city": "noida"})
        assert r.status_code == 200
        data = r.json()
        assert len(data) == 1
        assert "Iron" in data[0].get("name", "")
        # search that doesn't match city => empty
        r2 = s.get(f"{API}/gyms", params={"search": "iron", "city": "bengaluru"})
        assert r2.status_code == 200
        assert r2.json() == []


# ---------- Cron reminders with bearer secret ----------
class TestCronReminders:
    def test_cron_reminders_ok(self, s):
        secret = os.environ.get("WEBHOOK_CRON_SECRET") or "ce41b7a90d2f4c6e8b53a17fd9e0c284b6f3a5d17c9e2b48a06d5f1e3c7b9a42"
        r = s.post(f"{API}/cron/reminders", headers={"Authorization": f"Bearer {secret}"})
        assert r.status_code == 200, r.text

    def test_cron_reminders_bad_secret(self, s):
        r = s.post(f"{API}/cron/reminders", headers={"Authorization": "Bearer wrong"})
        assert r.status_code in (401, 403)
