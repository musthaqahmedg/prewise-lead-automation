import json
import sqlite3
import time
import uuid

from . import config
from .capture import now
from .guardrails import mask

# Allowed status changes. Enforced here in code, never left to the prompt.
TRANSITIONS = {
    "new": {"qualifying"},
    "qualifying": {"awaiting_reply", "scored", "handed_over", "human_review", "opted_out"},
    "awaiting_reply": {"qualifying", "scored", "handed_over", "opted_out"},
    "scored": {"follow_up_sent", "nurture", "parked", "human_review", "handed_over", "qualifying", "opted_out"},
    "follow_up_sent": {"qualifying", "meeting_booked", "handed_over", "human_review", "closed", "opted_out"},
    "meeting_booked": {"handed_over", "closed", "opted_out"},
    "nurture": {"qualifying", "closed", "opted_out"},
    "parked": {"qualifying", "closed", "opted_out"},
    "human_review": {"qualifying", "follow_up_sent", "handed_over", "closed", "opted_out"},
    "handed_over": {"closed", "opted_out"},
    "closed": set(),
    "opted_out": set(),
}

SCHEMA = """
CREATE TABLE IF NOT EXISTS leads (
    id TEXT PRIMARY KEY, source TEXT, name TEXT, email TEXT, phone TEXT, instagram_handle TEXT,
    company TEXT, location TEXT, fields TEXT, score TEXT, points INTEGER, reason TEXT,
    confidence REAL, signals TEXT, status TEXT, owner TEXT, clarify_asked INTEGER DEFAULT 0,
    created_at TEXT, updated_at TEXT);
CREATE TABLE IF NOT EXISTS lead_messages (lead_id TEXT, event_id TEXT, source TEXT, text TEXT, received_at TEXT);
CREATE TABLE IF NOT EXISTS processed_events (event_id TEXT PRIMARY KEY, lead_id TEXT, at TEXT);
CREATE TABLE IF NOT EXISTS activity (lead_id TEXT, at TEXT, kind TEXT, detail TEXT);
CREATE TABLE IF NOT EXISTS audit (lead_id TEXT, event_id TEXT, at TEXT, input TEXT, model TEXT,
    prompt_version TEXT, model_output TEXT, decision TEXT, action TEXT);
CREATE TABLE IF NOT EXISTS outbox (id INTEGER PRIMARY KEY AUTOINCREMENT, lead_id TEXT, channel TEXT,
    template TEXT, body TEXT, status TEXT, dedupe_key TEXT UNIQUE, at TEXT);
CREATE TABLE IF NOT EXISTS error_queue (at TEXT, stage TEXT, lead_id TEXT, event_id TEXT, error TEXT);
"""


class CRMError(Exception):
    pass


def connect(path=None):
    db = sqlite3.connect(path or config.DB_PATH)
    db.row_factory = sqlite3.Row
    db.executescript(SCHEMA)
    return db


def write(db, sql, params=(), retries=3):
    """Every write goes through here: retry a few times, then give up loudly."""
    for attempt in range(retries):
        try:
            cur = db.execute(sql, params)
            db.commit()
            return cur
        except sqlite3.IntegrityError:
            raise
        except sqlite3.Error as e:
            if attempt == retries - 1:
                raise CRMError(str(e))
            time.sleep(0.2 * (attempt + 1))


def log(db, lead_id, kind, detail):
    write(db, "INSERT INTO activity VALUES (?,?,?,?)", (lead_id, now(), kind, mask(str(detail))))


def push_error(db, stage, error, lead_id=None, event_id=None):
    try:
        write(db, "INSERT INTO error_queue VALUES (?,?,?,?,?)", (now(), stage, lead_id, event_id, str(error)[:500]))
    except CRMError:
        # database itself is down: keep the error in a file so nothing is lost
        with open("error_queue.jsonl", "a") as f:
            f.write(json.dumps({"at": now(), "stage": stage, "lead_id": lead_id, "error": str(error)}) + "\n")


# ---------- idempotency ----------

def seen_event(db, event_id):
    return db.execute("SELECT lead_id FROM processed_events WHERE event_id=?", (event_id,)).fetchone()


def mark_event(db, event_id, lead_id):
    write(db, "INSERT OR IGNORE INTO processed_events VALUES (?,?,?)", (event_id, lead_id, now()))


# ---------- leads ----------

def find_lead(db, email=None, phone=None, handle=None):
    """De-duplication: same email, phone or Instagram handle means the same person."""
    for col, val in (("email", email), ("phone", phone), ("instagram_handle", handle)):
        if val:
            row = db.execute(f"SELECT * FROM leads WHERE {col}=?", (val,)).fetchone()
            if row:
                return row
    return None


def create_lead(db, lead):
    lead_id = "L-" + uuid.uuid4().hex[:8]
    t = now()
    write(db, """INSERT INTO leads (id, source, name, email, phone, instagram_handle, status, owner,
                 created_at, updated_at) VALUES (?,?,?,?,?,?,?,?,?,?)""",
          (lead_id, lead.source, lead.name, lead.email, lead.phone, lead.instagram_handle,
           "new", "bot", t, t))
    log(db, lead_id, "created", f"from {lead.source}")
    return lead_id


def fill_contact(db, lead_id, **values):
    """Add contact details we didn't have before (never overwrite)."""
    row = get_lead(db, lead_id)
    for col, val in values.items():
        if val and not row[col]:
            write(db, f"UPDATE leads SET {col}=? WHERE id=?", (val, lead_id))


def add_message(db, lead_id, lead):
    write(db, "INSERT INTO lead_messages VALUES (?,?,?,?,?)",
          (lead_id, lead.event_id, lead.source, lead.message, lead.received_at))


def all_messages(db, lead_id):
    rows = db.execute("SELECT text FROM lead_messages WHERE lead_id=? ORDER BY rowid", (lead_id,)).fetchall()
    return "\n".join(r["text"] for r in rows)


def get_lead(db, lead_id):
    return db.execute("SELECT * FROM leads WHERE id=?", (lead_id,)).fetchone()


def set_status(db, lead_id, new_status, owner=None):
    current = get_lead(db, lead_id)["status"]
    if current == new_status:
        return
    if new_status not in TRANSITIONS[current]:
        raise ValueError(f"invalid status change {current} -> {new_status}")
    write(db, "UPDATE leads SET status=?, owner=COALESCE(?, owner), updated_at=? WHERE id=?",
          (new_status, owner, now(), lead_id))
    log(db, lead_id, "status", f"{current} -> {new_status}")


def save_qualification(db, lead_id, q, result):
    write(db, """UPDATE leads SET fields=?, company=COALESCE(?, company), location=COALESCE(?, location),
                 score=?, points=?, reason=?, confidence=?, signals=?, updated_at=? WHERE id=?""",
          (q.model_dump_json(), q.company, q.location, result["score"], result["points"],
           result["reason"], result["confidence"], json.dumps(result["signals"]), now(), lead_id))
    log(db, lead_id, "scored", f"{result['score']} ({result['points']} pts, conf {result['confidence']})")


def audit(db, lead_id, event_id, text, meta, decision, action):
    write(db, "INSERT INTO audit VALUES (?,?,?,?,?,?,?,?,?)",
          (lead_id, event_id, now(), mask(text), meta.get("model"), meta.get("prompt_version"),
           mask(meta.get("raw") or ""), json.dumps(decision), action))
