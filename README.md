# Lead automation: Capture -> Qualify -> Store -> Score -> Act

My submission for the Prewise AI Engineer (AI Workflows) assignment.

A small agentic workflow for a tech-services business that gets enquiries on Instagram and its website. It reads each lead, pulls out the key facts with an LLM, saves it in a CRM without duplicates, scores it Hot / Warm / Cold in code, and then books a meeting, follows up, nurtures, parks, or hands over to a human.

## Quick start

```bash
python -m venv venv
venv\Scripts\activate          # Windows  (source venv/bin/activate on Mac/Linux)
pip install -r requirements.txt
copy .env.example .env         # then put your Gemini API key in .env
jupyter notebook build.ipynb
```

The notebook `build.ipynb` is how I built and tested the project, one step per cell. Each `%%writefile` cell writes a file in `app/`, `prompts/` or `eval/`, so the repo is also a normal Python project.

Run the evaluation from the terminal:

```bash
python eval/run_eval.py --variants rules lite_v1 lite_v2 lite_v3
```

Results go to `eval/results.json` and `eval/report.md`.

No Gemini key? Everything still runs: the extractor falls back to the keyword rules.

## Project layout

```
app/
  schemas.py      Lead (one format for every source) and Qualification (what the LLM fills in)
  capture.py      Step 1 - Instagram and website payloads -> Lead
  extract.py      Step 2 - Gemini extraction with retries, JSON repair and fallback
  rules.py        keyword extractor: fallback + baseline for the evaluation
  crm.py          Step 3 - SQLite CRM, de-duplication, idempotency, status flow, audit log, error queue
  scoring.py      Step 4 - points rubric, hard rules, confidence
  actions.py      Step 5 - routing, templated messages, opt-out, message limit, meeting booking
  guardrails.py   injection / sensitive / opt-out checks in code, PII masking
  pipeline.py     joins the steps together
  config.py       settings (models, limits, thresholds)
prompts/          extract_v1.txt, extract_v2.txt, extract_v3.txt
data/             35 labelled test leads, message templates, meeting slots
eval/run_eval.py  evaluation harness
docs/             diagram, scoring rubric, prompt notes, evaluation report, PRD, reflection
build.ipynb       step-by-step build and demo notebook
```

## Stack and why

| Choice | Why |
|---|---|
| Python + plain functions | Easy to read and explain; no framework needed for a five-step flow |
| Gemini Flash-Lite (Google AI Studio) | Free tier, fast, good at JSON extraction. Flash is configured as model A, but it timed out on my connection, so Lite is the main model |
| Pydantic | Validates the LLM output against a schema; invalid output triggers repair |
| SQLite | A real database with zero setup. The tables map 1:1 to Supabase/Postgres if this goes live |
| Jupyter | Lets the reviewer follow the build step by step and see the results |

## Assumptions (where the brief was open)

- **Scoring thresholds:** Hot >= 70, Warm 35-69, Cold < 35 (see `docs/scoring_rubric.md`). Urgent + specific + decision-maker is always Hot, even without a budget, to protect hot-lead recall.
- **Clarifying questions:** at most one message with up to two questions, only when the need itself is unclear. Missing budget or timeline is asked in the normal warm follow-up instead.
- **No reply:** the lead is re-scored with what we know; missing facts give 0 points.
- **Message limit:** max 3 automated messages per lead, and one per template type.
- **Low confidence:** below 0.45 goes to human review.
- **Instagram:** simulated webhook payloads (Meta API needs business approval).
- **Sending:** messages are written to the `outbox` table instead of being sent. This keeps the demo safe and shows exactly what would go out. A real sender only needs to replace `deliver()` in `actions.py`.
- **Meetings:** slots come from `data/calendar_slots.json`; the Google Meet link is simulated. A real version would call the Google Calendar API.
- **Duplicates:** same email, phone (last 10 digits) or Instagram handle = same person.
- **Data:** all leads are synthetic. Emails and phone numbers are masked in logs.

## Reliability

- Repeated webhook -> ignored (`processed_events` table); one message per template per lead (`dedupe_key`).
- LLM timeout / 503 -> 3 tries with backoff; invalid JSON -> repair prompt; still failing -> keyword rules + `error_queue`.
- CRM write failure -> 3 retries, then error queue (or `error_queue.jsonl` if the database itself is down).
- Delivery failure -> 3 tries, then marked failed + error queue. Set `DELIVERY_FAIL_RATE=0.5` to test this.
- Status changes are checked against an allowed-transitions table in `crm.py`.

## Results (35 leads)

See `docs/evaluation_report.md` for the full report and failure analysis.

## How I used AI tools

I used Claude as a coding assistant. I worked out the flow and the scoring approach with it, then built the project cell by cell in the notebook, ran every step myself, and made changes when things broke (for example the timeout increase after Gemini Flash returned 504s, and prompt v3 after reading the v2 mistakes). The evaluation numbers come from my own runs on my machine. I can explain every design decision in the walkthrough.

## Demo video
https://drive.google.com/file/d/1hp8245_fJISXOPybeYjL6pRA-dD9nnOv/view?usp=sharing
