from dotenv import load_dotenv
from pathlib import Path

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / ".env")

import os
import re
import uuid
import asyncio
import logging
import ipaddress
import secrets
from datetime import datetime, timezone, timedelta, date
from html import escape
from html.parser import HTMLParser
from urllib.parse import urlparse

import bcrypt
import jwt
import httpx
import requests
from fastapi import HTTPException, Request, Response
from motor.motor_asyncio import AsyncIOMotorClient

logger = logging.getLogger("gymmonitor")

client = AsyncIOMotorClient(os.environ["MONGO_URL"])
db = client[os.environ["DB_NAME"]]

JWT_ALGORITHM = "HS256"


def now_utc():
    return datetime.now(timezone.utc)


def iso(dt):
    return dt.isoformat()


def new_id(prefix):
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


# ---------------- passwords ----------------
def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(plain: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(plain.encode("utf-8"), hashed.encode("utf-8"))
    except Exception:
        return False


# ---------------- jwt ----------------
def get_jwt_secret() -> str:
    return os.environ["JWT_SECRET"]


def create_access_token(user_id: str, email: str) -> str:
    payload = {"sub": user_id, "email": email, "exp": now_utc() + timedelta(days=7), "type": "access"}
    return jwt.encode(payload, get_jwt_secret(), algorithm=JWT_ALGORITHM)


def create_refresh_token(user_id: str) -> str:
    payload = {"sub": user_id, "exp": now_utc() + timedelta(days=30), "type": "refresh"}
    return jwt.encode(payload, get_jwt_secret(), algorithm=JWT_ALGORITHM)


def set_auth_cookies(response: Response, access_token: str, refresh_token: str):
    response.set_cookie("access_token", access_token, httponly=True, secure=True,
                        samesite="none", max_age=604800, path="/")
    response.set_cookie("refresh_token", refresh_token, httponly=True, secure=True,
                        samesite="none", max_age=2592000, path="/")


def clear_auth_cookies(response: Response):
    for name in ("access_token", "refresh_token", "session_token"):
        response.delete_cookie(name, path="/")


def public_user(user: dict) -> dict:
    u = {k: v for k, v in user.items() if k not in ("password_hash", "_id")}
    return u


async def _user_from_token(token: str):
    try:
        payload = jwt.decode(token, get_jwt_secret(), algorithms=[JWT_ALGORITHM])
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid token")
    if payload.get("type") != "access":
        raise HTTPException(status_code=401, detail="Invalid token type")
    return await db.users.find_one({"user_id": payload["sub"]}, {"_id": 0})


async def get_current_user(request: Request) -> dict:
    token = request.cookies.get("access_token")
    session_token = request.cookies.get("session_token")
    auth_header = request.headers.get("Authorization", "")
    bearer = auth_header[7:] if auth_header.startswith("Bearer ") else None

    user = None
    if token:
        user = await _user_from_token(token)
    if user is None and bearer:
        try:
            user = await _user_from_token(bearer)
        except HTTPException:
            user = None
        if user is None:
            user = await _user_from_session(bearer)
    if user is None and session_token:
        user = await _user_from_session(session_token)
    if user is None:
        raise HTTPException(status_code=401, detail="Not authenticated")
    return public_user(user)


async def _user_from_session(session_token: str):
    doc = await db.sessions.find_one({"session_token": session_token}, {"_id": 0})
    if not doc:
        return None
    expires_at = doc["expires_at"]
    if isinstance(expires_at, str):
        expires_at = datetime.fromisoformat(expires_at)
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at < now_utc():
        return None
    return await db.users.find_one({"user_id": doc["user_id"]}, {"_id": 0})


async def require_admin(request: Request) -> dict:
    user = await get_current_user(request)
    if user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")
    return user


async def owned_gym(gym_id: str, admin: dict) -> dict:
    gym = await db.gyms.find_one({"gym_id": gym_id}, {"_id": 0})
    if not gym:
        raise HTTPException(status_code=404, detail="Gym not found")
    if gym["owner_id"] != admin["user_id"]:
        raise HTTPException(status_code=403, detail="You do not own this gym")
    return gym


# ---------------- notifications ----------------
async def notify(user_id: str, ntype: str, title: str, message: str, gym_id: str = None):
    await db.notifications.insert_one({
        "notification_id": new_id("ntf"),
        "user_id": user_id,
        "gym_id": gym_id,
        "type": ntype,
        "title": title,
        "message": message,
        "is_read": False,
        "created_at": iso(now_utc()),
    })
    await send_channel_notifications(user_id, title, message)


async def send_channel_notifications(user_id: str, title: str, message: str):
    """Fan a notification out to WhatsApp and SMS when those channels are configured."""
    from whatsapp import whatsapp_enabled, send_whatsapp
    from sms import sms_enabled, send_sms

    if not (whatsapp_enabled() or sms_enabled()):
        return
    user = await db.users.find_one({"user_id": user_id}, {"_id": 0, "phone": 1, "name": 1})
    if not user or not user.get("phone"):
        return
    for channel, enabled, sender, body in (
        ("whatsapp", whatsapp_enabled(), send_whatsapp, f"*GYM MONITOR*\n{title}\n\n{message}"),
        ("sms", sms_enabled(), send_sms, f"GYM MONITOR: {title}. {message}"),
    ):
        if not enabled:
            continue
        result = await asyncio.to_thread(sender, user["phone"], body)
        await db.whatsapp_log.insert_one({
            "channel": channel, "user_id": user_id, "name": user.get("name"),
            "phone": user.get("phone"), "title": title, "ok": bool(result.get("ok")),
            "status": result.get("status"), "error": result.get("error"),
            "created_at": iso(now_utc()),
        })
        if not result.get("ok"):
            logger.info(f"{channel} not delivered to {user_id}: {result.get('error')}")


async def notify_many(user_ids, ntype: str, title: str, message: str, gym_id: str = None):
    """Notify a list of users with bounded concurrency so large fan-outs stay fast."""
    limit = asyncio.Semaphore(5)

    async def one(uid):
        async with limit:
            await notify(uid, ntype, title, message, gym_id)

    await asyncio.gather(*(one(uid) for uid in user_ids))


# ---------------- membership calculations ----------------
def add_months(d: date, months: int) -> date:
    y = d.year + (d.month - 1 + months) // 12
    m = (d.month - 1 + months) % 12 + 1
    day = min(d.day, [31, 29 if y % 4 == 0 and (y % 100 != 0 or y % 400 == 0) else 28,
                      31, 30, 31, 30, 31, 31, 30, 31, 30, 31][m - 1])
    return date(y, m, day)


def parse_date(value) -> date:
    if isinstance(value, date):
        return value
    return datetime.fromisoformat(str(value)[:10]).date()


def enrich_membership(m: dict) -> dict:
    today = now_utc().date()
    expiry = parse_date(m["expiry_date"])
    days_remaining = (expiry - today).days
    m = dict(m)
    m["days_remaining"] = days_remaining
    status = m.get("status", "active")
    if status not in ("suspended", "rejected"):
        status = "active" if days_remaining >= 0 else "expired"
    m["status"] = status
    next_due = parse_date(m.get("next_due_date") or m["expiry_date"])
    overdue_days = (today - next_due).days
    payment_status = m.get("payment_status", "paid")
    if payment_status != "paid":
        payment_status = "overdue" if overdue_days > 0 else "due"
    m["overdue_days"] = max(0, overdue_days)
    m["payment_status"] = payment_status
    if status == "expired":
        display = "EXPIRED"
    elif status == "suspended":
        display = "SUSPENDED"
    elif payment_status in ("due", "overdue"):
        display = "PAYMENT DUE"
    elif days_remaining <= 7:
        display = "EXPIRING SOON"
    else:
        display = "ACTIVE"
    m["display_status"] = display
    return m


# ---------------- object storage ----------------
STORAGE_BASE = (os.environ.get("INTEGRATION_PROXY_URL") or "").strip() or "https://integrations.emergentagent.com"
STORAGE_URL = STORAGE_BASE.rstrip("/") + "/objstore/api/v1/storage"
EMERGENT_KEY = os.environ.get("EMERGENT_LLM_KEY")
APP_NAME = "gym-monitor"
storage_key = None

MIME_TYPES = {"jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png",
              "gif": "image/gif", "webp": "image/webp"}


def init_storage(force: bool = False):
    global storage_key
    if storage_key and not force:
        return storage_key
    resp = requests.post(f"{STORAGE_URL}/init", json={"emergent_key": EMERGENT_KEY}, timeout=30)
    resp.raise_for_status()
    storage_key = resp.json()["storage_key"]
    return storage_key


def put_object(path: str, data: bytes, content_type: str) -> dict:
    key = init_storage()
    resp = requests.put(f"{STORAGE_URL}/objects/{path}",
                        headers={"X-Storage-Key": key, "Content-Type": content_type},
                        data=data, timeout=120)
    if resp.status_code == 404:
        key = init_storage(force=True)
        resp = requests.put(f"{STORAGE_URL}/objects/{path}",
                            headers={"X-Storage-Key": key, "Content-Type": content_type},
                            data=data, timeout=120)
    resp.raise_for_status()
    return resp.json()


def get_object(path: str):
    key = init_storage()
    resp = requests.get(f"{STORAGE_URL}/objects/{path}", headers={"X-Storage-Key": key}, timeout=60)
    resp.raise_for_status()
    return resp.content, resp.headers.get("Content-Type", "application/octet-stream")


# ---------------- email ----------------
EMAIL_BASE_URL = "https://integrations.emergentagent.com"
EMAIL_KEY = os.environ.get("EMERGENT_EMAIL_KEY")
EMAIL_FROM_NAME = os.environ.get("EMAIL_FROM_NAME", "GYM MONITOR")

_SHORTENERS = ("bit.ly", "tinyurl.com", "t.co", "is.gd", "cutt.ly", "goo.gl", "rebrand.ly")
_CRED_ASK = ("reply with your password", "reply with the code", "send your password", "cvv",
             "send us your password", "enter your password below", "confirm your card number",
             "your full card number", "seed phrase", "recovery phrase", "verify your card",
             "social security number", "confirm your bank details")
_HOSTISH = re.compile(r"\b(?:https?://)?((?:[a-z0-9-]+\.)+[a-z]{2,})", re.I)


def _host_ok(host: str) -> bool:
    if not host or "xn--" in host:
        return False
    try:
        ipaddress.ip_address(host)
        return False
    except ValueError:
        pass
    return not any(host == s or host.endswith("." + s) for s in _SHORTENERS)


def _same_site(shown: str, real: str) -> bool:
    return shown == real or real.endswith("." + shown) or shown.endswith("." + real)


class _EmailScan(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags, self.urls, self.anchors = set(), [], []
        self._href, self._text = None, []

    def handle_starttag(self, tag, attrs):
        self.tags.add(tag.lower())
        self.urls += [v for k, v in attrs if k.lower() in ("href", "src") and v]
        if tag.lower() == "a":
            self._href = dict((k.lower(), v) for k, v in attrs).get("href")
            self._text = []

    def handle_data(self, data):
        if self._href is not None:
            self._text.append(data)

    def handle_endtag(self, tag):
        if tag.lower() == "a" and self._href is not None:
            self.anchors.append((self._href, "".join(self._text)))
            self._href, self._text = None, []


def _assert_safe_email(subject: str, html: str) -> None:
    scan = _EmailScan()
    scan.feed(html)
    if scan.tags & {"form", "input", "textarea", "select"}:
        raise ValueError("No forms or input fields in email (G2)")
    body = f"{subject}\n{html}".lower()
    for p in _CRED_ASK:
        if p in body:
            raise ValueError(f"Email asks the recipient for credentials: {p!r} (G2)")
    for url in scan.urls:
        low = url.strip().lower()
        if low.startswith(("mailto:", "tel:", "cid:", "#")):
            continue
        if not low.startswith("https://"):
            raise ValueError(f"Email links/assets must be absolute https: {url!r} (G3)")
        host = urlparse(low).hostname or ""
        if not _host_ok(host) or urlparse(low).username is not None:
            raise ValueError(f"Shortened, numeric-host or credential-bearing URL: {url!r} (G3)")
    for href, text in scan.anchors:
        real = urlparse(href.strip().lower()).hostname or ""
        if not real:
            continue
        for m in _HOSTISH.finditer(text):
            if not _same_site(m.group(1).lower(), real):
                raise ValueError(f"Anchor text {m.group(1)!r} != real link host {real!r} (G3)")


def email_template(heading: str, lines: list) -> str:
    paras = "".join(f'<p style="margin:0 0 12px;color:#3f3f46">{escape(l)}</p>' for l in lines)
    return (
        '<table role="presentation" width="100%" style="background:#f4f4f5"><tr><td align="center" '
        'style="padding:24px"><table role="presentation" width="100%" style="max-width:520px;'
        'background:#ffffff;border:1px solid #e4e4e7;border-radius:8px"><tr><td style="padding:24px;'
        'font-family:Arial,Helvetica,sans-serif">'
        f'<p style="margin:0 0 8px;font-size:12px;letter-spacing:2px;color:#71717a">'
        f'{escape(EMAIL_FROM_NAME)}</p>'
        f'<h1 style="margin:0 0 16px;font-size:20px;color:#18181b">{escape(heading)}</h1>'
        f'{paras}'
        f'<p style="font-size:12px;color:#a1a1aa;margin-top:20px">Sent by {escape(EMAIL_FROM_NAME)}. '
        'We never ask for your password or card details by email.</p>'
        '</td></tr></table></td></tr></table>'
    )


async def send_email(*, to: str, subject: str, html: str) -> str | None:
    if not to or not EMAIL_KEY:
        return None
    try:
        _assert_safe_email(subject, html)
        payload = {"to": [to], "subject": subject, "html": html, "from_name": EMAIL_FROM_NAME}
        async with httpx.AsyncClient(timeout=30) as http:
            resp = await http.post(f"{EMAIL_BASE_URL}/api/v1/email/send",
                                   headers={"X-Email-Key": EMAIL_KEY}, json=payload)
        resp.raise_for_status()
        return resp.json().get("id")
    except Exception as e:
        logger.error(f"Email send failed: {e}")
        return None
