"""Backend tests for the two new features:
   1. Pause Instead (visibility toggle): PUT /api/admin/gyms/{gym_id}/visibility
   2. Export Before Delete: GET /api/admin/gyms/{gym_id}/export?kind=members|payments

Rules:
- Only throwaway TEST_ gyms are created + deleted here.
- Demo gyms 'FitZone Fitness Center', 'Iron Temple Gym', 'GYM FITNESS BAUCHHAR'
  are pause-tested only briefly and MUST be left LIVE at the end.
"""
import os
import time
import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "https://member-track-21.preview.emergentagent.com").rstrip("/")
API = f"{BASE_URL}/api"

ADMIN = {"email": "owner@fitzone.in", "password": "Admin@123"}
MEMBER = {"email": "rahul@example.com", "password": "User@123"}
PROTECTED = {"FitZone Fitness Center", "Iron Temple Gym", "GYM FITNESS BAUCHHAR"}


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
        "name": "TEST OtherOwnerVE",
        "email": f"TEST_owner_ve_{ts}_{os.getpid()}@example.com",
        "phone": f"98{(ts + os.getpid()) % 100000000:08d}",
        "password": "Passw0rd!",
        "role": "admin",
    }
    r = requests.post(f"{API}/auth/register", json=payload)
    assert r.status_code == 200, r.text
    return r.json()["token"]


def _create_gym(token, name):
    r = requests.post(f"{API}/admin/gyms", json={
        "name": name, "address": "TEST address", "city": "Bengaluru",
        "phone": "9999999999",
        "plans": [{"plan_id": "monthly", "name": "Monthly", "price": 1000, "duration_months": 1}],
    }, headers=H(token))
    assert r.status_code in (200, 201), r.text
    return r.json().get("gym_id") or r.json().get("id")


def _delete_gym(token, gid, name):
    return requests.delete(f"{API}/admin/gyms/{gid}",
                           params={"confirm_name": name}, headers=H(token))


def _fitzone_gid(admin_token):
    listing = requests.get(f"{API}/admin/gyms", headers=H(admin_token)).json()
    g = next((x for x in listing if x.get("name") == "FitZone Fitness Center"), None)
    assert g is not None, "FitZone demo gym missing"
    return g.get("gym_id") or g.get("id")


# ================ VISIBILITY (pause) ================
class TestVisibilityToggle:
    def test_visibility_requires_auth(self):
        r = requests.put(f"{API}/admin/gyms/x/visibility", json={"hidden": True})
        assert r.status_code in (401, 403)

    def test_visibility_forbidden_for_member(self, admin_token, member_token):
        gid = _fitzone_gid(admin_token)
        r = requests.put(f"{API}/admin/gyms/{gid}/visibility",
                         json={"hidden": True}, headers=H(member_token))
        assert r.status_code in (401, 403)

    def test_visibility_forbidden_for_other_owner(self, admin_token, other_admin_token):
        gid = _fitzone_gid(admin_token)
        r = requests.put(f"{API}/admin/gyms/{gid}/visibility",
                         json={"hidden": True}, headers=H(other_admin_token))
        assert r.status_code in (403, 404)

    def test_pause_hides_from_public_and_notifies(self, admin_token, member_token):
        name = f"TEST_pause_{int(time.time())}"
        gid = _create_gym(admin_token, name)
        try:
            # confirm visible before
            pub = requests.get(f"{API}/gyms").json()
            assert any(g.get("gym_id") == gid for g in pub)

            # clear notifs
            requests.post(f"{API}/notifications/read-all", headers=H(member_token))

            # Add member to gym so notification fires
            # (create membership directly via join+accept)
            me = requests.get(f"{API}/auth/me", headers=H(member_token)).json()
            rq = requests.post(f"{API}/gyms/{gid}/join", json={
                "name": me.get("name") or "Rahul",
                "phone": me.get("phone") or "9000000000",
                "email": me["email"], "plan_id": "monthly",
                "start_date": "2026-01-15", "message": "TEST pause",
            }, headers=H(member_token))
            assert rq.status_code in (200, 201), rq.text
            req_id = rq.json().get("request_id") or rq.json().get("id")
            ac = requests.post(f"{API}/admin/requests/{req_id}/accept",
                               headers=H(admin_token))
            assert ac.status_code in (200, 201), ac.text

            # PAUSE
            r = requests.put(f"{API}/admin/gyms/{gid}/visibility",
                             json={"hidden": True}, headers=H(admin_token))
            assert r.status_code == 200, r.text
            assert r.json()["is_hidden"] is True

            # gym disappears from public list
            pub2 = requests.get(f"{API}/gyms").json()
            assert not any(g.get("gym_id") == gid for g in pub2)

            # gym still visible in admin listing with is_hidden true
            admin_list = requests.get(f"{API}/admin/gyms", headers=H(admin_token)).json()
            hit = next((g for g in admin_list if (g.get("gym_id") or g.get("id")) == gid), None)
            assert hit and hit.get("is_hidden") is True

            # member notification about pause
            time.sleep(0.5)
            notifs = requests.get(f"{API}/notifications", headers=H(member_token)).json()
            items = notifs if isinstance(notifs, list) else notifs.get("items", [])
            assert any("paused" in ((n.get("title") or "") + " " + (n.get("body") or n.get("message") or "")).lower()
                       for n in items), f"missing paused notif: {items[:3]}"

            # UNPAUSE restores
            r2 = requests.put(f"{API}/admin/gyms/{gid}/visibility",
                              json={"hidden": False}, headers=H(admin_token))
            assert r2.status_code == 200
            assert r2.json()["is_hidden"] is False
            pub3 = requests.get(f"{API}/gyms").json()
            assert any(g.get("gym_id") == gid for g in pub3)
        finally:
            _delete_gym(admin_token, gid, name)

    def test_paused_gym_rejects_new_join_400(self, admin_token, member_token, other_admin_token):
        # create a gym owned by 'other_admin' so member (rahul) is not member and can try join
        name = f"TEST_paused_join_{int(time.time())}"
        gid = _create_gym(other_admin_token, name)
        try:
            # pause it
            r = requests.put(f"{API}/admin/gyms/{gid}/visibility",
                             json={"hidden": True}, headers=H(other_admin_token))
            assert r.status_code == 200, r.text

            # rahul tries to join -> must be 400
            me = requests.get(f"{API}/auth/me", headers=H(member_token)).json()
            rq = requests.post(f"{API}/gyms/{gid}/join", json={
                "name": me.get("name") or "Rahul",
                "phone": me.get("phone") or "9000000000",
                "email": me["email"], "plan_id": "monthly",
                "start_date": "2026-01-15", "message": "TEST paused join",
            }, headers=H(member_token))
            assert rq.status_code == 400, rq.text
            detail = (rq.json().get("detail") or "").lower()
            assert "not accepting" in detail or "paused" in detail, detail
        finally:
            _delete_gym(other_admin_token, gid, name)

    def test_paused_data_intact_and_survives_profile_save(self, admin_token, member_token):
        name = f"TEST_paused_data_{int(time.time())}"
        gid = _create_gym(admin_token, name)
        try:
            # add member + payment
            me = requests.get(f"{API}/auth/me", headers=H(member_token)).json()
            rq = requests.post(f"{API}/gyms/{gid}/join", json={
                "name": me.get("name") or "Rahul",
                "phone": me.get("phone") or "9000000000",
                "email": me["email"], "plan_id": "monthly",
                "start_date": "2026-01-15",
            }, headers=H(member_token))
            assert rq.status_code in (200, 201), rq.text
            req_id = rq.json().get("request_id") or rq.json().get("id")
            requests.post(f"{API}/admin/requests/{req_id}/accept", headers=H(admin_token))
            members = requests.get(f"{API}/admin/gyms/{gid}/members", headers=H(admin_token)).json()
            assert members
            mid = members[0].get("membership_id") or members[0].get("id")
            requests.post(f"{API}/admin/payments",
                          json={"gym_id": gid, "membership_id": mid, "amount": 500,
                                "payment_method": "cash", "notes": "TEST pause payment"},
                          headers=H(admin_token))

            stats_before = requests.get(f"{API}/admin/gyms/{gid}/stats", headers=H(admin_token)).json()
            pays_before = requests.get(f"{API}/admin/gyms/{gid}/payments", headers=H(admin_token)).json()

            # PAUSE
            requests.put(f"{API}/admin/gyms/{gid}/visibility",
                         json={"hidden": True}, headers=H(admin_token))

            # Member can still see membership + payments
            m_mems = requests.get(f"{API}/me/memberships", headers=H(member_token)).json()
            assert any(m.get("gym_id") == gid for m in m_mems)
            m_pays = requests.get(f"{API}/me/payments", headers=H(member_token)).json()
            assert any(p.get("gym_id") == gid for p in m_pays)

            # Owner stats/members/payments still work
            stats_after = requests.get(f"{API}/admin/gyms/{gid}/stats", headers=H(admin_token)).json()
            pays_after = requests.get(f"{API}/admin/gyms/{gid}/payments", headers=H(admin_token)).json()
            assert stats_after["total_members"] == stats_before["total_members"]
            assert len(pays_after) == len(pays_before)

            # PUT /admin/gyms/{gid} with is_hidden False in payload must NOT unpause
            profile = requests.get(f"{API}/gyms/{gid}").status_code
            # gym is hidden so public GET returns 404 — that's OK
            payload = {
                "name": name, "address": "TEST address updated",
                "city": "Bengaluru", "phone": "9999999999",
                "is_hidden": False,  # sneaky attempt via profile save
            }
            up = requests.put(f"{API}/admin/gyms/{gid}", json=payload, headers=H(admin_token))
            assert up.status_code == 200, up.text

            # Still hidden!
            admin_list = requests.get(f"{API}/admin/gyms", headers=H(admin_token)).json()
            hit = next(g for g in admin_list if (g.get("gym_id") or g.get("id")) == gid)
            assert hit.get("is_hidden") is True, "profile save must NOT change is_hidden"

            # Now unpause explicitly and confirm reverse (profile save with is_hidden=True doesn't re-pause)
            requests.put(f"{API}/admin/gyms/{gid}/visibility",
                         json={"hidden": False}, headers=H(admin_token))
            payload2 = dict(payload); payload2["is_hidden"] = True
            up2 = requests.put(f"{API}/admin/gyms/{gid}", json=payload2, headers=H(admin_token))
            assert up2.status_code == 200
            admin_list2 = requests.get(f"{API}/admin/gyms", headers=H(admin_token)).json()
            hit2 = next(g for g in admin_list2 if (g.get("gym_id") or g.get("id")) == gid)
            assert hit2.get("is_hidden") is False, "profile save must NOT change is_hidden"
        finally:
            _delete_gym(admin_token, gid, name)


# ================ EXPORT CSV ================
class TestExportCsv:
    def test_export_requires_auth(self):
        r = requests.get(f"{API}/admin/gyms/any/export", params={"kind": "members"})
        assert r.status_code in (401, 403)

    def test_export_forbidden_for_member(self, admin_token, member_token):
        gid = _fitzone_gid(admin_token)
        r = requests.get(f"{API}/admin/gyms/{gid}/export",
                         params={"kind": "members"}, headers=H(member_token))
        assert r.status_code in (401, 403)

    def test_export_forbidden_for_other_owner(self, admin_token, other_admin_token):
        gid = _fitzone_gid(admin_token)
        r = requests.get(f"{API}/admin/gyms/{gid}/export",
                         params={"kind": "members"}, headers=H(other_admin_token))
        assert r.status_code in (403, 404)

    def test_export_members_csv_headers_and_row(self, admin_token):
        gid = _fitzone_gid(admin_token)
        r = requests.get(f"{API}/admin/gyms/{gid}/export",
                         params={"kind": "members"}, headers=H(admin_token))
        assert r.status_code == 200, r.text
        assert r.headers.get("content-type", "").startswith("text/csv")
        cd = r.headers.get("content-disposition", "")
        assert "attachment" in cd and ".csv" in cd
        body = r.text
        # header row includes the promised fields
        first_line = body.splitlines()[0]
        for h in ["Membership ID", "Name", "Phone", "Plan", "Fee", "Payment Status"]:
            assert h in first_line, f"missing header {h} in {first_line}"
        # at least one member row
        assert len(body.splitlines()) >= 2

    def test_export_payments_csv_headers(self, admin_token):
        gid = _fitzone_gid(admin_token)
        r = requests.get(f"{API}/admin/gyms/{gid}/export",
                         params={"kind": "payments"}, headers=H(admin_token))
        assert r.status_code == 200, r.text
        assert r.headers.get("content-type", "").startswith("text/csv")
        first_line = r.text.splitlines()[0]
        for h in ["Receipt", "Member", "Plan", "Amount", "Method", "Payment Date", "Status"]:
            assert h in first_line, f"missing header {h} in {first_line}"

    def test_export_unknown_kind_falls_back_to_members(self, admin_token):
        gid = _fitzone_gid(admin_token)
        r = requests.get(f"{API}/admin/gyms/{gid}/export",
                         params={"kind": "banana"}, headers=H(admin_token))
        assert r.status_code == 200
        # header must be members-shaped
        assert "Membership ID" in r.text.splitlines()[0]
        # filename encodes members
        cd = r.headers.get("content-disposition", "")
        assert "members" in cd.lower()


# ================ FINAL STATE — ensure demo gyms LIVE ================
class TestFinalStateLive:
    def test_all_protected_gyms_live_at_end(self, admin_token):
        listing = requests.get(f"{API}/admin/gyms", headers=H(admin_token)).json()
        for g in listing:
            if g.get("name") in PROTECTED and g.get("is_hidden"):
                gid = g.get("gym_id") or g.get("id")
                requests.put(f"{API}/admin/gyms/{gid}/visibility",
                             json={"hidden": False}, headers=H(admin_token))
        listing2 = requests.get(f"{API}/admin/gyms", headers=H(admin_token)).json()
        for g in listing2:
            if g.get("name") in PROTECTED:
                assert not g.get("is_hidden"), f"{g['name']} still hidden!"
