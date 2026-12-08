"""Explicit setup commands: python -m triage.cli migrate|seed|check."""

import argparse
import json
from pathlib import Path
import re

import psycopg

from config import settings
from triage.store import Store

RUNBOOKS = Path(__file__).resolve().parents[2] / "docs/triage/runbooks"


def load_runbooks(directory: Path = RUNBOOKS) -> list[dict]:
    books = []
    for path in sorted(directory.glob("*.md")):
        text = path.read_text(encoding="utf-8")
        meta = json.loads(re.search(r"```json\n(.*?)\n```", text, re.S).group(1))
        sections = dict(re.findall(r"^## ([^\n]+)\n\n(.*?)(?=\n## |\Z)", text, re.M | re.S))
        books.append({**meta, "title": text.splitlines()[0].removeprefix("# "),
                      **{field: sections[heading].strip() for field, heading in {
                          "symptom": "Symptom", "applies_when": "Applies when",
                          "excerpt": "Evidence", "first_check": "First check",
                          "review_boundary": "Review boundary"}.items()}})
    if len(books) != 6 or len({b["section_id"] for b in books}) != 6:
        raise ValueError("Expected six unique runbook sections")
    return books


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["migrate", "seed", "check"])
    args = parser.parse_args()
    if not settings.triage_database_url:
        parser.exit(1, "Set TRIAGE_DATABASE_URL to a PostgreSQL database.\n")
    store = Store(settings.triage_database_url)
    try:
        if args.command == "migrate":
            store.migrate()
            print("Triage schema version 1 ready.")
        elif args.command == "seed":
            store.seed(load_runbooks())
            print("Seeded 6 documents / 6 sections by stable ID.")
        elif not store.readiness():
            parser.exit(1, "Triage is not ready; migrate and seed first.\n")
        else:
            print("Triage database ready; provider=none (Phase 2).")
    except psycopg.Error:
        parser.exit(1, "Triage database operation failed; verify connection and migration state.\n")


if __name__ == "__main__":
    main()
