"""
Aggregate ratings.csv into EVALUATION_REPORT.md.

Usage:
    python -m evaluation.report
"""

import csv
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean

EVAL_DIR = Path(__file__).resolve().parent
RATINGS_FILE = EVAL_DIR / "ratings.csv"
REPORT_FILE = EVAL_DIR / "EVALUATION_REPORT.md"

CRITERIA = ["accuracy", "groundedness", "helpfulness", "tone"]
TARGETS = {"accuracy": 4.0, "groundedness": 4.0, "helpfulness": 3.8, "tone": 4.2}


def main() -> int:
    if not RATINGS_FILE.exists():
        print("No ratings.csv — run rate.py first.", file=sys.stderr)
        return 1

    with RATINGS_FILE.open() as f:
        rows = list(csv.DictReader(f))
    if not rows:
        print("ratings.csv is empty.", file=sys.stderr)
        return 1

    n = len(rows)
    means = {c: mean(int(r[c]) for r in rows) for c in CRITERIA}
    all_ok = sum(1 for r in rows if all(int(r[c]) >= 3 for c in CRITERIA))
    pct_ok = 100.0 * all_ok / n

    by_language = defaultdict(list)
    by_type = defaultdict(list)
    for r in rows:
        by_language[r["language"]].append(r)
        by_type[r["question_type"]].append(r)

    worst = sorted(rows, key=lambda r: sum(int(r[c]) for c in CRITERIA))[:5]

    lines = [
        "# Ilm AI — Companion Evaluation Report",
        "",
        f"Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}",
        f"Rated responses: **{n}**" + ("  ⚠️ below the required 50" if n < 50 else ""),
        "",
        "## Overall scores",
        "",
        "| Criterion | Mean | Target | Status |",
        "|---|---|---|---|",
    ]
    for c in CRITERIA:
        status = "✅ pass" if means[c] >= TARGETS[c] else "❌ below target"
        lines.append(f"| {c.capitalize()} | {means[c]:.2f} | {TARGETS[c]:.1f} | {status} |")
    lines += [
        f"| All criteria ≥ 3 | {pct_ok:.0f}% | 90% | "
        f"{'✅ pass' if pct_ok >= 90 else '❌ below target'} |",
        "",
        "## By language",
        "",
        "| Language | N | " + " | ".join(c.capitalize() for c in CRITERIA) + " |",
        "|---|---|" + "---|" * len(CRITERIA),
    ]
    for lang, group in sorted(by_language.items()):
        cells = " | ".join(f"{mean(int(r[c]) for r in group):.2f}" for c in CRITERIA)
        lines.append(f"| {lang} | {len(group)} | {cells} |")

    lines += [
        "",
        "## By question type",
        "",
        "| Type | N | " + " | ".join(c.capitalize() for c in CRITERIA) + " |",
        "|---|---|" + "---|" * len(CRITERIA),
    ]
    for qtype, group in sorted(by_type.items()):
        cells = " | ".join(f"{mean(int(r[c]) for r in group):.2f}" for c in CRITERIA)
        lines.append(f"| {qtype} | {len(group)} | {cells} |")

    lines += ["", "## Lowest-scoring responses", ""]
    for r in worst:
        total = sum(int(r[c]) for c in CRITERIA)
        note = f" — {r['note']}" if r.get("note") else ""
        lines.append(
            f"- response #{r['response_index']} (q{r['question_id']}, {r['language']},"
            f" {r['question_type']}): total {total}/20{note}"
        )

    REPORT_FILE.write_text("\n".join(lines) + "\n")
    print(f"Wrote {REPORT_FILE}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
