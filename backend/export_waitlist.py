#!/usr/bin/env python3
"""Export the private wait list as CSV to stdout (intended for an SSH terminal)."""

import argparse
import csv
import sqlite3
import sys
from pathlib import Path


def safe_cell(value: str) -> str:
    value = str(value)
    if value.lstrip().startswith(("=", "+", "-", "@", "\t", "\r", "\n")):
        return "'" + value
    return value


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", type=Path, default=Path("/var/lib/recomeco-waitlist/waitlist.sqlite3"))
    args = parser.parse_args()
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["nome", "email", "whatsapp", "consentimento", "origem", "criado_em_utc"])
    with sqlite3.connect(f"file:{args.db}?mode=ro", uri=True) as conn:
        rows = conn.execute(
            "SELECT name, email_normalized, whatsapp_e164, consent_version, source, created_at "
            "FROM waitlist ORDER BY created_at, id"
        )
        for row in rows:
            writer.writerow([safe_cell(cell) for cell in row])


if __name__ == "__main__":
    main()
