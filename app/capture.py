import re
from datetime import datetime, timezone
from .schemas import Lead

EMAIL_IN_TEXT = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
PHONE_IN_TEXT = re.compile(r"\+?\d[\d\s-]{8,}\d")


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def clean_email(email):
    if not email:
        return None
    email = email.strip().lower()
    return email if "@" in email else None


def clean_phone(phone):
    if not phone:
        return None
    digits = re.sub(r"\D", "", str(phone))
    return digits[-10:] if len(digits) >= 10 else None


def from_instagram(p):
    # DM, comment or lead-form webhook from Instagram (simulated)
    sender = p.get("from", {})
    return Lead(
        event_id=p["id"],
        source="instagram",
        name=sender.get("name"),
        instagram_handle=(sender.get("username") or "").lower() or None,
        email=clean_email(p.get("email")),
        phone=clean_phone(p.get("phone")),
        message=p.get("text", ""),
        received_at=p.get("timestamp") or now(),
    )


def from_website(p):
    # contact form submission from the website
    return Lead(
        event_id=p["submission_id"],
        source="website",
        name=p.get("full_name"),
        email=clean_email(p.get("email")),
        phone=clean_phone(p.get("phone")),
        message=p.get("message", ""),
        received_at=p.get("submitted_at") or now(),
    )


def capture(source, payload):
    if source == "instagram":
        lead = from_instagram(payload)
    elif source == "website":
        lead = from_website(payload)
    else:
        raise ValueError(f"unknown source: {source}")

    # people often type their email or number inside the message itself
    if not lead.email and (m := EMAIL_IN_TEXT.search(lead.message)):
        lead.email = clean_email(m.group())
    if not lead.phone and (m := PHONE_IN_TEXT.search(lead.message)):
        lead.phone = clean_phone(m.group())
    return lead
