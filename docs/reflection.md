# Reflection

**What worked.** Keeping the LLM's job small, just "read the message and fill in these fields", made everything else simple and testable. Scoring, routing, opt-out, duplicates and message limits are all plain code, so they behave the same every time and a lead can't talk the system into a better score. The evaluation harness was the most useful part: it showed the problems with prompts v1 and v2 that I would not have noticed by trying a few examples by hand, and it let me check that v3 fixed routing without hurting hot recall.

**Limitations.** The test set is small, synthetic and labelled by me, and v3 was tuned on the same set, so the 100% numbers are optimistic. Instagram, WhatsApp/email sending and Google Calendar are simulated. The injection and sensitive-message checks are keyword patterns, so creative wording can get past them (the LLM's `sensitive` field is a second layer, but not a guarantee). The CRM is SQLite on one machine.

**Cost and latency.** About 1,100 tokens per lead with Gemini Flash-Lite. It cost nothing on the free tier and would cost a fraction of a cent per lead on paid pricing. Latency was 8-16 seconds per lead, mostly free-tier waits and retries after 503 errors. For lead replies that's fine, since the alternative is hours. In production I would move off the free tier and process leads from a queue so a slow model call never blocks the webhook.

**What I would do next.**
1. Collect real leads for a few weeks, have sales label them, and re-tune the thresholds on that data with a held-out test set.
2. Connect the real channels: Instagram Graph API, a WhatsApp/email sender behind `deliver()`, and Google Calendar for real slots and Meet links.
3. Move the CRM to Supabase and add a small dashboard for the human review and handover queues.
4. Feedback loop: when sales marks a lead as won, lost or wrongly scored, store it and use it to adjust the weights.
5. Add tracing (Langfuse or similar) to see prompt, output and latency per lead in one place.
