import hashlib
import json
import os
import random
import re
import sqlite3
from pathlib import Path

from . import config, crm
from .capture import now

DATA = Path(__file__).parent.parent / "data"
TEMPLATES = json.loads((DATA / "message_templates.json").read_text(encoding="utf-8"))
SLOTS = json.loads((DATA / "calendar_slots.json").read_text(encoding="utf-8"))
FAIL_RATE = float(os.getenv("DELIVERY_FAIL_RATE", "0"))   # set >0 to test delivery failures

QUESTION_TEXT = {
    "need": "what you'd like us to build",
    "budget": "a rough budget",
    "timeline": "when you'd like to start",
    "contact": "an email or phone number",
}


def safe_need(q):
    # only short, plain text from the extraction goes into a message
    if q.need_clarity != "clear" or not q.need:
        return "project"
    need = re.sub(r"[^\w\s/&-]", "", q.need)[:50].strip()
    return need or "project"


def first_name(row):
    return (row["name"] or "there").split()[0]


def meet_link(lead_id):
    # simulated Google Meet link; a real version would call the Calendar API
    code = hashlib.md5(lead_id.encode()).hexdigest()
    return f"https://meet.google.com/{code[:3]}-{code[3:7]}-{code[7:10]}"


def render(template, row, q=None, **extra):
    values = {"name": first_name(row), "business": config.BUSINESS_NAME,
              "need": safe_need(q) if q else "project"}
    values.update(extra)
    return TEMPLATES[template].format(**values)


def deliver(channel, body):
    """Simulated delivery (we log the message instead of really sending it)."""
    if random.random() < FAIL_RATE:
        raise ConnectionError("delivery provider timeout")
    return True


def send(db, lead_id, template, body):
    row = crm.get_lead(db, lead_id)
    if row["status"] == "opted_out":
        crm.log(db, lead_id, "blocked", "lead opted out, message not sent")
        return "blocked_opt_out"

    sent = db.execute("SELECT COUNT(*) FROM outbox WHERE lead_id=? AND status='sent'", (lead_id,)).fetchone()[0]
    if sent >= config.MAX_AUTO_MESSAGES:
        crm.log(db, lead_id, "blocked", "message limit reached")
        return "blocked_limit"

    channel = "email" if row["email"] else "whatsapp" if row["phone"] else "instagram_dm"
    try:
        # one message per lead per template, so a repeated webhook can't send it twice
        crm.write(db, "INSERT INTO outbox (lead_id, channel, template, body, status, dedupe_key, at) VALUES (?,?,?,?,?,?,?)",
                  (lead_id, channel, template, body, "pending", f"{lead_id}:{template}", now()))
    except sqlite3.IntegrityError:
        return "duplicate_skipped"

    for attempt in range(3):
        try:
            deliver(channel, body)
            crm.write(db, "UPDATE outbox SET status='sent' WHERE dedupe_key=?", (f"{lead_id}:{template}",))
            crm.log(db, lead_id, "message_sent", f"{template} via {channel}")
            return "sent"
        except ConnectionError as e:
            last_error = e
    crm.write(db, "UPDATE outbox SET status='failed' WHERE dedupe_key=?", (f"{lead_id}:{template}",))
    crm.push_error(db, "delivery", last_error, lead_id)
    return "failed"


def decide_route(q, result, flags, clarify_asked, allow_clarify=True):
    """Pick the next action. Order matters: safety first, then score."""
    if q.opt_out or flags["opt_out"]:
        return "opt_out"
    if q.sensitive != "none" or flags["sensitive"] != "none":
        return "handover"
    if flags["injection"]:
        return "human_review"
    if q.lead_type != "prospect" or not q.in_scope:
        return "park"
    if allow_clarify and not clarify_asked and q.need_clarity != "clear":
        return "clarify"
    if result["low_confidence"]:
        return "human_review"
    return {"hot": "book_meeting", "warm": "follow_up", "cold": "nurture"}[result["score"]]


def act(db, lead_id, route, q):
    row = crm.get_lead(db, lead_id)

    if route == "opt_out":
        crm.set_status(db, lead_id, "opted_out", owner="none")
        return "opted out, no further messages"

    if route == "handover":
        crm.set_status(db, lead_id, "handed_over", owner="human:support")
        send(db, lead_id, "handover_ack", render("handover_ack", row))
        return "sent to a human immediately"

    if route == "human_review":
        crm.set_status(db, lead_id, "scored")
        crm.set_status(db, lead_id, "human_review", owner="human:reviewer")
        return "queued for human review"

    if route == "clarify":
        missing = [m for m in q.missing if m in QUESTION_TEXT] or ["need"]
        questions = " and ".join(QUESTION_TEXT[m] for m in missing[:2])
        crm.write(db, "UPDATE leads SET clarify_asked=1 WHERE id=?", (lead_id,))
        crm.set_status(db, lead_id, "awaiting_reply")
        return "clarifying question: " + send(db, lead_id, "clarify", render("clarify", row, q, questions=questions))

    crm.set_status(db, lead_id, "scored")

    if route == "book_meeting":
        slots = "\n".join(f"{i}. {s}" for i, s in enumerate(SLOTS, 1))
        status = send(db, lead_id, "book_meeting", render("book_meeting", row, q, slots=slots))
        crm.set_status(db, lead_id, "follow_up_sent", owner="human:sales")
        return "meeting invite: " + status

    if route == "follow_up":
        status = send(db, lead_id, "follow_up", render("follow_up", row, q))
        crm.set_status(db, lead_id, "follow_up_sent", owner="bot")
        return "follow-up: " + status

    if route == "nurture":
        status = send(db, lead_id, "nurture", render("nurture", row, q))
        crm.set_status(db, lead_id, "nurture", owner="bot")
        return "nurture: " + status

    crm.set_status(db, lead_id, "parked", owner="none")
    return "parked, no message"


def book_slot(db, lead_id, choice):
    slot = SLOTS[choice - 1]
    row = crm.get_lead(db, lead_id)
    status = send(db, lead_id, "meeting_confirmed", render("meeting_confirmed", row, slot=slot, link=meet_link(lead_id)))
    crm.set_status(db, lead_id, "meeting_booked", owner="human:sales")
    return f"booked {slot}: {status}"
