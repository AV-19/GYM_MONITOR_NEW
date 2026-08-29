import os
import secrets

from fastapi import APIRouter, BackgroundTasks, HTTPException, Request

from core import (db, now_utc, iso, enrich_membership, notify, send_email, email_template, logger)

router = APIRouter(prefix="/api/cron", tags=["cron"])


def _authorize(request: Request):
    secret = os.environ["WEBHOOK_CRON_SECRET"]
    header = request.headers.get("Authorization", "")
    if not header.startswith("Bearer ") or not secrets.compare_digest(header[7:], secret):
        raise HTTPException(status_code=401, detail="Unauthorized")


async def send_daily_reminders(run_id: str):
    today = now_utc().date().isoformat()
    admin_summary = {}
    sent = 0
    memberships = await db.memberships.find({}, {"_id": 0}).to_list(5000)
    for raw in memberships:
        m = enrich_membership(raw)
        if m["status"] == "suspended":
            continue
        gym = await db.gyms.find_one({"gym_id": m["gym_id"]}, {"_id": 0})
        if not gym:
            continue
        window = int(gym.get("reminder_days", 7))
        bucket = admin_summary.setdefault(gym["gym_id"], {"owner_id": gym["owner_id"], "name": gym["name"],
                                                          "expiring": 0, "due": 0, "window": window})
        reminders = []
        if m["status"] == "active" and 0 <= m["days_remaining"] <= window:
            bucket["expiring"] += 1
            reminders.append(("expiry", "Membership expiring soon",
                              f"Your gym membership at {gym['name']} expires in {m['days_remaining']} days."))
        if m["payment_status"] in ("due", "overdue"):
            bucket["due"] += 1
            extra = f" It is {m['overdue_days']} days overdue." if m["overdue_days"] > 0 else ""
            reminders.append(("fee", "Gym fee due",
                              f"Your monthly gym fee of Rs {m['fee']:.0f} at {gym['name']} is due.{extra}"))
        for kind, title, message in reminders:
            key = f"{m['membership_id']}:{kind}:{today}"
            existing = await db.reminder_log.find_one({"key": key})
            if existing:
                continue
            await db.reminder_log.insert_one({"key": key, "membership_id": m["membership_id"], "kind": kind,
                                             "run_id": run_id, "created_at": iso(now_utc())})
            await notify(m["user_id"], f"reminder_{kind}", title, message, m["gym_id"])
            await send_email(to=m["email"], subject=f"{title} - {gym['name']}",
                             html=email_template(title, [
                                 f"Hi {m['member_name']},", message,
                                 f"Plan: {m['plan_name']} | Valid till {m['expiry_date']}",
                                 "Sign in to GYM MONITOR to see your membership card and fee status.",
                             ]))
            sent += 1

    for gym_id, b in admin_summary.items():
        if not (b["expiring"] or b["due"]):
            continue
        key = f"admin:{gym_id}:{today}"
        if await db.reminder_log.find_one({"key": key}):
            continue
        await db.reminder_log.insert_one({"key": key, "kind": "admin_summary", "run_id": run_id,
                                        "created_at": iso(now_utc())})
        message = (f"{b['due']} members have fees due. "
                   f"{b['expiring']} memberships will expire within {b['window']} days.")
        await notify(b["owner_id"], "reminder_summary", f"Daily summary - {b['name']}", message, gym_id)
        owner = await db.users.find_one({"user_id": b["owner_id"]}, {"_id": 0})
        if owner:
            await send_email(to=owner["email"], subject=f"Daily gym summary - {b['name']}",
                             html=email_template(f"Daily summary for {b['name']}", [
                                 message, "Sign in to your gym owner dashboard to follow up with members.",
                             ]))
        sent += 1

    logger.info(f"Daily reminders run {run_id}: {sent} reminders sent")


@router.post("/reminders")
async def cron_reminders(request: Request, background: BackgroundTasks):
    # Cron endpoints must ack 2xx immediately; enqueue/background the actual work.
    _authorize(request)
    try:
        envelope = await request.json()
    except Exception:
        envelope = {}
    run_id = request.headers.get("X-Webhook-Id") or envelope.get("run_id") or iso(now_utc())
    background.add_task(send_daily_reminders, run_id)
    return {"status": "accepted", "run_id": run_id}
