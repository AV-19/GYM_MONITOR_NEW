"""Backend tests for the manual email registration bug fix (iteration 10).

Covers:
- Global RequestValidationError handler returns a single readable `detail` string
- Explicit register() phone normalisation and 10-digit rule
- Duplicate email / phone / Google-account messages
- Email tolerance (case + surrounding spaces)
- Regression on demo logins
"""
import os
import re
import uuid
import pytest
import requests

BASE_URL = os.environ["REACT_APP_BACKEND_URL"].rstrip("/")
API = f"{BASE_URL}/api"

TEST_PREFIX = "TEST_"


@pytest.fixture(scope="module")
def s():
    return requests.Session()


def _rand_email():
    return f"{TEST_PREFIX}{uuid.uuid4().hex[:8]}@example.com"


def _rand_phone():
    # ensure 10 digits and unlikely collision
    return "98" + str(uuid.uuid4().int)[:8]


created_users = []  # (email, phone)


# ---------- Validation handler ----------
class TestValidationHandler:
    def test_missing_field_returns_readable_string(self, s):
        r = s.post(f"{API}/auth/register", json={"email": "a@b.com"})
        assert r.status_code == 422
        detail = r.json().get("detail")
        assert isinstance(detail, str), f"detail must be string, got {type(detail)}: {detail}"
        assert "required" in detail.lower()

    def test_bad_email_returns_readable_string(self, s):
        r = s.post(f"{API}/auth/register", json={
            "name": "Ab", "email": "abc@abc", "phone": "9876543210", "password": "secret1"
        })
        assert r.status_code == 422
        detail = r.json()["detail"]
        assert isinstance(detail, str)
        assert "email" in detail.lower()

    def test_short_password_returns_readable_string(self, s):
        r = s.post(f"{API}/auth/register", json={
            "name": "Ab", "email": _rand_email(), "phone": "9876543210", "password": "abc"
        })
        assert r.status_code == 422
        detail = r.json()["detail"]
        assert isinstance(detail, str)
        assert "password" in detail.lower() and "6" in detail

    def test_short_name_returns_readable_string(self, s):
        r = s.post(f"{API}/auth/register", json={
            "name": "A", "email": _rand_email(), "phone": "9876543210", "password": "secret1"
        })
        assert r.status_code == 422
        detail = r.json()["detail"]
        assert isinstance(detail, str)
        assert "name" in detail.lower() or "full" in detail.lower()

    def test_posts_missing_field_readable(self, s):
        # login as demo user to hit an auth-required endpoint with missing body
        lr = s.post(f"{API}/auth/login",
                    json={"email": "rahul@example.com", "password": "User@123"})
        assert lr.status_code == 200, lr.text
        token = lr.json()["token"]
        r = s.post(f"{API}/posts", json={}, headers={"Authorization": f"Bearer {token}"})
        # Expect 422 with a string detail (not pydantic array)
        assert r.status_code in (400, 422)
        body = r.json()
        assert isinstance(body.get("detail"), str)


# ---------- register() business rules ----------
class TestRegisterBusinessRules:
    def test_short_phone_gives_friendly_message(self, s):
        r = s.post(f"{API}/auth/register", json={
            "name": "Ab", "email": _rand_email(), "phone": "123456", "password": "secret1"
        })
        assert r.status_code == 400
        assert "10" in r.json()["detail"]

    def test_successful_registration_and_normalisation(self, s):
        email = _rand_email()
        phone_typed = "+91 98765 " + str(uuid.uuid4().int)[:5]
        r = s.post(f"{API}/auth/register", json={
            "name": "TEST User", "email": f"  {email.upper()}  ",
            "phone": phone_typed, "password": "secret1"
        })
        assert r.status_code == 200, r.text
        data = r.json()
        assert data["user"]["email"] == email.lower()
        assert data["token"]
        # phone stored normalised (digits + optional +)
        stored_phone = re.sub(r"[^\d+]", "", phone_typed)
        created_users.append((email.lower(), stored_phone))

        # can login with the lowercase email
        lr = s.post(f"{API}/auth/login", json={"email": email.lower(), "password": "secret1"})
        assert lr.status_code == 200

    def test_duplicate_email_message(self, s):
        # register a fresh user
        email = _rand_email()
        phone = _rand_phone()
        r1 = s.post(f"{API}/auth/register", json={
            "name": "TEST Dup", "email": email, "phone": phone, "password": "secret1"
        })
        assert r1.status_code == 200, r1.text
        created_users.append((email, phone))
        # try duplicate email
        r2 = s.post(f"{API}/auth/register", json={
            "name": "TEST Dup2", "email": email, "phone": _rand_phone(), "password": "secret1"
        })
        assert r2.status_code == 400
        assert "already exists" in r2.json()["detail"].lower()

    def test_duplicate_phone_message(self, s):
        email = _rand_email()
        phone = _rand_phone()
        r1 = s.post(f"{API}/auth/register", json={
            "name": "TEST Ph", "email": email, "phone": phone, "password": "secret1"
        })
        assert r1.status_code == 200
        created_users.append((email, phone))
        r2 = s.post(f"{API}/auth/register", json={
            "name": "TEST Ph2", "email": _rand_email(), "phone": phone, "password": "secret1"
        })
        assert r2.status_code == 400
        assert "phone" in r2.json()["detail"].lower()

    def test_google_account_email_message(self, s):
        # Insert a google user directly via login attempt won't work; use pymongo
        from pymongo import MongoClient
        mongo_url = os.environ["MONGO_URL"]
        db_name = os.environ["DB_NAME"]
        client = MongoClient(mongo_url)
        db = client[db_name]
        email = f"{TEST_PREFIX}google_{uuid.uuid4().hex[:6]}@example.com".lower()
        db.users.insert_one({
            "user_id": f"user_{uuid.uuid4().hex[:8]}",
            "name": "TEST Google", "email": email, "phone": "",
            "password_hash": None, "role": "user", "auth_provider": "google",
        })
        try:
            r = s.post(f"{API}/auth/register", json={
                "name": "TEST Foo", "email": email, "phone": _rand_phone(), "password": "secret1"
            })
            assert r.status_code == 400
            detail = r.json()["detail"].lower()
            assert "google" in detail and ("continue with google" in detail or "forgot" in detail)
        finally:
            db.users.delete_one({"email": email})
            client.close()

    def test_admin_registration(self, s):
        email = _rand_email()
        phone = _rand_phone()
        r = s.post(f"{API}/auth/register", json={
            "name": "TEST Admin", "email": email, "phone": phone,
            "password": "secret1", "role": "admin"
        })
        assert r.status_code == 200
        assert r.json()["user"]["role"] == "admin"
        created_users.append((email, phone))

    def test_null_dob_gender_accepted(self, s):
        email = _rand_email()
        r = s.post(f"{API}/auth/register", json={
            "name": "TEST Null", "email": email, "phone": _rand_phone(),
            "password": "secret1", "dob": None, "gender": None
        })
        assert r.status_code == 200
        created_users.append((email, ""))


# ---------- regression ----------
class TestRegression:
    def test_demo_admin_login(self, s):
        r = s.post(f"{API}/auth/login",
                   json={"email": "owner@fitzone.in", "password": "Admin@123"})
        assert r.status_code == 200
        assert r.json()["user"]["role"] == "admin"

    def test_demo_member_login(self, s):
        r = s.post(f"{API}/auth/login",
                   json={"email": "rahul@example.com", "password": "User@123"})
        assert r.status_code == 200


# ---------- cleanup ----------
def teardown_module(module):
    try:
        from pymongo import MongoClient
        client = MongoClient(os.environ["MONGO_URL"])
        db = client[os.environ["DB_NAME"]]
        emails = [e for e, _ in created_users]
        if emails:
            db.users.delete_many({"email": {"$in": emails}})
        client.close()
    except Exception as ex:
        print(f"cleanup failed: {ex}")
