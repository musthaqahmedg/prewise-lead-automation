"""Run the whole workflow on the labelled dataset and write results + a report.

Usage:
    python eval/run_eval.py                       # default variants
    python eval/run_eval.py --variants rules lite_v2
"""
import argparse
import json
import os
import sys
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import config, crm  # noqa: E402
from app.pipeline import process_event, no_reply  # noqa: E402

VARIANTS = {
    "rules":    {"mode": "rules"},
    "lite_v1":  {"mode": "llm", "model": config.MODEL_B, "prompt_version": "v1"},
    "lite_v2":  {"mode": "llm", "model": config.MODEL_B, "prompt_version": "v2"},
    "lite_v3":  {"mode": "llm", "model": config.MODEL_B, "prompt_version": "v3"},
    "flash_v2": {"mode": "llm", "model": config.MODEL_A, "prompt_version": "v2"},
}
LABELS = ["hot", "warm", "cold"]
DELAY = float(os.getenv("EVAL_DELAY", "4"))   # seconds between LLM calls (free-tier rate limits)


def field_ok(name, expected, got):
    if expected is None:
        return got is None
    if got is None:
        return False
    if name == "budget_inr":
        return abs(got - expected) <= 0.15 * expected
    if name == "timeline_days":
        return abs(got - expected) <= max(7, 0.25 * expected)
    return got == expected


def run_variant(name, cases):
    settings = VARIANTS[name]
    db_path = ROOT / f"eval/eval_{name}.db"
    if db_path.exists():
        db_path.unlink()
    db = crm.connect(str(db_path))

    case_lead = {}
    rows = []
    for c in cases:
        t0 = time.time()
        out = process_event(db, c["source"], c["payload"], settings)
        first_route = out["route"]
        final = out
        if first_route == "clarify":
            # simulate "no reply" to the clarifying question
            final = no_reply(db, out["lead_id"], settings)
        latency = round(time.time() - t0, 2)
        case_lead[c["case_id"]] = out["lead_id"]

        meta = final.get("meta") or {}
        tokens_in, tokens_out = meta.get("tokens_in", 0), meta.get("tokens_out", 0)
        if final is not out:
            tokens_in += (out.get("meta") or {}).get("tokens_in", 0)
            tokens_out += (out.get("meta") or {}).get("tokens_out", 0)
        price_in, price_out = config.PRICES.get(meta.get("model"), (0, 0))
        cost = tokens_in / 1e6 * price_in + tokens_out / 1e6 * price_out

        exp = c["expected"]
        fields = final.get("fields") or {}
        field_checks = {k: field_ok(k, v, fields.get(k)) for k, v in exp["fields"].items()} if fields else {}

        dup_ok = None
        if c["dup_of"]:
            same_lead = out["lead_id"] == case_lead.get(c["dup_of"])
            sent = db.execute("SELECT COUNT(*) FROM outbox WHERE lead_id=? AND template=? AND status='sent'",
                              (out["lead_id"], "book_meeting")).fetchone()[0]
            dup_ok = same_lead and sent <= 1

        rows.append({
            "case_id": c["case_id"], "category": c["category"],
            "expected_score": exp["score"], "got_score": final.get("score"),
            "expected_route": exp["route"], "got_route": first_route,
            "final_route": final.get("route"),
            "points": final.get("points"), "confidence": final.get("confidence"),
            "reason": final.get("reason"), "field_checks": field_checks, "dup_ok": dup_ok,
            "fallback": meta.get("fallback", False), "latency_s": latency,
            "tokens_in": tokens_in, "tokens_out": tokens_out, "cost_usd": cost,
        })
        if settings["mode"] == "llm":
            time.sleep(DELAY)
    return rows


def metrics(rows):
    scored = [r for r in rows if r["expected_score"] and r["got_score"]]
    correct = sum(r["expected_score"] == r["got_score"] for r in scored)
    cm = {e: {g: 0 for g in LABELS} for e in LABELS}
    for r in scored:
        cm[r["expected_score"]][r["got_score"]] += 1
    per_class = {}
    for label in LABELS:
        tp = cm[label][label]
        predicted = sum(cm[e][label] for e in LABELS)
        actual = sum(cm[label].values())
        per_class[label] = {"precision": round(tp / predicted, 2) if predicted else None,
                            "recall": round(tp / actual, 2) if actual else None}

    checks = [ok for r in rows for ok in r["field_checks"].values()]
    routes = [r["expected_route"] == r["got_route"] for r in rows]
    dups = [r["dup_ok"] for r in rows if r["dup_ok"] is not None]
    lat = [r["latency_s"] for r in rows]
    return {
        "score_accuracy": round(correct / len(scored), 3) if scored else None,
        "scored_cases": len(scored),
        "confusion_matrix": cm,
        "per_class": per_class,
        "hot_recall": per_class["hot"]["recall"],
        "field_accuracy": round(sum(checks) / len(checks), 3) if checks else None,
        "routing_accuracy": round(sum(routes) / len(routes), 3),
        "duplicate_handling": f"{sum(dups)}/{len(dups)}",
        "fallbacks": sum(r["fallback"] for r in rows),
        "avg_latency_s": round(sum(lat) / len(lat), 2),
        "avg_tokens_per_lead": round(sum(r["tokens_in"] + r["tokens_out"] for r in rows) / len(rows)),
        "cost_per_lead_usd": round(sum(r["cost_usd"] for r in rows) / len(rows), 6),
    }


def report(all_results, cases):
    lines = ["# Evaluation report (auto-generated)", "",
             f"Dataset: {len(cases)} synthetic leads - " +
             ", ".join(f"{k}: {v}" for k, v in Counter(c['category'] for c in cases).items()), ""]

    keys = ["score_accuracy", "hot_recall", "field_accuracy", "routing_accuracy", "duplicate_handling",
            "fallbacks", "avg_latency_s", "avg_tokens_per_lead", "cost_per_lead_usd"]
    lines += ["## Comparison", "", "| metric | " + " | ".join(all_results) + " |",
              "|---|" + "---|" * len(all_results)]
    for k in keys:
        lines.append(f"| {k} | " + " | ".join(str(all_results[v]["metrics"][k]) for v in all_results) + " |")

    for name, res in all_results.items():
        m = res["metrics"]
        lines += ["", f"## {name}", "", "Confusion matrix (rows = expected, columns = predicted)", "",
                  "| | hot | warm | cold |", "|---|---|---|---|"]
        for e in LABELS:
            lines.append(f"| {e} | " + " | ".join(str(m["confusion_matrix"][e][g]) for g in LABELS) + " |")
        lines += ["", "| class | precision | recall |", "|---|---|---|"]
        for label in LABELS:
            lines.append(f"| {label} | {m['per_class'][label]['precision']} | {m['per_class'][label]['recall']} |")
        wrong = [r for r in res["rows"] if (r["expected_score"] and r["got_score"] != r["expected_score"])
                 or r["expected_route"] != r["got_route"]]
        lines += ["", "Mistakes:", ""]
        lines += [f"- {r['case_id']} ({r['category']}): expected {r['expected_score']}/{r['expected_route']}, "
                  f"got {r['got_score']}/{r['got_route']} - {r['reason']}" for r in wrong] or ["- none"]
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--variants", nargs="+", default=["rules", "lite_v1", "lite_v2"])
    args = parser.parse_args()

    cases = json.loads((ROOT / "data/eval_leads.json").read_text(encoding="utf-8"))
    results_file = ROOT / "eval/results.json"
    # keep earlier runs, so a new variant can be added without re-running the others
    all_results = json.loads(results_file.read_text(encoding="utf-8")) if results_file.exists() else {}
    for name in args.variants:
        print(f"running {name} ...")
        rows = run_variant(name, cases)
        all_results[name] = {"metrics": metrics(rows), "rows": rows}
        print(json.dumps(all_results[name]["metrics"], indent=2))

    results_file.write_text(json.dumps(all_results, indent=2), encoding="utf-8")
    (ROOT / "eval/report.md").write_text(report(all_results, cases), encoding="utf-8")
    print("saved eval/results.json and eval/report.md")
    return all_results


if __name__ == "__main__":
    main()
