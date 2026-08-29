import os
import logging

from whatsapp import to_e164

logger = logging.getLogger("gymmonitor.sms")


def sms_enabled() -> bool:
    return all(os.environ.get(k) for k in ("TWILIO_ACCOUNT_SID", "TWILIO_AUTH_TOKEN", "TWILIO_SMS_FROM"))


def send_sms(phone: str, message: str) -> dict:
    """Best-effort SMS via Twilio. Never raises."""
    if not sms_enabled():
        return {"ok": False, "error": "SMS is not configured"}
    to = to_e164(phone)
    if not to:
        return {"ok": False, "error": f"Unusable phone number: {phone!r}"}
    try:
        from twilio.rest import Client

        client = Client(os.environ["TWILIO_ACCOUNT_SID"], os.environ["TWILIO_AUTH_TOKEN"])
        msg = client.messages.create(from_=os.environ["TWILIO_SMS_FROM"], to=to, body=message[:600])
        return {"ok": True, "sid": msg.sid, "status": msg.status}
    except Exception as e:
        detail = str(e)
        if "unverified" in detail or "verified" in detail or "trial" in detail.lower():
            detail = ("Twilio trial accounts can only text verified numbers. Verify this number in "
                      "Twilio Console > Phone Numbers > Verified Caller IDs, or upgrade the account.")
        elif "429" in detail or "Rate limit" in detail:
            detail = "Twilio rate limit reached (trial account). Try again in a minute."
        elif "not a valid phone number" in detail or "21606" in detail or "21212" in detail:
            detail = ("Your Twilio SMS sender number is not valid for this destination. Buy an SMS-capable "
                      "Twilio number (Console > Phone Numbers > Buy a number) and set it as the sender.")
        logger.error(f"SMS send failed: {detail}")
        return {"ok": False, "error": detail[:400]}
