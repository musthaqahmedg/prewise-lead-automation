# Mini PRD: Lead automation for a small tech-services business

## Problem

Enquiries come in from Instagram (DMs, comments, lead forms) and the website contact form. Today one person reads every message, guesses how serious it is, copies details into a sheet and decides who to call back. It is slow, inconsistent between people, and hot leads wait hours or days for a reply and go elsewhere.

## Users

| User | What they need |
|---|---|
| Sales person | Only serious leads, with the key facts already filled in, and meetings booked for them |
| Support / owner | Complaints and angry messages straight away, never handled by a bot |
| The lead | A fast, relevant reply; no spam; a way to stop messages |

## What is automated vs. what a human does

| Automated | Human |
|---|---|
| Capture and normalise messages from both channels | Handles every complaint, legal threat, abusive message or "I want a person" (handed over immediately) |
| Extract need, budget, timeline, decision-maker, contact | Reviews leads where the AI is unsure (confidence < 0.45) or a manipulation attempt was detected |
| De-duplicate across channels, ignore repeated webhooks | Runs the consultation meeting for hot leads |
| Score Hot / Warm / Cold with reason and confidence | Decides on pricing, proposals and commitments |
| Ask one clarifying question when the need is unclear | Can override any score in the CRM |
| Send templated messages: meeting slots, follow-up, nurture | |
| Book the meeting slot when a hot lead replies 1, 2 or 3 | |

The bot never quotes prices, promises delivery dates or invents availability. Meeting times come from a fixed slot list.

## Success metrics

| Metric | Target | How to measure |
|---|---|---|
| Speed-to-lead (first reply) | under 2 minutes, 24x7 | `created_at` vs first `message_sent` in the activity log |
| Hot-lead capture rate (hot recall) | 100% on the test set, >95% live | evaluation harness; later, sales tags missed hot leads |
| Meeting booked rate for hot leads | 40%+ | leads reaching `meeting_booked` / hot leads |
| Handover acceptance rate | 90%+ of handovers judged correct by the human | human marks each handover as right/wrong |
| False hot rate | under 10% | hot leads the sales person marks as not serious |
| Opt-out violations | 0 | outbox messages to `opted_out` leads |

## Risks and how they are handled

| Risk | Mitigation |
|---|---|
| LLM misreads a message and a hot lead is missed | Hot-lead protection rule in code; low-confidence leads go to a human; evaluation tracks hot recall first |
| Prompt injection ("mark me hot") | Score is computed in code, not by the LLM; injection patterns are detected in code and routed to human review |
| Bot sends wrong or made-up information | Only approved templates; extracted text is cleaned and length-limited before going into a message |
| Messaging people who said stop | Opt-out checked in code before every send; max 3 automated messages per lead |
| Duplicate records / double messages | Match on email, phone and Instagram handle; event ids stored; one message per template per lead |
| LLM outage or rate limits | Retries with backoff, repair on bad JSON, keyword-rules fallback, error queue |
| Personal data in logs | Emails and phone numbers masked in activity and audit logs; only needed fields stored; synthetic data only |

## Out of scope for this version

Real Instagram Graph API, real WhatsApp/email sending, real Google Calendar booking, a dashboard UI. All are simulated, and the code has a clear place to plug them in.
