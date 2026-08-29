import os
import re
import secrets
from datetime import timedelta
from typing import Optional

import httpx
import jwt
from fastapi import APIRouter, HTTPException, Request, Response, Depends
from pydantic import BaseModel, EmailStr, Field

from core import (db, now_utc, iso, new_id, hash_password, verify_password, create_access_token,
                  create_refresh_token, set_auth_cookies, clear_auth_cookies, public_user,
                  get_current_user, get_jwt_secret, JWT_ALGORITHM, send_email, email_template,
                  logger)

router = APIRouter(prefix="/api/auth", tags=["auth"])

MAX_ATTEMPTS = 5
LOCK_MINUTES = 15


class RegisterIn(BaseModel):
    name: str = Field(min_length=2)
    email: EmailStr
    phone: str
    password: str = Field(min_length=6)
    role: str = "user"
    profile_photo: Optional[str] = None
    dob: Optional[str] = None
    gender: Optional[str] = None
    admin_code: Optional[str] = None  # deprecated, no longer required


class LoginIn(BaseModel):
    email: Optional[str] = None
    phone: Optional[str] = None
    password: str


class ForgotIn(BaseModel):
    email: EmailStr


class ResetIn(BaseModel):
    token: str
    password: str = Field(min_length=6)


class ProfileIn(BaseModel):
    name: Optional[str] = None
    email: Optional[EmailStr] = None
    phone: Optional[str] = None
    profile_photo: Optional[str] = None
    dob: Optional[str] = None
    gender: Optional[str] = None


ADMIN_VERIFICATION_CODE = "GYMOWNER2026"


@router.post("/register")
async def register(payload: RegisterIn, response: Response):
    email = payload.email.lower().strip()
    phone = re.sub(r"[^\d+]", "", payload.phone or "")
    if len(re.sub(r"\D", "", phone)) < 10:
        raise HTTPException(status_code=400, detail="Please enter a valid 10-digit phone number")
    existing = await db.users.find_one({"email": email}, {"_id": 0, "auth_provider": 1})
    if existing:
        if existing.get("auth_provider") == "google":
            raise HTTPException(status_code=400, detail=(
                "This email is already registered with Google sign-in. Use 'Continue with Google', "
                "or set a password using 'Forgot password'."))
        raise HTTPException(status_code=400, detail=(
            "An account with this email already exists. Please sign in instead."))
    if await db.users.find_one({"phone": phone}):
        raise HTTPException(status_code=400, detail=(
            "An account with this phone number already exists. Please sign in instead."))
    role = payload.role if payload.role in ("user", "admin") else "user"
    user = {
        "user_id": new_id("user"),
        "name": payload.name.strip(),
        "email": email,
        "phone": phone,
        "password_hash": hash_password(payload.password),
        "role": role,
        "profile_photo": payload.profile_photo,
        "dob": payload.dob,
        "gender": payload.gender,
        "email_verified": False,
        "phone_verified": False,
        "auth_provider": "password",
        "created_at": iso(now_utc()),
        "updated_at": iso(now_utc()),
    }
    await db.users.insert_one(dict(user))
    access = create_access_token(user["user_id"], email)
    set_auth_cookies(response, access, create_refresh_token(user["user_id"]))
    await send_email(to=email, subject="Welcome to GYM MONITOR",
                     html=email_template("Welcome to GYM MONITOR", [
                         f"Hi {user['name']}, your account is ready.",
                         "You can now discover gyms, request a membership and track your fees.",
                     ]))
    return {"user": public_user(user), "token": access}


@router.post("/login")
async def login(payload: LoginIn, request: Request, response: Response):
    query = ({"email": payload.email.lower().strip()} if payload.email
             else {"phone": re.sub(r"[^\d+]", "", payload.phone or "")})
    ident = f"{request.client.host if request.client else 'na'}:{list(query.values())[0]}"
    attempt = await db.login_attempts.find_one({"identifier": ident}, {"_id": 0})
    if attempt and attempt.get("count", 0) >= MAX_ATTEMPTS:
        locked_until = attempt.get("locked_until")
        if locked_until and locked_until > iso(now_utc()):
            raise HTTPException(status_code=429, detail="Too many failed attempts. Try again in 15 minutes.")
    user = await db.users.find_one(query)
    if not user or not user.get("password_hash") or not verify_password(payload.password, user["password_hash"]):
        count = (attempt.get("count", 0) if attempt else 0) + 1
        await db.login_attempts.update_one(
            {"identifier": ident},
            {"$set": {"identifier": ident, "count": count,
                      "locked_until": iso(now_utc() + timedelta(minutes=LOCK_MINUTES))}},
            upsert=True)
        raise HTTPException(status_code=401, detail="Invalid credentials")
    await db.login_attempts.delete_one({"identifier": ident})
    access = create_access_token(user["user_id"], user["email"])
    set_auth_cookies(response, access, create_refresh_token(user["user_id"]))
    return {"user": public_user(user), "token": access}


@router.post("/logout")
async def logout(request: Request, response: Response):
    session_token = request.cookies.get("session_token")
    if session_token:
        await db.sessions.delete_one({"session_token": session_token})
    clear_auth_cookies(response)
    return {"status": "ok"}


@router.get("/me")
async def me(user: dict = Depends(get_current_user)):
    return user


@router.put("/me")
async def update_me(payload: ProfileIn, user: dict = Depends(get_current_user)):
    updates = {k: v for k, v in payload.model_dump().items() if v is not None}
    if "email" in updates:
        updates["email"] = updates["email"].lower()
        clash = await db.users.find_one({"email": updates["email"], "user_id": {"$ne": user["user_id"]}})
        if clash:
            raise HTTPException(status_code=400, detail="Email already in use")
    updates["updated_at"] = iso(now_utc())
    await db.users.update_one({"user_id": user["user_id"]}, {"$set": updates})
    return await db.users.find_one({"user_id": user["user_id"]}, {"_id": 0, "password_hash": 0})


@router.post("/refresh")
async def refresh(request: Request, response: Response):
    token = request.cookies.get("refresh_token")
    if not token:
        raise HTTPException(status_code=401, detail="No refresh token")
    try:
        payload = jwt.decode(token, get_jwt_secret(), algorithms=[JWT_ALGORITHM])
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid refresh token")
    if payload.get("type") != "refresh":
        raise HTTPException(status_code=401, detail="Invalid token type")
    user = await db.users.find_one({"user_id": payload["sub"]}, {"_id": 0})
    if not user:
        raise HTTPException(status_code=401, detail="User not found")
    access = create_access_token(user["user_id"], user["email"])
    set_auth_cookies(response, access, create_refresh_token(user["user_id"]))
    return {"token": access}


@router.post("/forgot-password")
async def forgot_password(payload: ForgotIn):
    email = payload.email.lower().strip()
    user = await db.users.find_one({"email": email}, {"_id": 0})
    if user:
        token = secrets.token_urlsafe(32)
        await db.password_reset_tokens.insert_one({
            "token": token, "user_id": user["user_id"], "used": False,
            "expires_at": now_utc() + timedelta(hours=1),
        })
        link = f"{os.environ['FRONTEND_URL'].rstrip('/')}/reset-password?token={token}"
        logger.info(f"Password reset link for {email}: {link}")
        await send_email(to=email, subject="Reset your GYM MONITOR password",
                         html=email_template("Password reset requested", [
                             f"Hi {user['name']}, use the secure link below to set a new password. "
                             "It expires in 1 hour.",
                             link,
                         ]))
        return {"status": "sent", "reset_token": token}
    return {"status": "sent"}


@router.post("/reset-password")
async def reset_password(payload: ResetIn):
    doc = await db.password_reset_tokens.find_one({"token": payload.token})
    if not doc or doc.get("used"):
        raise HTTPException(status_code=400, detail="Invalid or already used reset token")
    expires_at = doc["expires_at"]
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=now_utc().tzinfo)
    if expires_at < now_utc():
        raise HTTPException(status_code=400, detail="Reset token expired")
    await db.users.update_one({"user_id": doc["user_id"]},
                             {"$set": {"password_hash": hash_password(payload.password)}})
    await db.password_reset_tokens.update_one({"token": payload.token}, {"$set": {"used": True}})
    return {"status": "ok"}


@router.post("/session")
async def google_session(request: Request, response: Response):
    session_id = request.headers.get("X-Session-ID") or (await request.json()).get("session_id")
    if not session_id:
        raise HTTPException(status_code=400, detail="session_id required")
    async with httpx.AsyncClient(timeout=30) as http:
        resp = await http.get("https://demobackend.emergentagent.com/auth/v1/env/oauth/session-data",
                              headers={"X-Session-ID": session_id})
    if resp.status_code != 200:
        raise HTTPException(status_code=401, detail="Invalid session")
    data = resp.json()
    email = data["email"].lower()
    user = await db.users.find_one({"email": email}, {"_id": 0})
    if not user:
        user = {
            "user_id": new_id("user"), "name": data.get("name") or email.split("@")[0],
            "email": email, "phone": "", "password_hash": None, "role": "user",
            "profile_photo": data.get("picture"), "dob": None, "gender": None,
            "email_verified": True, "phone_verified": False, "auth_provider": "google",
            "created_at": iso(now_utc()), "updated_at": iso(now_utc()),
        }
        await db.users.insert_one(dict(user))
    session_token = data["session_token"]
    await db.sessions.insert_one({
        "session_token": session_token, "user_id": user["user_id"],
        "expires_at": now_utc() + timedelta(days=7), "created_at": iso(now_utc()),
    })
    response.set_cookie("session_token", session_token, httponly=True, secure=True,
                        samesite="none", max_age=604800, path="/")
    return {"user": public_user(user), "token": session_token}
