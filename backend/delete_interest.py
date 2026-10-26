#!/usr/bin/env python3
"""Delete one wait-list record locally after explicit administrator confirmation."""

import argparse
import sqlite3
from pathlib import Path

from waitlist import normalize_email, normalize_whatsapp


def main() -> None:
    parser = argparse.ArgumentParser()
    choice = parser.add_mutually_exclusive_group(required=True)
    choice.add_argument("--email")
    choice.add_argument("--whatsapp")
    parser.add_argument("--db", type=Path, default=Path("/var/lib/recomeco-waitlist/waitlist.sqlite3"))
    parser.add_argument("--confirm", help="Type DELETE to authorize this irreversible record deletion")
    args = parser.parse_args()
    if args.confirm != "DELETE":
        raise SystemExit("Deletion cancelled. Re-run with --confirm DELETE after checking the identifier.")
    column, value = (
        ("email_normalized", normalize_email(args.email))
        if args.email is not None
        else ("whatsapp_e164", normalize_whatsapp(args.whatsapp))
    )
    with sqlite3.connect(args.db, timeout=5) as conn:
        cursor = conn.execute(f"DELETE FROM waitlist WHERE {column} = ?", (value,))
        conn.commit()
    print(f"Deleted records: {cursor.rowcount}")


if __name__ == "__main__":
    main()
