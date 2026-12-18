# Workflow diagram

GitHub renders this diagram automatically.

```mermaid
flowchart TD
    IG[Instagram DM / comment / lead form<br/>simulated webhook] --> CAP
    WEB[Website contact form] --> CAP

    CAP[1. Capture<br/>normalise to one Lead schema] --> IDEM{Seen this<br/>event id before?}
    IDEM -- yes --> IGNORE[Ignore<br/>no new record, no new message]
    IDEM -- no --> DEDUP{Same email, phone<br/>or Instagram handle?}
    DEDUP -- yes --> MERGE[Merge into existing lead]
    DEDUP -- no --> NEW[Create new lead]
    MERGE --> STORE
    NEW --> STORE[3. Store in SQLite CRM<br/>status + activity history]

    STORE --> STOPPED{Opted out, handed over<br/>or meeting booked?}
    STOPPED -- yes --> NOACT[No automated action]
    STOPPED -- no --> QUAL

    QUAL[2. Qualify<br/>Gemini fills the schema] --> VALID{Valid JSON?}
    VALID -- no --> REPAIR[Retry / repair prompt]
    REPAIR --> VALID
    VALID -- still failing --> FALLBACK[Keyword rules fallback<br/>+ error queue]
    VALID -- yes --> SCORE
    FALLBACK --> SCORE

    SCORE[4. Score in code<br/>points rubric + confidence] --> ROUTE{5. Route}

    ROUTE -- opt-out --> OPT[Opted out<br/>never message again]
    ROUTE -- complaint / legal / abuse / wants human --> HAND[Handed over to human<br/>immediately]
    ROUTE -- injection detected --> REVIEW[Human review]
    ROUTE -- student / spam / out of scope --> PARK[Parked]
    ROUTE -- need unclear --> CLAR[Ask clarifying question]
    ROUTE -- low confidence --> REVIEW
    ROUTE -- Hot --> MEET[Send meeting slots<br/>reply 1/2/3 books Google Meet]
    ROUTE -- Warm --> FOLLOW[Personalised follow-up]
    ROUTE -- Cold --> NURT[Nurture message]

    CLAR -- no reply --> SCORE2[Re-score with what we have<br/>missing = 0 points]
    SCORE2 --> ROUTE

    MEET --> SEND
    FOLLOW --> SEND
    NURT --> SEND
    CLAR --> SEND
    SEND[Send from approved template<br/>checks: opt-out, max 3 messages,<br/>one per template] --> DELIV{Delivered?}
    DELIV -- no, after 3 tries --> ERR[Error queue]
    DELIV -- yes --> LOG[Audit log<br/>masked input, model output,<br/>decision, model + prompt version]
```

## Where a human takes over

| Situation | Owner |
|---|---|
| Complaint, legal threat, abuse, "I want a real person" | `human:support`, immediately |
| Prompt injection or confidence below 0.45 | `human:reviewer` |
| Hot lead (meeting invite sent or booked) | `human:sales` |
| Everything else | `bot` |
