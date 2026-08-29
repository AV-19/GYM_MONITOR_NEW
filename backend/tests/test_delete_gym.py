"""Backend tests for DELETE /api/admin/gyms/{gym_id} — the new 'remove gym' feature.

Rules:
- Only throwaway TEST_ gyms are created + deleted here.
- Demo gyms 'FitZone Fitness Center' and 'Iron Temple Gym' are never touched.
"""
import os
import time
import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "https://member-track-21.preview.emergentagent.com").rstrip("/")
API = f"{BASE_URL}/api"

ADMIN = {"email": "owner@fitzone.in", "password": "Admin@123"}
MEMBER = {"email": "rahul@example.com", "password": "User@123"}
PROTECTED = {"FitZone Fitness Center", "Iron Temple Gym"}


def H(t):
    return {"Authorization": f"Bearer {t}"}


def _login(creds):
    r = requests.post(f"{API}/auth/login", json=creds)
    assert r.status_code == 200, r.text
    return r.json()["token"]


@pytest.fixture(scope="module")
def admin_token():
    return _login(ADMIN)


@pytest.fixture(scope="module")
def member_token():
    return _login(MEMBER)


@pytest.fixture(scope="module")
def other_admin_token():
    ts = int(time.time())
    payload = {
        "name": "TEST OtherOwner",
        "email": f"TEST_owner_{ts}@example.com",
        "phone": f"98{ts%100000000:08d}",
        "password": "Passw0rd!",
        "role": "admin",
    }
    r = requests.post(f"{API}/auth/register", json=payload)
    assert r.status_code == 200, r.text
    return r.json()["token"]


def _create_gym(token, name):
    r = requests.post(f"{API}/admin/gyms", json={
        "name": name,
        "address": "TEST address",
        "city": "Bengaluru",
        "phone": "9999999999",
    }, headers=H(token))
    assert r.status_code in (200, 201), r.text
    d = r.json()
    return d.get("gym_id") or d.get("id")


# -------- Auth on DELETE --------
class TestDeleteAuth:
    def test_no_token_401(self):
        r = requests.delete(f"{API}/admin/gyms/does-not-matter", params={"confirm_name": "x"})
        assert r.status_code in (401, 403)

    def test_member_403(self, admin_token, member_token):
        gid = _create_gym(admin_token, f"TEST_del_auth_{int(time.time())}")
        try:
            r = requests.delete(f"{API}/admin/gyms/{gid}",
                                params={"confirm_name": "whatever"},
                                headers=H(member_token))
            assert r.status_code in (401, 403)
        finally:
            # cleanup as owner
            g = requests.get(f"{API}/gyms/{gid}").json()
            requests.delete(f"{API}/admin/gyms/{gid}",
                            params={"confirm_name": g["name"]},
                            headers=H(admin_token))

    def test_other_owner_403_or_404(self, admin_token, other_admin_token):
        gid = _create_gym(admin_token, f"TEST_del_other_owner_{int(time.time())}")
        try:
            r = requests.delete(f"{API}/admin/gyms/{gid}",
                                params={"confirm_name": "anything"},
                                headers=H(other_admin_token))
            # owned_gym check should reject: either 403 or 404
            assert r.status_code in (403, 404), f"got {r.status_code}"
            # verify gym still exists
            g = requests.get(f"{API}/gyms/{gid}")
            assert g.status_code == 200
        finally:
            g = requests.get(f"{API}/gyms/{gid}").json()
            requests.delete(f"{API}/admin/gyms/{gid}",
                            params={"confirm_name": g["name"]},
                            headers=H(admin_token))


# -------- Confirm-name validation --------
class TestConfirmName:
    def test_wrong_name_400_no_delete(self, admin_token):
        name = f"TEST_wrongname_{int(time.time())}"
        gid = _create_gym(admin_token, name)
        try:
            r = requests.delete(f"{API}/admin/gyms/{gid}",
                                params={"confirm_name": "not the right name"},
                                headers=H(admin_token))
            assert r.status_code == 400
            # gym must still exist
            assert requests.get(f"{API}/gyms/{gid}").status_code == 200
        finally:
            requests.delete(f"{API}/admin/gyms/{gid}",
                            params={"confirm_name": name},
                            headers=H(admin_token))

    def test_empty_name_400(self, admin_token):
        name = f"TEST_emptyname_{int(time.time())}"
        gid = _create_gym(admin_token, name)
        try:
            r = requests.delete(f"{API}/admin/gyms/{gid}",
                                params={"confirm_name": ""},
                                headers=H(admin_token))
            assert r.status_code == 400
            assert requests.get(f"{API}/gyms/{gid}").status_code == 200
        finally:
            requests.delete(f"{API}/admin/gyms/{gid}",
                            params={"confirm_name": name},
                            headers=H(admin_token))

    def test_case_insensitive_delete(self, admin_token):
        name = f"TEST_Case_{int(time.time())}"
        gid = _create_gym(admin_token, name)
        r = requests.delete(f"{API}/admin/gyms/{gid}",
                            params={"confirm_name": name.upper()},
                            headers=H(admin_token))
        assert r.status_code == 200, r.text
        assert requests.get(f"{API}/gyms/{gid}").status_code == 404


# -------- Cascade delete + notifications --------
class TestCascadeDelete:
    def test_full_cascade_and_notification(self, admin_token, member_token):
        # Cache member's baseline
        mem_id_before = requests.get(f"{API}/auth/me", headers=H(member_token)).json()["user_id"] \
            if requests.get(f"{API}/auth/me", headers=H(member_token)).status_code == 200 else None

        name = f"TEST_cascade_{int(time.time())}"
        gid = _create_gym(admin_token, name)

        try:
            # Add a membership plan so we can accept the request cleanly
            plan_payload = {
                "name": name, "address": "TEST address", "city": "Bengaluru",
                "phone": "9999999999",
                "plans": [{"plan_id": "monthly", "name": "Monthly",
                           "price": 1000, "duration_months": 1}],
            }
            up = requests.put(f"{API}/admin/gyms/{gid}", json=plan_payload, headers=H(admin_token))
            assert up.status_code == 200, up.text

            # Member sends membership request via /gyms/{id}/join
            me = requests.get(f"{API}/auth/me", headers=H(member_token)).json()
            rq = requests.post(f"{API}/gyms/{gid}/join",
                               json={
                                   "name": me.get("name") or "Rahul",
                                   "phone": me.get("phone") or "9000000000",
                                   "email": me["email"],
                                   "plan_id": "monthly",
                                   "start_date": "2026-01-15",
                                   "message": "TEST cascade",
                               },
                               headers=H(member_token))
            assert rq.status_code in (200, 201), rq.text
            req_id = rq.json().get("request_id") or rq.json().get("id")

            # Admin accepts
            ac = requests.post(f"{API}/admin/requests/{req_id}/accept", headers=H(admin_token))
            assert ac.status_code in (200, 201), ac.text

            # Find created membership
            members = requests.get(f"{API}/admin/gyms/{gid}/members", headers=H(admin_token)).json()
            assert members, f"no members in gym after accept: {members}"
            mem = members[0]
            mid = mem.get("membership_id") or mem.get("id")

            # Record a payment
            pay = requests.post(f"{API}/admin/payments",
                                json={"gym_id": gid, "membership_id": mid, "amount": 500,
                                      "payment_method": "cash", "notes": "TEST cascade payment"},
                                headers=H(admin_token))
            assert pay.status_code in (200, 201), pay.text

            # Owner creates a post
            po = requests.post(f"{API}/posts", json={
                "gym_id": gid, "title": f"TEST cascade post {int(time.time())}",
                "description": "will be nuked", "category": "Equipment",
                "post_type": "announcement",
            }, headers=H(admin_token))
            assert po.status_code in (200, 201), po.text
            pid = po.json()["post_id"]

            # Member comments
            cm = requests.post(f"{API}/posts/{pid}/comments",
                               json={"comment": "TEST cascade comment"},
                               headers=H(member_token))
            assert cm.status_code in (200, 201), cm.text

            # Clear notifications for member so we can find the 'closed' one
            requests.post(f"{API}/notifications/read-all", headers=H(member_token))

            # DELETE the gym
            de = requests.delete(f"{API}/admin/gyms/{gid}",
                                 params={"confirm_name": name},
                                 headers=H(admin_token))
            assert de.status_code == 200, de.text
            body = de.json()
            assert body.get("status") == "deleted"
            removed = body.get("removed", {})
            assert removed.get("memberships", 0) >= 1
            assert removed.get("payments", 0) >= 1
            assert removed.get("posts", 0) >= 1
            # requests may or may not still exist (already accepted), but key must exist
            assert "requests" in removed

            # Gym gone from public list + detail 404
            assert requests.get(f"{API}/gyms/{gid}").status_code == 404
            listing = requests.get(f"{API}/gyms").json()
            assert not any((g.get("gym_id") == gid) for g in listing)

            # Member's memberships/payments no longer show this gym
            m_mems = requests.get(f"{API}/me/memberships", headers=H(member_token)).json()
            assert not any(m.get("gym_id") == gid for m in m_mems)
            m_pays = requests.get(f"{API}/me/payments", headers=H(member_token)).json()
            assert not any(p.get("gym_id") == gid for p in m_pays)

            # Member notification: "has closed"
            notifs = requests.get(f"{API}/notifications", headers=H(member_token)).json()
            items = notifs if isinstance(notifs, list) else notifs.get("items", [])
            assert any("closed" in ((n.get("title") or "") + " " + (n.get("body") or n.get("message") or "")).lower()
                       for n in items), f"no 'closed' notification in {items[:3]}"

            # Post detail should also be gone (best-effort)
            pd = requests.get(f"{API}/posts/{pid}", headers=H(admin_token))
            assert pd.status_code in (404, 403, 401)

        finally:
            # Attempt cleanup in case anything failed mid-way
            requests.delete(f"{API}/admin/gyms/{gid}",
                            params={"confirm_name": name},
                            headers=H(admin_token))


# -------- Regression: protected demo gyms untouched --------
class TestProtectedGymsSafe:
    def test_demo_gyms_still_present(self, admin_token):
        listing = requests.get(f"{API}/admin/gyms", headers=H(admin_token)).json()
        names = {g.get("name") for g in listing}
        for n in PROTECTED:
            assert n in names, f"Protected demo gym missing: {n} (found {names})"

    def test_admin_can_still_load_dashboard_endpoints(self, admin_token):
        listing = requests.get(f"{API}/admin/gyms", headers=H(admin_token)).json()
        g = next(x for x in listing if x.get("name") in PROTECTED)
        gid = g.get("gym_id") or g.get("id")
        for path in ("stats", "members", "payments", "issues", "requests"):
            r = requests.get(f"{API}/admin/gyms/{gid}/{path}", headers=H(admin_token))
            assert r.status_code == 200, f"{path}: {r.status_code} {r.text[:120]}"
