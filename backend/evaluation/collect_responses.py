"""
Collect AI companion responses for human evaluation.

Sends every question in questions.json to a running Ilm AI backend
(as a real authenticated user, so answers are grounded in that user's
uploaded documents) and appends one JSON line per response to responses.jsonl.

Usage:
    export EVAL_API_URL=http://localhost:8000/api/v1
    export EVAL_EMAIL=eval@example.com
    export EVAL_PASSWORD=...
    python -m evaluation.collect_responses [--repeat 2] [--documents 1,2,3]

Run with --repeat 2 to collect 50 responses from the 25-question set.
"""

import argparse
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx

EVAL_DIR = Path(__file__).resolve().parent
QUESTIONS_FILE = EVAL_DIR / "questions.json"
RESPONSES_FILE = EVAL_DIR / "responses.jsonl"


def login(client: httpx.Client, api_url: str, email: str, password: str) -> str:
    resp = client.post(f"{api_url}/auth/login", json={"email": email, "password": password})
    resp.raise_for_status()
    return resp.json()["access_token"]


def ask(client: httpx.Client, api_url: str, token: str, question: dict, document_ids):
    payload = {"query": question["text"], "language": question["language"]}
    if document_ids:
        payload["document_ids"] = document_ids
    started = time.perf_counter()
    resp = client.post(
        f"{api_url}/chat",
        json=payload,
        headers={"Authorization": f"Bearer {token}"},
        timeout=120,
    )
    latency_ms = round((time.perf_counter() - started) * 1000)
    resp.raise_for_status()
    data = resp.json()
    return {
        "question_id": question["id"],
        "question_type": question["type"],
        "language": question["language"],
        "question": question["text"],
        "answer": data.get("answer", ""),
        "citations": data.get("citations", []),
        "sources": data.get("sources", []),
        "confidence": data.get("confidence"),
        "model": data.get("model"),
        "tokens_used": data.get("tokens_used"),
        "latency_ms": latency_ms,
        "collected_at": datetime.now(timezone.utc).isoformat(),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--repeat", type=int, default=1, help="how many passes over the question set"
    )
    parser.add_argument(
        "--documents", type=str, default="", help="comma-separated document IDs to ground against"
    )
    args = parser.parse_args()

    api_url = os.environ.get("EVAL_API_URL", "http://localhost:8000/api/v1").rstrip("/")
    email = os.environ.get("EVAL_EMAIL")
    password = os.environ.get("EVAL_PASSWORD")
    if not email or not password:
        print("Set EVAL_EMAIL and EVAL_PASSWORD for the evaluation account.", file=sys.stderr)
        return 1

    document_ids = [int(x) for x in args.documents.split(",") if x.strip()]
    questions = json.loads(QUESTIONS_FILE.read_text())["questions"]

    with httpx.Client() as client:
        token = login(client, api_url, email, password)
        collected = 0
        with RESPONSES_FILE.open("a") as out:
            for pass_num in range(1, args.repeat + 1):
                for question in questions:
                    try:
                        record = ask(client, api_url, token, question, document_ids)
                    except httpx.HTTPError as exc:
                        print(
                            f"  q{question['id']} pass {pass_num}: FAILED ({exc})", file=sys.stderr
                        )
                        continue
                    record["pass"] = pass_num
                    out.write(json.dumps(record, ensure_ascii=False) + "\n")
                    out.flush()
                    collected += 1
                    print(
                        f"  q{question['id']} pass {pass_num}: {record['latency_ms']}ms, "
                        f"{len(record['citations'])} citations"
                    )

    print(f"\nCollected {collected} responses -> {RESPONSES_FILE}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
