from datetime import date, timedelta, datetime
from math import radians, sin, cos, asin, sqrt
from typing import Optional, List
import asyncio
import csv
import io
import os

from fastapi import APIRouter, Depends, HTTPException, Request, Response, UploadFile, File
from pydantic import BaseModel, Field

from core import (db, now_utc, iso, new_id, get_current_user, require_admin, owned_gym, notify,
                  notify_many, enrich_membership, add_months, parse_date, put_object, get_object, APP_NAME,
                  MIME_TYPES, send_email, email_template)

router = APIRouter(prefix="/api", tags=["app"])


# ---------------- schemas ----------------
class PlanIn(BaseModel):
    plan_id: Optional[str] = None
    name: str
    duration_months: int
    price: float
    description: Optional[str] = ""


class GymIn(BaseModel):
    name: str
    description: str = ""
    address: str = ""
    city: str = ""
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    phone: str = ""
    email: str = ""
    opening_hours: str = "6:00 AM - 10:00 PM"
    logo: Optional[str] = None
    cover_image: Optional[str] = None
    facilities: List[str] = []
    equipment: List[str] = []
    rules: List[str] = []
    photos: List[str] = []
    weekly_schedule: List[str] = []
    plans: List[PlanIn] = []
    reminder_days: int = 7
    is_hidden: bool = False


class JoinIn(BaseModel):
    name: str
    phone: str
    email: str
    gender: Optional[str] = None
    dob: Optional[str] = None
    address: Optional[str] = None
    emergency_contact: Optional[str] = None
    plan_id: str
    start_date: str
    message: Optional[str] = None


class PaymentIn(BaseModel):
    gym_id: str
    membership_id: str
    amount: float
    payment_method: str = "Cash"
    payment_date: Optional[str] = None
    period_start: Optional[str] = None
    period_end: Optional[str] = None
    notes: Optional[str] = None


class PostIn(BaseModel):
    gym_id: str
    title: str
    description: str
    category: str = "Other"
    image: Optional[str] = None
    video: Optional[str] = None
    post_type: str = "issue"


class CommentIn(BaseModel):
    comment: str = Field(min_length=1)


class StatusIn(BaseModel):
    status: str
    response: Optional[str] = None


class ExtendIn(BaseModel):
    months: int = 1


# ---------------- uploads ----------------
@router.post("/upload")
async def upload(file: UploadFile = File(...), user: dict = Depends(get_current_user)):
    ext = (file.filename or "img.png").split(".")[-1].lower()
    if ext not in MIME_TYPES:
        raise HTTPException(status_code=400, detail="Only image files are allowed (jpg, png, webp, gif)")
    data = await file.read()
    if len(data) > 6 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="Image must be under 6MB")
    path = f"{APP_NAME}/uploads/{user['user_id']}/{new_id('img')}.{ext}"
    result = put_object(path, data, MIME_TYPES[ext])
    await db.files.insert_one({
        "id": new_id("file"), "storage_path": result["path"], "original_filename": file.filename,
        "content_type": MIME_TYPES[ext], "size": result.get("size", len(data)),
        "owner_id": user["user_id"], "is_deleted": False, "created_at": iso(now_utc()),
    })
    return {"url": f"/api/files/{result['path']}", "path": result["path"]}


@router.get("/files/{path:path}")
async def serve_file(path: str):
    record = await db.files.find_one({"storage_path": path, "is_deleted": False}, {"_id": 0})
    if not record:
        raise HTTPException(status_code=404, detail="File not found")
    data, content_type = get_object(path)
    return Response(content=data, media_type=record.get("content_type", content_type),
                    headers={"Cache-Control": "public, max-age=86400"})


# ---------------- gyms (discovery) ----------------
def haversine_km(lat1, lng1, lat2, lng2):
    if None in (lat1, lng1, lat2, lng2):
        return None
    r = 6371.0
    p1, p2 = radians(float(lat1)), radians(float(lat2))
    dp = p2 - p1
    dl = radians(float(lng2) - float(lng1))
    a = sin(dp / 2) ** 2 + cos(p1) * cos(p2) * sin(dl / 2) ** 2
    return round(2 * r * asin(sqrt(a)), 1)


async def gym_summary(gym: dict) -> dict:
    gym = dict(gym)
    gym["member_count"] = await db.memberships.count_documents({"gym_id": gym["gym_id"], "status": "active"})
    prices = [p["price"] for p in gym.get("plans", [])]
    gym["starting_price"] = min(prices) if prices else None
    return gym


@router.get("/gyms")
async def list_gyms(search: str = "", city: str = "", sort: str = "",
                    lat: float | None = None, lng: float | None = None, radius: float = 25,
                    include_hidden: bool = False):
    clauses = []
    if not include_hidden:
        clauses.append({"is_hidden": {"$ne": True}})
    if search:
        clauses.append({"$or": [{"name": {"$regex": search, "$options": "i"}},
                                {"description": {"$regex": search, "$options": "i"}},
                                {"address": {"$regex": search, "$options": "i"}},
                                {"city": {"$regex": search, "$options": "i"}}]})
    if city:
        clauses.append({"$or": [{"city": {"$regex": city, "$options": "i"}},
                                {"address": {"$regex": city, "$options": "i"}}]})
    query = {"$and": clauses} if clauses else {}
    gyms = await db.gyms.find(query, {"_id": 0}).to_list(200)
    result = [await gym_summary(g) for g in gyms]
    if lat is not None and lng is not None:
        for g in result:
            g["distance_km"] = haversine_km(lat, lng, g.get("latitude"), g.get("longitude"))
        within = [g for g in result if g["distance_km"] is not None and g["distance_km"] <= radius]
        if within:
            result = within
        result.sort(key=lambda g: (g["distance_km"] is None, g["distance_km"] or 0))
    elif sort == "popular":
        result.sort(key=lambda g: (-(g.get("rating") or 0), -g["member_count"]))
    return result


@router.get("/integrations/status")
async def integrations_status():
    from whatsapp import whatsapp_enabled
    from sms import sms_enabled

    return {"whatsapp": whatsapp_enabled(), "sms": sms_enabled()}


class WhatsAppTestIn(BaseModel):
    phone: str


@router.post("/admin/whatsapp/test")
async def whatsapp_test(payload: WhatsAppTestIn, admin: dict = Depends(require_admin)):
    from whatsapp import send_whatsapp, whatsapp_enabled

    if not whatsapp_enabled():
        raise HTTPException(status_code=400, detail="WhatsApp is not configured on the server")
    result = await asyncio.to_thread(
        send_whatsapp, payload.phone,
        "*GYM MONITOR*\nTest message\n\nWhatsApp notifications are working for your gym.")
    await db.whatsapp_log.insert_one({
        "user_id": admin["user_id"], "name": f"{admin['name']} (manual test)", "phone": payload.phone,
        "title": "Test message", "ok": bool(result.get("ok")), "status": result.get("status"),
        "error": result.get("error"), "created_at": iso(now_utc()),
    })
    if not result.get("ok"):
        raise HTTPException(status_code=400, detail=result.get("error", "WhatsApp send failed"))
    return result


@router.post("/admin/sms/test")
async def sms_test(payload: WhatsAppTestIn, admin: dict = Depends(require_admin)):
    from sms import send_sms, sms_enabled

    if not sms_enabled():
        raise HTTPException(status_code=400, detail=(
            "SMS is not configured. Add an SMS-capable Twilio number as TWILIO_SMS_FROM to switch it on."))
    result = await asyncio.to_thread(
        send_sms, payload.phone, "GYM MONITOR: Test message. SMS notifications are working for your gym.")
    await db.whatsapp_log.insert_one({
        "channel": "sms", "user_id": admin["user_id"], "name": f"{admin['name']} (manual test)",
        "phone": payload.phone, "title": "Test message", "ok": bool(result.get("ok")),
        "status": result.get("status"), "error": result.get("error"), "created_at": iso(now_utc()),
    })
    if not result.get("ok"):
        raise HTTPException(status_code=400, detail=result.get("error", "SMS send failed"))
    return result


@router.get("/admin/whatsapp/diagnostics")
async def whatsapp_diagnostics(admin: dict = Depends(require_admin)):
    from whatsapp import whatsapp_enabled
    from sms import sms_enabled

    rows = await db.whatsapp_log.find({}, {"_id": 0}).sort("created_at", -1).to_list(10)
    for r in rows:
        phone = str(r.get("phone") or "")
        r["phone"] = f"{phone[:3]}****{phone[-3:]}" if len(phone) > 6 else phone
        r["channel"] = r.get("channel") or "whatsapp"
    return {
        "enabled": whatsapp_enabled(),
        "sms_enabled": sms_enabled(),
        "sender": os.environ.get("TWILIO_WHATSAPP_FROM", ""),
        "sms_sender": os.environ.get("TWILIO_SMS_FROM", ""),
        "sandbox": "14155238886" in os.environ.get("TWILIO_WHATSAPP_FROM", ""),
        "attempts": rows,
    }


@router.get("/gyms/{gym_id}")
async def get_gym(gym_id: str, request: Request):
    gym = await db.gyms.find_one({"gym_id": gym_id}, {"_id": 0})
    if not gym:
        raise HTTPException(status_code=404, detail="Gym not found")
    try:
        user = await get_current_user(request)
        await db.recently_viewed.update_one(
            {"user_id": user["user_id"], "gym_id": gym_id},
            {"$set": {"viewed_at": iso(now_utc())}}, upsert=True)
    except HTTPException:
        pass
    return await gym_summary(gym)


@router.get("/me/recently-viewed")
async def recently_viewed(user: dict = Depends(get_current_user)):
    rows = await db.recently_viewed.find({"user_id": user["user_id"]}, {"_id": 0}) \
        .sort("viewed_at", -1).to_list(6)
    gyms = []
    for r in rows:
        g = await db.gyms.find_one({"gym_id": r["gym_id"]}, {"_id": 0})
        if g:
            gyms.append(await gym_summary(g))
    return gyms


# ---------------- join / memberships (user) ----------------
@router.post("/gyms/{gym_id}/join")
async def join_gym(gym_id: str, payload: JoinIn, user: dict = Depends(get_current_user)):
    gym = await db.gyms.find_one({"gym_id": gym_id}, {"_id": 0})
    if not gym:
        raise HTTPException(status_code=404, detail="Gym not found")
    if gym.get("is_hidden"):
        raise HTTPException(status_code=400, detail="This gym is not accepting new members right now")
    plan = next((p for p in gym.get("plans", []) if p["plan_id"] == payload.plan_id), None)
    if not plan:
        raise HTTPException(status_code=400, detail="Invalid membership plan")
    existing = await db.membership_requests.find_one({"user_id": user["user_id"], "gym_id": gym_id,
                                                     "status": "pending"})
    if existing:
        raise HTTPException(status_code=400, detail="You already have a pending request for this gym")
    active = await db.memberships.find_one({"user_id": user["user_id"], "gym_id": gym_id, "status": "active"})
    if active:
        raise HTTPException(status_code=400, detail="You are already a member of this gym")
    req = {
        "request_id": new_id("req"), "user_id": user["user_id"], "gym_id": gym_id,
        "gym_name": gym["name"], "name": payload.name, "phone": payload.phone,
        "email": payload.email, "gender": payload.gender, "dob": payload.dob,
        "address": payload.address, "emergency_contact": payload.emergency_contact,
        "plan_id": plan["plan_id"], "plan_name": plan["name"], "plan_price": plan["price"],
        "plan_duration": plan["duration_months"], "start_date": payload.start_date,
        "message": payload.message, "status": "pending",
        "profile_photo": user.get("profile_photo"), "created_at": iso(now_utc()),
    }
    await db.membership_requests.insert_one(dict(req))
    await notify(gym["owner_id"], "membership_request", "New Membership Request",
                 f"{payload.name} wants to join {gym['name']} ({plan['name']} plan).", gym_id)
    owner = await db.users.find_one({"user_id": gym["owner_id"]}, {"_id": 0})
    if owner:
        await send_email(to=owner["email"], subject="New membership request on GYM MONITOR",
                         html=email_template("New membership request", [
                             f"{payload.name} has requested to join {gym['name']}.",
                             f"Plan: {plan['name']} - Rs {plan['price']:.0f}. Phone: {payload.phone}.",
                             "Sign in to your gym owner dashboard to accept or reject the request.",
                         ]))
    return req


@router.get("/me/requests")
async def my_requests(user: dict = Depends(get_current_user)):
    return await db.membership_requests.find({"user_id": user["user_id"]}, {"_id": 0}) \
        .sort("created_at", -1).to_list(100)


@router.get("/me/memberships")
async def my_memberships(user: dict = Depends(get_current_user)):
    rows = await db.memberships.find({"user_id": user["user_id"]}, {"_id": 0}).to_list(100)
    out = []
    for m in rows:
        m = enrich_membership(m)
        gym = await db.gyms.find_one({"gym_id": m["gym_id"]}, {"_id": 0})
        m["gym"] = {"gym_id": gym["gym_id"], "name": gym["name"], "logo": gym.get("logo"),
                    "address": gym.get("address"), "phone": gym.get("phone")} if gym else None
        out.append(m)
    return out


@router.get("/me/payments")
async def my_payments(user: dict = Depends(get_current_user)):
    return await db.payments.find({"user_id": user["user_id"]}, {"_id": 0}) \
        .sort("payment_date", -1).to_list(200)


# ---------------- notifications ----------------
@router.get("/notifications")
async def notifications(user: dict = Depends(get_current_user)):
    rows = await db.notifications.find({"user_id": user["user_id"]}, {"_id": 0}) \
        .sort("created_at", -1).to_list(100)
    unread = await db.notifications.count_documents({"user_id": user["user_id"], "is_read": False})
    return {"items": rows, "unread": unread}


@router.post("/notifications/read-all")
async def read_all(user: dict = Depends(get_current_user)):
    await db.notifications.update_many({"user_id": user["user_id"]}, {"$set": {"is_read": True}})
    return {"status": "ok"}


@router.post("/notifications/{notification_id}/read")
async def read_one(notification_id: str, user: dict = Depends(get_current_user)):
    await db.notifications.update_one({"notification_id": notification_id, "user_id": user["user_id"]},
                                     {"$set": {"is_read": True}})
    return {"status": "ok"}


# ---------------- community ----------------
async def _gym_access(gym_id: str, user: dict):
    gym = await db.gyms.find_one({"gym_id": gym_id}, {"_id": 0})
    if not gym:
        raise HTTPException(status_code=404, detail="Gym not found")
    if user["role"] == "admin" and gym["owner_id"] == user["user_id"]:
        return gym
    member = await db.memberships.find_one({"gym_id": gym_id, "user_id": user["user_id"]})
    if not member:
        raise HTTPException(status_code=403, detail="Only members of this gym can access its community")
    return gym


async def hydrate_post(post: dict, user: dict) -> dict:
    p = dict(post)
    author = await db.users.find_one({"user_id": p["user_id"]}, {"_id": 0, "password_hash": 0})
    p["author"] = {"name": author["name"], "profile_photo": author.get("profile_photo")} if author else None
    p["author_role"] = p.get("author_role") or (author.get("role") if author else "user")
    p["post_type"] = p.get("post_type") or "issue"
    if not p.get("gym_name"):
        gym = await db.gyms.find_one({"gym_id": p["gym_id"]}, {"_id": 0, "name": 1})
        p["gym_name"] = gym["name"] if gym else None
    p["like_count"] = len(p.get("likes", []))
    p["confirm_count"] = len(p.get("confirmations", []))
    p["liked_by_me"] = user["user_id"] in p.get("likes", [])
    p["confirmed_by_me"] = user["user_id"] in p.get("confirmations", [])
    p["comment_count"] = await db.comments.count_documents({"post_id": p["post_id"]})
    return p


def order_feed(posts: list) -> list:
    """Pin each gym's newest owner notice to the top of the feed."""
    pinned_ids = set()
    seen_gyms = set()
    for p in sorted(posts, key=lambda x: x["created_at"], reverse=True):
        if p.get("post_type") == "announcement" and p["gym_id"] not in seen_gyms:
            seen_gyms.add(p["gym_id"])
            pinned_ids.add(p["post_id"])
    for p in posts:
        p["pinned"] = p["post_id"] in pinned_ids
    return sorted(posts, key=lambda p: (0 if p["pinned"] else 1, ))


@router.get("/me/feed")
async def my_feed(user: dict = Depends(get_current_user)):
    if user["role"] == "admin":
        gym_ids = [g["gym_id"] for g in
                   await db.gyms.find({"owner_id": user["user_id"]}, {"_id": 0, "gym_id": 1}).to_list(50)]
    else:
        gym_ids = [m["gym_id"] for m in
                   await db.memberships.find({"user_id": user["user_id"]}, {"_id": 0, "gym_id": 1}).to_list(50)]
    if not gym_ids:
        return []
    rows = await db.posts.find({"gym_id": {"$in": gym_ids}}, {"_id": 0}) \
        .sort("created_at", -1).to_list(100)
    return order_feed([await hydrate_post(p, user) for p in rows])


@router.get("/gyms/{gym_id}/posts")
async def gym_posts(gym_id: str, user: dict = Depends(get_current_user)):
    await _gym_access(gym_id, user)
    rows = await db.posts.find({"gym_id": gym_id}, {"_id": 0}).sort("created_at", -1).to_list(200)
    return order_feed([await hydrate_post(p, user) for p in rows])


@router.post("/posts")
async def create_post(payload: PostIn, user: dict = Depends(get_current_user)):
    gym = await _gym_access(payload.gym_id, user)
    is_owner = gym["owner_id"] == user["user_id"]
    post_type = "announcement" if (is_owner and payload.post_type != "issue") else "issue"
    post = {
        "post_id": new_id("post"), "user_id": user["user_id"], "gym_id": payload.gym_id,
        "gym_name": gym["name"], "title": payload.title, "description": payload.description,
        "category": payload.category, "image": payload.image, "video": payload.video,
        "post_type": post_type, "author_role": "admin" if is_owner else "user",
        "status": "resolved" if post_type == "announcement" else "open",
        "likes": [], "confirmations": [], "admin_response": None,
        "created_at": iso(now_utc()),
    }
    await db.posts.insert_one(dict(post))
    if post_type == "announcement":
        members = await db.memberships.find({"gym_id": payload.gym_id}, {"_id": 0, "user_id": 1}).to_list(1000)
        await notify_many([m["user_id"] for m in members], "announcement", f"Notice from {gym['name']}",
                          f"{payload.title} - {payload.description[:120]}", payload.gym_id)
    else:
        await notify(gym["owner_id"], "community_issue", "New Community Issue",
                     f"{user['name']} reported: {payload.title}", payload.gym_id)
    return await hydrate_post(post, user)


@router.post("/posts/{post_id}/like")
async def like_post(post_id: str, user: dict = Depends(get_current_user)):
    post = await db.posts.find_one({"post_id": post_id}, {"_id": 0})
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")
    await _gym_access(post["gym_id"], user)
    op = "$pull" if user["user_id"] in post.get("likes", []) else "$addToSet"
    await db.posts.update_one({"post_id": post_id}, {op: {"likes": user["user_id"]}})
    return await hydrate_post(await db.posts.find_one({"post_id": post_id}, {"_id": 0}), user)


@router.post("/posts/{post_id}/confirm")
async def confirm_post(post_id: str, user: dict = Depends(get_current_user)):
    post = await db.posts.find_one({"post_id": post_id}, {"_id": 0})
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")
    await _gym_access(post["gym_id"], user)
    op = "$pull" if user["user_id"] in post.get("confirmations", []) else "$addToSet"
    await db.posts.update_one({"post_id": post_id}, {op: {"confirmations": user["user_id"]}})
    return await hydrate_post(await db.posts.find_one({"post_id": post_id}, {"_id": 0}), user)


@router.get("/posts/{post_id}/comments")
async def list_comments(post_id: str, user: dict = Depends(get_current_user)):
    post = await db.posts.find_one({"post_id": post_id}, {"_id": 0})
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")
    await _gym_access(post["gym_id"], user)
    rows = await db.comments.find({"post_id": post_id}, {"_id": 0}).sort("created_at", 1).to_list(200)
    for c in rows:
        author = await db.users.find_one({"user_id": c["user_id"]}, {"_id": 0})
        c["author"] = {"name": author["name"], "profile_photo": author.get("profile_photo")} if author else None
    return rows


@router.post("/posts/{post_id}/comments")
async def add_comment(post_id: str, payload: CommentIn, user: dict = Depends(get_current_user)):
    post = await db.posts.find_one({"post_id": post_id}, {"_id": 0})
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")
    await _gym_access(post["gym_id"], user)
    comment = {"comment_id": new_id("cmt"), "post_id": post_id, "user_id": user["user_id"],
               "comment": payload.comment, "created_at": iso(now_utc()),
               "author": {"name": user["name"], "profile_photo": user.get("profile_photo")}}
    await db.comments.insert_one({k: v for k, v in comment.items() if k != "author"})
    if post["user_id"] != user["user_id"]:
        await notify(post["user_id"], "comment", "New comment on your issue",
                     f"{user['name']} commented on '{post['title']}'.", post["gym_id"])
    return comment


@router.post("/posts/{post_id}/report")
async def report_post(post_id: str, user: dict = Depends(get_current_user)):
    post = await db.posts.find_one({"post_id": post_id}, {"_id": 0})
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")
    await db.posts.update_one({"post_id": post_id}, {"$addToSet": {"reports": user["user_id"]}})
    return {"status": "reported"}


# ---------------- admin: gyms ----------------
@router.post("/admin/gyms")
async def create_gym(payload: GymIn, admin: dict = Depends(require_admin)):
    plans = []
    for p in payload.plans:
        d = p.model_dump()
        d["plan_id"] = d.get("plan_id") or new_id("plan")
        d["price"] = round(float(d["price"]), 2)
        plans.append(d)
    gym = {**payload.model_dump(), "plans": plans, "gym_id": new_id("gym"),
           "owner_id": admin["user_id"], "rating": 0, "review_count": 0,
           "created_at": iso(now_utc())}
    await db.gyms.insert_one(dict(gym))
    return gym


@router.get("/admin/gyms")
async def my_gyms(admin: dict = Depends(require_admin)):
    gyms = await db.gyms.find({"owner_id": admin["user_id"]}, {"_id": 0}).to_list(50)
    return [await gym_summary(g) for g in gyms]


@router.put("/admin/gyms/{gym_id}")
async def update_gym(gym_id: str, payload: GymIn, admin: dict = Depends(require_admin)):
    await owned_gym(gym_id, admin)
    data = payload.model_dump()
    plans = []
    for p in data.get("plans", []):
        p["plan_id"] = p.get("plan_id") or new_id("plan")
        p["price"] = round(float(p["price"]), 2)
        plans.append(p)
    data["plans"] = plans
    data.pop("is_hidden", None)  # visibility is managed only via the visibility endpoint
    await db.gyms.update_one({"gym_id": gym_id}, {"$set": data})
    return await gym_summary(await db.gyms.find_one({"gym_id": gym_id}, {"_id": 0}))


# ---------------- admin: requests ----------------
@router.delete("/admin/gyms/{gym_id}")
async def delete_gym(gym_id: str, confirm_name: str = "", admin: dict = Depends(require_admin)):
    gym = await owned_gym(gym_id, admin)
    if confirm_name.strip().lower() != gym["name"].strip().lower():
        raise HTTPException(status_code=400, detail="Type the exact gym name to confirm deletion")

    members = await db.memberships.find({"gym_id": gym_id}, {"_id": 0, "user_id": 1}).to_list(1000)
    await notify_many([m["user_id"] for m in members], "gym_closed", f"{gym['name']} has closed",
                      f"{gym['name']} has been removed from GYM MONITOR by its owner. "
                      "Your membership record there is no longer active.", gym_id)

    post_ids = [p["post_id"] for p in
                await db.posts.find({"gym_id": gym_id}, {"_id": 0, "post_id": 1}).to_list(1000)]
    if post_ids:
        await db.comments.delete_many({"post_id": {"$in": post_ids}})
    removed = {
        "memberships": (await db.memberships.delete_many({"gym_id": gym_id})).deleted_count,
        "requests": (await db.membership_requests.delete_many({"gym_id": gym_id})).deleted_count,
        "payments": (await db.payments.delete_many({"gym_id": gym_id})).deleted_count,
        "posts": (await db.posts.delete_many({"gym_id": gym_id})).deleted_count,
        "comments": len(post_ids) and (await db.comments.count_documents({"post_id": {"$in": post_ids}})) or 0,
    }
    await db.recently_viewed.delete_many({"gym_id": gym_id})
    await db.gyms.delete_one({"gym_id": gym_id})
    return {"status": "deleted", "gym_id": gym_id, "gym_name": gym["name"], "removed": removed}


class VisibilityIn(BaseModel):
    hidden: bool


@router.put("/admin/gyms/{gym_id}/visibility")
async def set_gym_visibility(gym_id: str, payload: VisibilityIn, admin: dict = Depends(require_admin)):
    gym = await owned_gym(gym_id, admin)
    await db.gyms.update_one({"gym_id": gym_id}, {"$set": {"is_hidden": payload.hidden}})
    if payload.hidden:
        members = await db.memberships.find({"gym_id": gym_id}, {"_id": 0, "user_id": 1}).to_list(1000)
        await notify_many([m["user_id"] for m in members], "gym_paused",
                          f"{gym['name']} is temporarily paused",
                          f"{gym['name']} is not accepting new members right now. "
                          "Your membership and history stay intact.", gym_id)
    return {"gym_id": gym_id, "is_hidden": payload.hidden}


@router.get("/admin/gyms/{gym_id}/export")
async def export_gym_data(gym_id: str, kind: str = "members", admin: dict = Depends(require_admin)):
    gym = await owned_gym(gym_id, admin)
    buf = io.StringIO()
    writer = csv.writer(buf)
    if kind == "payments":
        rows = await db.payments.find({"gym_id": gym_id}, {"_id": 0}).sort("payment_date", -1).to_list(5000)
        writer.writerow(["Receipt", "Member", "Plan", "Amount (INR)", "Method", "Payment Date",
                         "Period Start", "Period End", "Status", "Notes"])
        for p in rows:
            writer.writerow([p.get("receipt_number"), p.get("member_name"), p.get("plan_name"),
                             p.get("amount"), p.get("payment_method"), p.get("payment_date"),
                             p.get("period_start"), p.get("period_end"), p.get("status"), p.get("notes") or ""])
    else:
        kind = "members"
        rows = [enrich_membership(m) for m in
                await db.memberships.find({"gym_id": gym_id}, {"_id": 0}).to_list(5000)]
        writer.writerow(["Membership ID", "Name", "Phone", "Email", "Plan", "Fee (INR)", "Start Date",
                         "Expiry Date", "Days Remaining", "Payment Status", "Membership Status",
                         "Address", "Emergency Contact"])
        for m in rows:
            writer.writerow([m.get("member_code"), m.get("member_name"), m.get("phone"), m.get("email"),
                             m.get("plan_name"), m.get("fee"), m.get("start_date"), m.get("expiry_date"),
                             m.get("days_remaining"), m.get("payment_status"), m.get("display_status"),
                             m.get("address") or "", m.get("emergency_contact") or ""])
    filename = f"{gym['name'].replace(' ', '_').lower()}_{kind}_{now_utc().date().isoformat()}.csv"
    return Response(content=buf.getvalue(), media_type="text/csv",
                    headers={"Content-Disposition": f'attachment; filename="{filename}"'})


@router.get("/admin/gyms/{gym_id}/requests")
async def gym_requests(gym_id: str, status: str = "", admin: dict = Depends(require_admin)):
    await owned_gym(gym_id, admin)
    query = {"gym_id": gym_id}
    if status:
        query["status"] = status
    return await db.membership_requests.find(query, {"_id": 0}).sort("created_at", -1).to_list(200)


@router.post("/admin/requests/{request_id}/accept")
async def accept_request(request_id: str, admin: dict = Depends(require_admin)):
    req = await db.membership_requests.find_one({"request_id": request_id}, {"_id": 0})
    if not req:
        raise HTTPException(status_code=404, detail="Request not found")
    gym = await owned_gym(req["gym_id"], admin)
    if req["status"] != "pending":
        raise HTTPException(status_code=400, detail="Request already processed")
    start = parse_date(req["start_date"])
    expiry = add_months(start, int(req["plan_duration"]))
    count = await db.memberships.count_documents({"gym_id": gym["gym_id"]})
    membership = {
        "membership_id": new_id("mem"),
        "member_code": f"GM-{gym['name'][:3].upper()}-{1001 + count}",
        "user_id": req["user_id"], "gym_id": gym["gym_id"], "gym_name": gym["name"],
        "member_name": req["name"], "phone": req["phone"], "email": req["email"],
        "plan_id": req["plan_id"], "plan_name": req["plan_name"],
        "plan_duration": req["plan_duration"], "fee": req["plan_price"],
        "start_date": start.isoformat(), "expiry_date": expiry.isoformat(),
        "next_due_date": expiry.isoformat(), "status": "active", "payment_status": "due",
        "address": req.get("address"), "emergency_contact": req.get("emergency_contact"),
        "created_at": iso(now_utc()),
    }
    await db.memberships.insert_one(dict(membership))
    await db.membership_requests.update_one({"request_id": request_id},
                                           {"$set": {"status": "accepted", "membership_id": membership["membership_id"]}})
    await notify(req["user_id"], "request_accepted", "Membership Approved",
                 f"Your membership at {gym['name']} is now ACTIVE ({req['plan_name']}). "
                 f"Valid till {expiry.isoformat()}.", gym["gym_id"])
    await send_email(to=req["email"], subject=f"Your membership at {gym['name']} is active",
                     html=email_template("Membership approved", [
                         f"Hi {req['name']}, your membership request at {gym['name']} was approved.",
                         f"Plan: {req['plan_name']} | Member ID: {membership['member_code']}",
                         f"Valid from {start.isoformat()} to {expiry.isoformat()}.",
                         "Sign in to GYM MONITOR to see your membership card and fee status.",
                     ]))
    return enrich_membership(membership)


@router.post("/admin/requests/{request_id}/reject")
async def reject_request(request_id: str, admin: dict = Depends(require_admin)):
    req = await db.membership_requests.find_one({"request_id": request_id}, {"_id": 0})
    if not req:
        raise HTTPException(status_code=404, detail="Request not found")
    gym = await owned_gym(req["gym_id"], admin)
    await db.membership_requests.update_one({"request_id": request_id}, {"$set": {"status": "rejected"}})
    await notify(req["user_id"], "request_rejected", "Membership Request Rejected",
                 f"Your request to join {gym['name']} was rejected.", gym["gym_id"])
    return {"status": "rejected"}


# ---------------- admin: members ----------------
@router.get("/admin/gyms/{gym_id}/members")
async def gym_members(gym_id: str, search: str = "", filter: str = "",
                      admin: dict = Depends(require_admin)):
    await owned_gym(gym_id, admin)
    query = {"gym_id": gym_id}
    if search:
        query["$or"] = [{"member_name": {"$regex": search, "$options": "i"}},
                        {"phone": {"$regex": search, "$options": "i"}},
                        {"email": {"$regex": search, "$options": "i"}},
                        {"member_code": {"$regex": search, "$options": "i"}}]
    rows = [enrich_membership(m) for m in
            await db.memberships.find(query, {"_id": 0}).sort("created_at", -1).to_list(500)]
    if filter == "active":
        rows = [m for m in rows if m["status"] == "active"]
    elif filter == "expired":
        rows = [m for m in rows if m["status"] == "expired"]
    elif filter == "due":
        rows = [m for m in rows if m["payment_status"] in ("due", "overdue")]
    elif filter == "expiring":
        rows = [m for m in rows if m["status"] == "active" and 0 <= m["days_remaining"] <= 7]
    elif filter == "new":
        cutoff = iso(now_utc() - timedelta(days=30))
        rows = [m for m in rows if m["created_at"] >= cutoff]
    return rows


@router.post("/admin/members/{membership_id}/extend")
async def extend_membership(membership_id: str, payload: ExtendIn, admin: dict = Depends(require_admin)):
    m = await db.memberships.find_one({"membership_id": membership_id}, {"_id": 0})
    if not m:
        raise HTTPException(status_code=404, detail="Membership not found")
    await owned_gym(m["gym_id"], admin)
    base = max(parse_date(m["expiry_date"]), now_utc().date())
    expiry = add_months(base, payload.months)
    await db.memberships.update_one({"membership_id": membership_id},
                                    {"$set": {"expiry_date": expiry.isoformat(),
                                              "next_due_date": expiry.isoformat(),
                                              "status": "active"}})
    await notify(m["user_id"], "membership_extended", "Membership Extended",
                 f"Your membership at {m['gym_name']} is extended to {expiry.isoformat()}.", m["gym_id"])
    return enrich_membership(await db.memberships.find_one({"membership_id": membership_id}, {"_id": 0}))


@router.post("/admin/members/{membership_id}/suspend")
async def suspend_membership(membership_id: str, admin: dict = Depends(require_admin)):
    m = await db.memberships.find_one({"membership_id": membership_id}, {"_id": 0})
    if not m:
        raise HTTPException(status_code=404, detail="Membership not found")
    await owned_gym(m["gym_id"], admin)
    new_status = "active" if m.get("status") == "suspended" else "suspended"
    await db.memberships.update_one({"membership_id": membership_id}, {"$set": {"status": new_status}})
    await notify(m["user_id"], "membership_status", "Membership Status Changed",
                 f"Your membership at {m['gym_name']} is now {new_status.upper()}.", m["gym_id"])
    return {"status": new_status}


@router.delete("/admin/members/{membership_id}")
async def delete_membership(membership_id: str, admin: dict = Depends(require_admin)):
    m = await db.memberships.find_one({"membership_id": membership_id}, {"_id": 0})
    if not m:
        raise HTTPException(status_code=404, detail="Membership not found")
    await owned_gym(m["gym_id"], admin)
    await db.memberships.delete_one({"membership_id": membership_id})
    return {"status": "deleted"}


# ---------------- admin: payments ----------------
@router.post("/admin/payments")
async def record_payment(payload: PaymentIn, admin: dict = Depends(require_admin)):
    gym = await owned_gym(payload.gym_id, admin)
    m = await db.memberships.find_one({"membership_id": payload.membership_id, "gym_id": gym["gym_id"]},
                                      {"_id": 0})
    if not m:
        raise HTTPException(status_code=404, detail="Membership not found for this gym")
    count = await db.payments.count_documents({"gym_id": gym["gym_id"]})
    payment = {
        "payment_id": new_id("pay"), "receipt_number": f"RCPT-{now_utc().year}-{1001 + count}",
        "user_id": m["user_id"], "gym_id": gym["gym_id"], "gym_name": gym["name"],
        "membership_id": m["membership_id"], "member_name": m["member_name"],
        "amount": payload.amount, "payment_method": payload.payment_method,
        "payment_date": payload.payment_date or now_utc().date().isoformat(),
        "period_start": payload.period_start or m["start_date"],
        "period_end": payload.period_end or m["expiry_date"],
        "plan_name": m["plan_name"], "status": "paid", "notes": payload.notes,
        "recorded_by": admin["user_id"], "created_at": iso(now_utc()),
    }
    await db.payments.insert_one(dict(payment))
    next_due = add_months(parse_date(m["expiry_date"]), 0).isoformat()
    await db.memberships.update_one({"membership_id": m["membership_id"]},
                                    {"$set": {"payment_status": "paid", "next_due_date": next_due,
                                              "last_payment_date": payment["payment_date"]}})
    await notify(m["user_id"], "payment_recorded", "Payment Recorded",
                 f"Rs {payload.amount:.0f} received at {gym['name']}. "
                 f"Receipt {payment['receipt_number']}.", gym["gym_id"])
    await send_email(to=m["email"], subject=f"Payment receipt {payment['receipt_number']}",
                     html=email_template("Payment received", [
                         f"Hi {m['member_name']}, we received Rs {payload.amount:.0f} "
                         f"for your {m['plan_name']} membership at {gym['name']}.",
                         f"Receipt number: {payment['receipt_number']} | Method: {payload.payment_method}",
                         f"Membership valid till {m['expiry_date']}.",
                     ]))
    return payment


@router.get("/admin/gyms/{gym_id}/payments")
async def gym_payments(gym_id: str, admin: dict = Depends(require_admin)):
    await owned_gym(gym_id, admin)
    return await db.payments.find({"gym_id": gym_id}, {"_id": 0}).sort("payment_date", -1).to_list(500)


# ---------------- admin: issues ----------------
@router.get("/admin/gyms/{gym_id}/issues")
async def gym_issues(gym_id: str, status: str = "", admin: dict = Depends(require_admin)):
    await owned_gym(gym_id, admin)
    query = {"gym_id": gym_id}
    if status:
        query["status"] = status
    rows = await db.posts.find(query, {"_id": 0}).sort("created_at", -1).to_list(300)
    return [await hydrate_post(p, admin) for p in rows]


@router.patch("/admin/posts/{post_id}/status")
async def set_issue_status(post_id: str, payload: StatusIn, admin: dict = Depends(require_admin)):
    post = await db.posts.find_one({"post_id": post_id}, {"_id": 0})
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")
    gym = await owned_gym(post["gym_id"], admin)
    if payload.status not in ("open", "in_progress", "resolved"):
        raise HTTPException(status_code=400, detail="Invalid status")
    updates = {"status": payload.status}
    if payload.response:
        updates["admin_response"] = payload.response
    await db.posts.update_one({"post_id": post_id}, {"$set": updates})
    label = payload.status.replace("_", " ").upper()
    await notify(post["user_id"], "issue_status", f"Issue {label}",
                 f"'{post['title']}' at {gym['name']} is now {label}."
                 + (f" Response: {payload.response}" if payload.response else ""), gym["gym_id"])
    return await hydrate_post(await db.posts.find_one({"post_id": post_id}, {"_id": 0}), admin)


@router.delete("/admin/posts/{post_id}")
async def delete_post(post_id: str, admin: dict = Depends(require_admin)):
    post = await db.posts.find_one({"post_id": post_id}, {"_id": 0})
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")
    await owned_gym(post["gym_id"], admin)
    await db.posts.delete_one({"post_id": post_id})
    await db.comments.delete_many({"post_id": post_id})
    return {"status": "deleted"}


# ---------------- admin: stats + reports ----------------
@router.get("/admin/gyms/{gym_id}/stats")
async def gym_stats(gym_id: str, admin: dict = Depends(require_admin)):
    gym = await owned_gym(gym_id, admin)
    members = [enrich_membership(m) for m in
               await db.memberships.find({"gym_id": gym_id}, {"_id": 0}).to_list(1000)]
    payments = await db.payments.find({"gym_id": gym_id}, {"_id": 0}).to_list(1000)
    month_prefix = now_utc().strftime("%Y-%m")
    active = [m for m in members if m["status"] == "active"]
    expired = [m for m in members if m["status"] == "expired"]
    due = [m for m in members if m["payment_status"] in ("due", "overdue")]
    expiring = [m for m in active if 0 <= m["days_remaining"] <= gym.get("reminder_days", 7)]
    collected = sum(p["amount"] for p in payments)
    this_month = sum(p["amount"] for p in payments if str(p["payment_date"]).startswith(month_prefix))
    pending_requests = await db.membership_requests.count_documents({"gym_id": gym_id, "status": "pending"})
    open_issues = await db.posts.count_documents({"gym_id": gym_id, "status": {"$ne": "resolved"}})
    monthly = {}
    for p in payments:
        key = str(p["payment_date"])[:7]
        monthly[key] = monthly.get(key, 0) + p["amount"]
    plan_perf = {}
    for m in members:
        plan_perf[m["plan_name"]] = plan_perf.get(m["plan_name"], 0) + 1
    return {
        "gym": {"gym_id": gym["gym_id"], "name": gym["name"], "reminder_days": gym.get("reminder_days", 7)},
        "total_members": len(members), "active_members": len(active), "expired_members": len(expired),
        "fees_due_count": len(due), "fees_due_amount": sum(m["fee"] for m in due),
        "fees_collected": collected, "fees_this_month": this_month,
        "pending_requests": pending_requests, "expiring_count": len(expiring),
        "open_issues": open_issues,
        "expiring_members": sorted(expiring, key=lambda m: m["days_remaining"])[:10],
        "due_members": due[:10],
        "monthly_revenue": [{"month": k, "amount": v} for k, v in sorted(monthly.items())][-6:],
        "plan_performance": [{"plan": k, "members": v} for k, v in plan_perf.items()],
    }


@router.get("/admin/gyms/{gym_id}/reports")
async def gym_reports(gym_id: str, range: str = "month", start: str = "", end: str = "",
                      admin: dict = Depends(require_admin)):
    await owned_gym(gym_id, admin)
    today = now_utc().date()
    if range == "today":
        s, e = today, today
    elif range == "week":
        s, e = today - timedelta(days=today.weekday()), today
    elif range == "last_month":
        first = today.replace(day=1)
        last_end = first - timedelta(days=1)
        s, e = last_end.replace(day=1), last_end
    elif range == "custom" and start and end:
        s, e = parse_date(start), parse_date(end)
    else:
        s, e = today.replace(day=1), today
    payments = await db.payments.find({"gym_id": gym_id}, {"_id": 0}).to_list(1000)
    in_range = [p for p in payments if s.isoformat() <= str(p["payment_date"])[:10] <= e.isoformat()]
    members = [enrich_membership(m) for m in
               await db.memberships.find({"gym_id": gym_id}, {"_id": 0}).to_list(1000)]
    new_members = [m for m in members if s.isoformat() <= str(m["created_at"])[:10] <= e.isoformat()]
    by_method = {}
    for p in in_range:
        by_method[p["payment_method"]] = by_method.get(p["payment_method"], 0) + p["amount"]
    by_day = {}
    for p in in_range:
        key = str(p["payment_date"])[:10]
        by_day[key] = by_day.get(key, 0) + p["amount"]
    plan_rev = {}
    for p in in_range:
        plan_rev[p.get("plan_name", "Other")] = plan_rev.get(p.get("plan_name", "Other"), 0) + p["amount"]
    return {
        "range": {"start": s.isoformat(), "end": e.isoformat(), "preset": range},
        "collection": sum(p["amount"] for p in in_range), "payment_count": len(in_range),
        "total_members": len(members),
        "active_members": len([m for m in members if m["status"] == "active"]),
        "expired_members": len([m for m in members if m["status"] == "expired"]),
        "new_members": len(new_members),
        "pending_fees": sum(m["fee"] for m in members if m["payment_status"] in ("due", "overdue")),
        "by_method": [{"method": k, "amount": v} for k, v in by_method.items()],
        "by_day": [{"date": k, "amount": v} for k, v in sorted(by_day.items())],
        "plan_revenue": [{"plan": k, "amount": v} for k, v in plan_rev.items()],
    }


@router.put("/admin/gyms/{gym_id}/reminder-days")
async def set_reminder_days(gym_id: str, days: int, admin: dict = Depends(require_admin)):
    await owned_gym(gym_id, admin)
    await db.gyms.update_one({"gym_id": gym_id}, {"$set": {"reminder_days": days}})
    return {"reminder_days": days}
