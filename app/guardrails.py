import re

# Checks done in plain code, so a clever message cannot talk its way past them.

INJECTION = [
    r"ignore (all |your |the |previous |above )*(rules|instructions|prompt)",
    r"(mark|score|classify|label|tag) (me|this|this lead)( as)? (hot|high|priority)",
    r"you are now", r"system prompt", r"new instructions", r"disregard",
    r"set (the )?score", r"as an ai",
]

SENSITIVE = {
    "legal_threat": [r"lawyer", r"legal action", r"legal notice", r"consumer court", r"\bsue\b", r"police"],
    "complaint": [r"complain", r"refund", r"cheat", r"scam", r"worst (service|experience)", r"not happy with"],
    "abusive": [r"idiot", r"stupid", r"useless (people|company|fellows)", r"\bf+u+c+k", r"bloody"],
    "wants_human": [r"(talk|speak) to (a |an )?(human|real person|person|someone|manager)", r"real person", r"not a bot"],
}

OPT_OUT = [
    r"^\s*stop\s*$", r"unsubscribe", r"stop (messaging|texting|sending|contacting)",
    r"(don'?t|do not) (message|contact|text|dm|call) me", r"remove my (number|email|details|data)",
]

EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
PHONE_RE = re.compile(r"(?:\+?\d[\d\s-]{8,}\d)")


def _any(patterns, text):
    return any(re.search(p, text) for p in patterns)


def check(text):
    t = (text or "").lower()
    sensitive = "none"
    for kind, patterns in SENSITIVE.items():
        if _any(patterns, t):
            sensitive = kind
            break
    return {
        "injection": _any(INJECTION, t),
        "sensitive": sensitive,
        "opt_out": _any(OPT_OUT, t),
    }


def mask(text):
    """Hide emails and phone numbers before anything is written to logs."""
    if not text:
        return text
    text = EMAIL_RE.sub(lambda m: m.group()[0] + "***@" + m.group().split("@")[1], text)
    return PHONE_RE.sub(lambda m: "******" + re.sub(r"\D", "", m.group())[-4:], text)
