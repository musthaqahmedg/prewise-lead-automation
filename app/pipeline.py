import re
import time

from . import crm
from .actions import act, book_slot, decide_route
from .capture import capture, clean_email, clean_phone
from .extract import extract
from .guardrails import check
from .scoring import score_lead


def qualify_and_act(db, lead_id, event_id, settings, allow_clarify=True):
    """Steps 2, 4 and 5 for one lead: read all its messages, score, act."""
    crm.set_status(db, lead_id, "qualifying")
    text = crm.all_messages(db, lead_id)
    flags = check(text)

    q, meta = extract(text, **settings)
    if meta.get("fallback"):
        crm.push_error(db, "llm", meta.get("error") or "invalid output, used rules fallback", lead_id, event_id)

    crm.fill_contact(db, lead_id, email=clean_email(q.email), phone=clean_phone(q.phone))
    row = crm.get_lead(db, lead_id)
    result = score_lead(q, has_contact=bool(row["email"] or row["phone"]), has_handle=bool(row["instagram_handle"]))
    crm.save_qualification(db, lead_id, q, result)

    route = decide_route(q, result, flags, row["clarify_asked"], allow_clarify)
    action = act(db, lead_id, route, q)
    crm.audit(db, lead_id, event_id, text, meta, {**result, "flags": flags}, f"{route}: {action}")
    return {"lead_id": lead_id, "score": result["score"], "points": result["points"],
            "confidence": result["confidence"], "reason": result["reason"], "route": route,
            "action": action, "fields": q.model_dump(), "flags": flags, "meta": meta}


def process_event(db, source, payload, settings=None):
    """Full workflow for one incoming webhook: Capture -> Qualify -> Store -> Score -> Act."""
    settings = settings or {}
    start = time.time()

    # 1. Capture
    lead = capture(source, payload)

    # idempotency: the same webhook twice does nothing the second time
    seen = crm.seen_event(db, lead.event_id)
    if seen:
        return {"lead_id": seen["lead_id"], "route": "duplicate_event", "action": "ignored repeated webhook"}

    # 3. Store (with de-duplication across channels)
    existing = crm.find_lead(db, lead.email, lead.phone, lead.instagram_handle)
    if existing:
        lead_id = existing["id"]
        crm.fill_contact(db, lead_id, email=lead.email, phone=lead.phone, instagram_handle=lead.instagram_handle)
        crm.log(db, lead_id, "merged", f"new message from {lead.source}")
    else:
        lead_id = crm.create_lead(db, lead)
    crm.add_message(db, lead_id, lead)
    crm.mark_event(db, lead.event_id, lead_id)

    row = crm.get_lead(db, lead_id)
    if row["status"] in ("opted_out", "handed_over", "meeting_booked", "closed"):
        crm.log(db, lead_id, "no_action", f"lead is {row['status']}")
        return {"lead_id": lead_id, "route": "no_action", "action": f"lead is {row['status']}",
                "merged": bool(existing)}

    # an answer to the meeting invite ("2") books the slot
    if row["status"] == "follow_up_sent" and row["owner"] == "human:sales":
        m = re.fullmatch(r"\s*(?:slot\s*)?([123])\s*\.?\s*", lead.message.lower())
        if m:
            return {"lead_id": lead_id, "route": "booked", "action": book_slot(db, lead_id, int(m.group(1)))}

    # 2, 4, 5. Qualify, Score, Act
    try:
        out = qualify_and_act(db, lead_id, lead.event_id, settings)
    except crm.CRMError as e:
        crm.push_error(db, "crm_write", e, lead_id, lead.event_id)
        return {"lead_id": lead_id, "route": "error", "action": "saved to error queue"}
    out["merged"] = bool(existing)
    out["latency_s"] = round(time.time() - start, 2)
    return out


def no_reply(db, lead_id, settings=None):
    """Clarifying question got no answer: score with what we have (missing info = 0 points)."""
    return qualify_and_act(db, lead_id, "no-reply", settings or {}, allow_clarify=False)
