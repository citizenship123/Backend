"""
Interactive CLI for rating collected companion responses against the rubric.

Reads responses.jsonl, shows each unrated response, asks for four 1-5 scores
(accuracy, groundedness, helpfulness, tone) and an optional note, and appends
to ratings.csv. Safe to interrupt and resume — already-rated rows are skipped.

Usage:
    python -m evaluation.rate
"""

import csv
import json
import sys
import textwrap
from pathlib import Path

EVAL_DIR = Path(__file__).resolve().parent
RESPONSES_FILE = EVAL_DIR / "responses.jsonl"
RATINGS_FILE = EVAL_DIR / "ratings.csv"

FIELDS = [
    "response_index",
    "question_id",
    "pass",
    "language",
    "question_type",
    "accuracy",
    "groundedness",
    "helpfulness",
    "tone",
    "note",
]
CRITERIA = ["accuracy", "groundedness", "helpfulness", "tone"]


def load_rated_indexes() -> set:
    if not RATINGS_FILE.exists():
        return set()
    with RATINGS_FILE.open() as f:
        return {int(row["response_index"]) for row in csv.DictReader(f)}


def ask_score(criterion: str) -> int:
    while True:
        raw = input(f"  {criterion} [1-5]: ").strip()
        if raw in {"1", "2", "3", "4", "5"}:
            return int(raw)
        if raw in {"q", "quit"}:
            raise KeyboardInterrupt
        print("  enter 1-5 (or q to stop)")


def main() -> int:
    if not RESPONSES_FILE.exists():
        print("No responses.jsonl — run collect_responses.py first.", file=sys.stderr)
        return 1

    responses = [json.loads(line) for line in RESPONSES_FILE.open() if line.strip()]
    rated = load_rated_indexes()
    pending = [(i, r) for i, r in enumerate(responses) if i not in rated]
    print(f"{len(responses)} responses, {len(rated)} already rated, {len(pending)} to go.\n")

    write_header = not RATINGS_FILE.exists()
    with RATINGS_FILE.open("a", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        if write_header:
            writer.writeheader()

        try:
            for index, resp in pending:
                print("=" * 78)
                print(
                    f"[{index}] q{resp['question_id']} ({resp['language']}, {resp['question_type']})"
                )
                print(f"Q: {resp['question']}\n")
                print(textwrap.fill(resp["answer"], width=78))
                citations = resp.get("citations") or []
                print(f"\nCitations: {len(citations)}")
                for c in citations[:5]:
                    title = c.get("document_title") or c.get("title") or "?"
                    print(f"  - {title} (page {c.get('page', '?')})")
                print()
                row = {
                    "response_index": index,
                    "question_id": resp["question_id"],
                    "pass": resp.get("pass", 1),
                    "language": resp["language"],
                    "question_type": resp["question_type"],
                    "note": "",
                }
                for criterion in CRITERIA:
                    row[criterion] = ask_score(criterion)
                row["note"] = input("  note (optional): ").strip()
                writer.writerow(row)
                f.flush()
        except KeyboardInterrupt:
            print("\nStopped — progress saved.")

    print(f"\nRatings saved to {RATINGS_FILE}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
