# Scoring rubric

The LLM only reads the message and fills in fields. The score itself is calculated in plain Python (`app/scoring.py`), so it is the same every time and a lead can't talk its way into a better score.

## Points

| Signal | Points | Why it matters for a services business |
|---|---|---|
| Clear, specific need ("Shopify store for my bakery") | 30 | We can only scope and quote something concrete |
| Vague need ("price?", "tell me more") | 10 | Some interest, but nothing to act on yet |
| Budget 1 lakh or more | 20 | Covers a typical website/app project |
| Budget 30k - 1 lakh | 12 | Small project, still workable |
| Budget under 30k | 5 | Usually too small, but not zero |
| Wants to start within 30 days | 20 | Urgency is the strongest buying signal |
| Within 31 - 90 days | 8 | Real but not urgent |
| Later / "someday" | 2 | Long nurture |
| Writer is the decision-maker (owner, founder, director) | 15 | Shorter sales cycle |
| Writer collects options for someone else | 7 | Needs a second conversation |
| Email or phone given | 10 | We can actually reach them |
| Instagram handle only | 5 | Reachable, but weaker channel |
| Company named | 5 | Easier to qualify |

Maximum: 100.

## Labels

- **Hot: 70+ points** - book a consultation (Google Meet) right away
- **Warm: 35 - 69** - personalised follow-up asking for budget and timing
- **Cold: below 35** - low-touch nurture, or parked

## Hard rules (applied before the points)

1. Students, job seekers, spam, "just browsing" and out-of-scope requests are always **Cold** and parked.
2. **Hot-lead protection:** a clear need + start within 30 days + decision-maker is **Hot even if no budget is mentioned**. People often leave out the budget on first contact, and missing a ready buyer costs much more than one extra sales call.
3. Missing information gives **0 points**, never a guess. That is how "score conservatively when there is no reply" is handled.

## Confidence

`confidence = 0.6 x model confidence + 0.4 x completeness`

Completeness is how many of the five key facts (need, budget, timeline, decision-maker, contact) we actually know. Below **0.45** the lead goes to a human instead of getting an automated message.

## Why these weights

For a small agency the two things that predict a closed deal are a **concrete project** and **urgency**, so those carry the most points. Budget matters but people are shy about it early. The thresholds were set by hand on the five hot / five warm examples, then checked on the full 35-lead test set (see `docs/evaluation_report.md`).
