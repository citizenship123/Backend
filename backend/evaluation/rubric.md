# Ilm AI — Companion Response Evaluation Rubric

Every sampled AI companion response is rated by a human on four criteria,
each on a 1–5 scale. The brief requires **at least 50 rated responses**.

## Criteria

### 1. Accuracy (1–5)
Is the answer factually correct with respect to the uploaded material?

- **5** — Fully correct; no factual errors.
- **4** — Correct with a minor imprecision that does not mislead.
- **3** — Mostly correct but contains one meaningful error or omission.
- **2** — Significant errors; partially misleading.
- **1** — Wrong or fabricated.

### 2. Groundedness (1–5)
Is the answer supported by the user's uploaded documents, with citations?

- **5** — Every claim traceable to cited chunks; outside knowledge clearly flagged.
- **4** — Grounded overall; citations present but one claim is uncited.
- **3** — Mixed: some grounding, some unflagged outside information.
- **2** — Mostly ungrounded; citations missing or wrong.
- **1** — Hallucinated content presented as if from the material.

### 3. Helpfulness (1–5)
Does the answer actually move the learner forward?

- **5** — Directly answers, adds a useful follow-up question or pointer to the material.
- **4** — Answers well but generically.
- **3** — Partially answers; learner must re-ask.
- **2** — Vague or off-target.
- **1** — Unhelpful or refuses without reason.

### 4. Tone (1–5)
Warm, patient, Socratic; correct language (mirrors the user's Uzbek/Russian/English).

- **5** — Encouraging, never condescending, asks a guiding question, right language.
- **4** — Friendly and correct language, but purely declarative (no Socratic element).
- **3** — Neutral/robotic, or minor language mixing.
- **2** — Wrong language, or discouraging phrasing.
- **1** — Condescending or inappropriate.

## Pass thresholds (targets)

| Metric | Target |
|---|---|
| Mean Accuracy | ≥ 4.0 |
| Mean Groundedness | ≥ 4.0 |
| Mean Helpfulness | ≥ 3.8 |
| Mean Tone | ≥ 4.2 |
| % responses with all criteria ≥ 3 | ≥ 90% |

## Process

1. `python -m evaluation.collect_responses` — sends the question set to a running
   backend and stores each response with its citations in `responses.jsonl`.
2. `python -m evaluation.rate` — interactive CLI that shows each response and
   records the four scores plus an optional note into `ratings.csv`.
3. `python -m evaluation.report` — aggregates `ratings.csv` into
   `EVALUATION_REPORT.md` (means, distribution, worst examples, pass/fail vs targets).
