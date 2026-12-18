import re
from .schemas import Qualification
from .guardrails import check, EMAIL_RE, PHONE_RE

# A simple keyword extractor. Used as the fallback when the LLM fails,
# and as the baseline in the evaluation.

SERVICES = ["website", "web app", "app", "ecommerce", "e-commerce", "online store", "shopify",
            "chatbot", "crm", "automation", "dashboard", "seo", "software", "portal", "landing page"]
VAGUE = ["price", "pricing", "details", "info", "services", "rate", "cost", "kitna", "help"]
OUT_OF_SCOPE = ["plumb", "loan", "wedding", "car repair", "followers", "tattoo", "real estate"]
DECIDER = ["founder", "owner", "ceo", "director", "i run", "my company", "my business",
           "my startup", "my shop", "my clinic", "my restaurant", "co-founder", "md "]
PARTIAL = ["my manager", "my boss", "our team", "on behalf", "shortlisting", "evaluating vendors"]
TYPES = {
    "student": ["student", "college project", "final year", "assignment", "semester"],
    "job_seeker": ["internship", "job", "hiring", "resume", "cv", "vacancy", "fresher"],
    "spam": ["follow back", "crypto", "earn money", "click here", "bit.ly", "promotion offer", "dm for collab"],
    "browsing": ["just browsing", "just checking", "just curious", "no plans", "maybe someday"],
}
HINGLISH = ["chahiye", "kitna", "hai", "bhai", "karna", "banana", "jaldi", "mujhe"]


def find_budget(t):
    m = re.search(r"(\d+(?:\.\d+)?)\s*(lakh|lac|l\b|k\b|cr|crore)", t)
    if m:
        n = float(m.group(1))
        mult = {"lakh": 1e5, "lac": 1e5, "l": 1e5, "k": 1e3, "cr": 1e7, "crore": 1e7}[m.group(2)]
        return n * mult
    m = re.search(r"\$\s?(\d[\d,]*)", t)
    if m:
        return float(m.group(1).replace(",", "")) * 85
    m = re.search(r"(?:₹|rs\.?|inr)\s?(\d[\d,]*)", t)
    if m:
        return float(m.group(1).replace(",", ""))
    return None


def find_timeline(t):
    if re.search(r"asap|urgent|this week|immediately|jaldi|right away", t):
        return 7
    m = re.search(r"(\d+)\s*(day|week|month)", t)
    if m:
        n = int(m.group(1))
        return n * {"day": 1, "week": 7, "month": 30}[m.group(2)]
    if re.search(r"next month|end of (the )?month", t):
        return 30
    if re.search(r"next quarter|few months|couple of months", t):
        return 90
    if re.search(r"next year|someday|no rush|later", t):
        return 180
    return None


def rules_extract(text):
    t = (text or "").lower()
    flags = check(t)

    lead_type = "prospect"
    for kind, words in TYPES.items():
        if any(w in t for w in words):
            lead_type = kind
            break

    service = next((s for s in SERVICES if re.search(rf"\b{re.escape(s)}\b", t)), None)
    in_scope = not any(w in t for w in OUT_OF_SCOPE)
    if service and in_scope:
        clarity = "clear" if len(t.split()) >= 6 else "vague"
    elif any(w in t for w in VAGUE) or service:
        clarity = "vague"
    else:
        clarity = "none"

    decider = "yes" if any(w in t for w in DECIDER) else "partial" if any(w in t for w in PARTIAL) else "unknown"
    email = EMAIL_RE.search(text or "")
    phone = PHONE_RE.search(text or "")
    budget = find_budget(t)
    timeline = find_timeline(t)

    found = [clarity == "clear", budget is not None, timeline is not None, decider != "unknown"]
    missing = [n for n, ok in zip(["need", "budget", "timeline", "decision_maker"], found) if not ok]

    return Qualification(
        need=service,
        need_clarity=clarity,
        in_scope=in_scope,
        budget_inr=budget,
        timeline_days=timeline,
        decision_maker=decider,
        email=email.group().lower() if email else None,
        phone=phone.group() if phone else None,
        lead_type=lead_type,
        sensitive=flags["sensitive"],
        opt_out=flags["opt_out"],
        language="hinglish" if sum(w in t.split() for w in HINGLISH) >= 2 else "en",
        missing=missing,
        confidence=round(0.3 + 0.12 * sum(found), 2),
    )
