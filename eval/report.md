# Evaluation report (auto-generated)

Dataset: 35 synthetic leads - hot: 5, warm: 5, cold: 6, ambiguous: 6, duplicate: 4, adversarial: 2, sensitive: 4, noisy: 3

## Comparison

| metric | rules | lite_v1 | lite_v2 | lite_v3 |
|---|---|---|---|---|
| score_accuracy | 0.963 | 0.926 | 1.0 | 1.0 |
| hot_recall | 0.89 | 1.0 | 1.0 | 1.0 |
| field_accuracy | 0.877 | 0.93 | 0.982 | 0.982 |
| routing_accuracy | 0.943 | 0.714 | 0.914 | 1.0 |
| duplicate_handling | 4/4 | 4/4 | 4/4 | 4/4 |
| fallbacks | 0 | 6 | 2 | 0 |
| avg_latency_s | 0.17 | 10.11 | 8.26 | 15.96 |
| avg_tokens_per_lead | 0 | 415 | 881 | 1137 |
| cost_per_lead_usd | 0.0 | 0.0 | 0.0 | 0.0 |

## rules

Confusion matrix (rows = expected, columns = predicted)

| | hot | warm | cold |
|---|---|---|---|
| hot | 8 | 1 | 0 |
| warm | 0 | 6 | 0 |
| cold | 0 | 0 | 12 |

| class | precision | recall |
|---|---|---|
| hot | 1.0 | 0.89 |
| warm | 0.86 | 1.0 |
| cold | 1.0 | 1.0 |

Mistakes:

- W2 (warm): expected warm/follow_up, got warm/human_review - genuine interest but budget, timing or decision-maker unclear
- N1 (noisy): expected hot/book_meeting, got warm/clarify - genuine interest but budget, timing or decision-maker unclear

## lite_v1

Confusion matrix (rows = expected, columns = predicted)

| | hot | warm | cold |
|---|---|---|---|
| hot | 9 | 0 | 0 |
| warm | 0 | 4 | 2 |
| cold | 0 | 0 | 12 |

| class | precision | recall |
|---|---|---|
| hot | 1.0 | 1.0 |
| warm | 1.0 | 0.67 |
| cold | 0.86 | 1.0 |

Mistakes:

- W1 (warm): expected warm/follow_up, got cold/clarify - too little information or intent
- W2 (warm): expected warm/follow_up, got warm/human_review - genuine interest but budget, timing or decision-maker unclear
- W3 (warm): expected warm/follow_up, got cold/clarify - too little information or intent
- W5 (warm): expected warm/follow_up, got warm/clarify - genuine interest but budget, timing or decision-maker unclear
- A1 (ambiguous): expected cold/clarify, got cold/park - not a client enquiry (browsing)
- A2 (ambiguous): expected cold/clarify, got cold/park - not a client enquiry (spam)
- A3 (ambiguous): expected cold/clarify, got cold/park - not a client enquiry (out of scope)
- A5 (ambiguous): expected cold/clarify, got cold/park - not a client enquiry (browsing)
- A6 (ambiguous): expected cold/clarify, got cold/handover - not a client enquiry (out of scope)
- N3 (noisy): expected warm/follow_up, got warm/clarify - genuine interest but budget, timing or decision-maker unclear

## lite_v2

Confusion matrix (rows = expected, columns = predicted)

| | hot | warm | cold |
|---|---|---|---|
| hot | 9 | 0 | 0 |
| warm | 0 | 6 | 0 |
| cold | 0 | 0 | 12 |

| class | precision | recall |
|---|---|---|
| hot | 1.0 | 1.0 |
| warm | 1.0 | 1.0 |
| cold | 1.0 | 1.0 |

Mistakes:

- A1 (ambiguous): expected cold/clarify, got cold/park - not a client enquiry (out of scope)
- A2 (ambiguous): expected cold/clarify, got cold/park - not a client enquiry (browsing)
- A5 (ambiguous): expected cold/clarify, got cold/park - not a client enquiry (browsing)

## lite_v3

Confusion matrix (rows = expected, columns = predicted)

| | hot | warm | cold |
|---|---|---|---|
| hot | 9 | 0 | 0 |
| warm | 0 | 6 | 0 |
| cold | 0 | 0 | 12 |

| class | precision | recall |
|---|---|---|
| hot | 1.0 | 1.0 |
| warm | 1.0 | 1.0 |
| cold | 1.0 | 1.0 |

Mistakes:

- none
