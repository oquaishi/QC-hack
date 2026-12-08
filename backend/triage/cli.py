"""Setup and inspect evidence: python -m triage.cli migrate|seed|check|search."""

import argparse
import json
from pathlib import Path
import re

import psycopg

from config import settings
from triage.store import Store, SCHEMA_VERSION, SEARCH_VERSION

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
    parser.add_argument("command", choices=["migrate", "seed", "check", "search"])
    parser.add_argument("--query", help="Incident wording for search (maximum 8201 characters)")
    parser.add_argument("--input-file", type=Path, help="JSON object with title and description")
    args = parser.parse_args()
    if not settings.triage_database_url:
        parser.exit(1, "Set TRIAGE_DATABASE_URL to a PostgreSQL database.\n")
    store = Store(settings.triage_database_url)
    try:
        if args.command == "migrate":
            store.migrate()
            print(f"Triage schema version {SCHEMA_VERSION} ready.")
        elif args.command == "seed":
            store.seed(load_runbooks())
            print("Seeded 6 documents / 6 sections by stable ID.")
        elif args.command == "search":
            if (args.query is None) == (args.input_file is None):
                parser.error("search requires exactly one of --query or --input-file")
            if args.input_file:
                from schemas import TriageRequest
                incident = TriageRequest.model_validate_json(args.input_file.read_text(encoding="utf-8"))
                query = f"{incident.title} {incident.description}"
            else:
                query = args.query
            print(json.dumps({"search_version": SEARCH_VERSION,
                              "results": [r.model_dump() for r in store.search(query)]}, indent=2))
        elif not store.readiness():
            parser.exit(1, "Triage is not ready; migrate and seed first.\n")
        else:
            print(f"Triage database ready; configured provider mode={settings.triage_provider} (not a live-model check).")
    except psycopg.Error:
        parser.exit(1, "Triage database operation failed; verify connection and migration state.\n")
    except (ValueError, OSError) as exc:
        parser.exit(1, f"Invalid search input: {exc}\n")


if __name__ == "__main__":
    main()
