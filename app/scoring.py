from .config import LOW_CONFIDENCE

# Scoring is plain code, not the LLM. The LLM only reads the message;
# this file decides Hot / Warm / Cold, so the result is consistent and explainable.

HOT_AT = 70
WARM_AT = 35
NOT_A_CLIENT = {"student", "job_seeker", "spam", "browsing", "other"}


def score_lead(q, has_contact, has_handle):
    points, signals = 0, []

    def add(n, why):
        nonlocal points
        points += n
        signals.append(f"+{n} {why}")

    if q.need_clarity == "clear":
        add(30, "clear need")
    elif q.need_clarity == "vague":
        add(10, "vague need")

    if q.budget_inr:
        if q.budget_inr >= 100_000:
            add(20, "budget 1L+")
        elif q.budget_inr >= 30_000:
            add(12, "budget 30k-1L")
        else:
            add(5, "small budget")

    if q.timeline_days is not None:
        if q.timeline_days <= 30:
            add(20, "starts within a month")
        elif q.timeline_days <= 90:
            add(8, "starts within 3 months")
        else:
            add(2, "no rush")

    if q.decision_maker == "yes":
        add(15, "decision-maker")
    elif q.decision_maker == "partial":
        add(7, "influencer, not final decider")

    if has_contact:
        add(10, "email/phone given")
    elif has_handle:
        add(5, "instagram handle only")

    if q.company:
        add(5, "company named")

    # hard rules
    if q.lead_type in NOT_A_CLIENT or not q.in_scope:
        label = "cold"
        reason = f"not a client enquiry ({q.lead_type if q.lead_type != 'prospect' else 'out of scope'})"
    elif q.need_clarity == "clear" and (q.timeline_days or 999) <= 30 and q.decision_maker == "yes":
        # protect hot-lead recall: an urgent, specific request from the decision-maker
        # is hot even if no budget was mentioned
        label = "hot"
        reason = "urgent, specific request from the decision-maker"
    elif points >= HOT_AT:
        label = "hot"
        reason = "strong need, budget/timing and decision-maker signals"
    elif points >= WARM_AT:
        label = "warm"
        reason = "genuine interest but budget, timing or decision-maker unclear"
    else:
        label = "cold"
        reason = "too little information or intent"

    # confidence: mix the model's own confidence with how complete the record is
    known = [q.need_clarity != "none", q.budget_inr is not None, q.timeline_days is not None,
             q.decision_maker != "unknown", has_contact or has_handle]
    completeness = sum(known) / len(known)
    confidence = round(0.6 * q.confidence + 0.4 * completeness, 2)

    return {
        "score": label,
        "points": points,
        "reason": reason,
        "signals": signals,
        "confidence": confidence,
        "low_confidence": confidence < LOW_CONFIDENCE,
    }
