#!/usr/bin/env python3
"""Build the exact frontend-only payload accepted by the trusted server receiver."""
import hashlib
import io
import json
import os
import re
import sys
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FILES = {
    "index.html": ROOT / "site/index.html",
    "robots.txt": ROOT / "site/robots.txt",
    "sitemap.xml": ROOT / "site/sitemap.xml",
    **{name: ROOT / "site/assets" / name for name in
       ("logo-plantinha.svg", "favicon.svg", "favicon.ico", "apple-touch-icon.png")},
}

def main():
    commit = os.environ["GITHUB_SHA"]
    run_id = os.environ["GITHUB_RUN_ID"]
    attempt = os.environ.get("GITHUB_RUN_ATTEMPT", "1")
    if not re.fullmatch(r"[0-9a-f]{40}", commit) or not run_id.isdecimal() or not attempt.isdecimal():
        raise SystemExit("Invalid release identity")
    content = {name: path.read_bytes() for name, path in FILES.items()}
    metadata = {"commit": commit, "runId": int(run_id), "runAttempt": int(attempt),
                "manifest": {name: hashlib.sha256(data).hexdigest() for name, data in content.items()}}
    content["release.json"] = json.dumps(metadata, sort_keys=True).encode()
    output = Path(sys.argv[1])
    with tarfile.open(output, "w", format=tarfile.USTAR_FORMAT) as archive:
        for name, data in content.items():
            entry = tarfile.TarInfo(name)
            entry.size = len(data)
            entry.mode = 0o644
            entry.mtime = 0
            archive.addfile(entry, io.BytesIO(data))
    print(f"Frontend bundle: {len(FILES)} files, {output.stat().st_size} bytes, commit {commit}")

if __name__ == "__main__":
    main()
