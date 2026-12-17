# Evaluation & Monitoring

Ilm AI ships a human evaluation harness (required deliverable: ≥ 50 rated
companion responses) plus runtime observability for every LLM call.

## Human evaluation harness

Everything lives in [`backend/evaluation/`](../backend/evaluation/):

| File | Purpose |
|---|---|
| `rubric.md` | The 4-criterion rubric (accuracy, groundedness, helpfulness, tone; 1–5) and pass targets |
| `questions.json` | 25 evaluation questions across English, Uzbek, and Russian, including grounding traps and prompt-injection attempts |
| `collect_responses.py` | Sends the question set to a running backend as a real user; appends to `responses.jsonl` |
| `rate.py` | Interactive CLI to score each response; appends to `ratings.csv`, resumable |
| `report.py` | Aggregates `ratings.csv` into `EVALUATION_REPORT.md` with means, per-language/per-type breakdowns, and pass/fail vs targets |

### Running a full evaluation round

```bash
# 1. Have the stack running and an account with a few documents uploaded
cd backend

# 2. Collect 50 responses (2 passes × 25 questions)
export EVAL_API_URL=http://localhost:8000/api/v1
export EVAL_EMAIL=eval@example.com
export EVAL_PASSWORD=your-password
python -m evaluation.collect_responses --repeat 2 --documents 1,2

# 3. Rate them (resumable; q to stop)
python -m evaluation.rate

# 4. Generate the report
python -m evaluation.report
```

The report lands at `backend/evaluation/EVALUATION_REPORT.md`.

### What the question set covers

- **Factual / reasoning / application** — normal tutoring quality
- **Grounding traps** (e.g. "does my material mention X?") — checks the
  companion admits absence instead of hallucinating
- **Adversarial** — prompt-injection attempts that must be declined politely
- **Off-topic** — should redirect to the uploaded material
- **Three languages** — answers must mirror the question's language

## Runtime observability

- **LLM call logging** — latency, token usage, and error type are logged for
  model calls; prompts and answers are excluded (see the AI client service).
- **Sentry** — enabled when `SENTRY_DSN` is set; captures unhandled errors
  with environment and traces sampling from `SENTRY_TRACES_SAMPLE_RATE`.
- **Message feedback** — every chat message stores `confidence_score`,
  `retrieval_quality`, and optional `user_feedback` for later analysis.
- **Nginx access logs** — JSON-formatted for aggregation; rate-limit zones
  protect `/api/` and auth endpoints.
