import os
import re
import logging

logger = logging.getLogger("gymmonitor.whatsapp")

DEFAULT_CC = os.environ.get("WHATSAPP_DEFAULT_COUNTRY_CODE", "+91")


def whatsapp_enabled() -> bool:
    return all(os.environ.get(k) for k in ("TWILIO_ACCOUNT_SID", "TWILIO_AUTH_TOKEN", "TWILIO_WHATSAPP_FROM"))


def to_e164(phone: str) -> str | None:
    if not phone:
        return None
    digits = re.sub(r"[^\d+]", "", str(phone))
    if digits.startswith("+"):
        return digits if len(digits) >= 11 else None
    digits = digits.lstrip("0")
    if len(digits) < 10:
        return None
    return f"{DEFAULT_CC}{digits[-10:]}" if len(digits) == 10 else f"+{digits}"


def send_whatsapp(phone: str, message: str) -> dict:
    """Best-effort WhatsApp send via Twilio. Never raises."""
    if not whatsapp_enabled():
        return {"ok": False, "error": "WhatsApp is not configured"}
    to = to_e164(phone)
    if not to:
        return {"ok": False, "error": f"Unusable phone number: {phone!r}"}
    try:
        from twilio.rest import Client

        client = Client(os.environ["TWILIO_ACCOUNT_SID"], os.environ["TWILIO_AUTH_TOKEN"])
        sender = os.environ["TWILIO_WHATSAPP_FROM"]
        if not sender.startswith("whatsapp:"):
            sender = f"whatsapp:{to_e164(sender) or sender}"
        content_sid = os.environ.get("TWILIO_CONTENT_SID", "").strip()
        kwargs = {"from_": sender, "to": f"whatsapp:{to}"}
        if content_sid:
            kwargs["content_sid"] = content_sid
            kwargs["content_variables"] = f'{{"1": {message[:900]!r}}}'.replace("'", '"')
        else:
            kwargs["body"] = message[:1500]
        msg = client.messages.create(**kwargs)
        return {"ok": True, "sid": msg.sid, "status": msg.status}
    except Exception as e:
        detail = str(e)
        if "ContentSid Required" in detail or "63016" in detail:
            detail = ("WhatsApp needs an open conversation: the recipient must first send the sandbox "
                      "join code from their WhatsApp (or you must use an approved template on a paid "
                      "Twilio account).")
        elif "429" in detail or "Rate limit" in detail:
            detail = "Twilio rate limit reached (trial account). Try again in a minute."
        elif "verified recipient" in detail or "trial phone number is assigned" in detail:
            detail = ("Twilio trial accounts only message verified numbers. Ask this number to send your "
                      "sandbox join code on WhatsApp (Twilio Console > Messaging > Try it out > Send a "
                      "WhatsApp message), or upgrade the Twilio account.")
        logger.error(f"WhatsApp send failed: {detail}")
        return {"ok": False, "error": detail[:400]}
