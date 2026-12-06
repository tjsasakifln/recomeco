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
from ci_receive import INDEXNOW_FILE, MAX_PAGES, PAGE_SECTIONS, PUBLIC_FILES, is_page

ROOT = Path(__file__).resolve().parents[1]
ASSETS = {"logo-plantinha.svg", "favicon.svg", "favicon.ico", "apple-touch-icon.png", "guias.css", "social-recomeco.jpg"}
FILES = {name: ROOT / "site" / ("assets/" + name if name in ASSETS else name) for name in PUBLIC_FILES}


def _extra_pages():
    """Every index.html under the page sections, which the receiver accepts by pattern."""
    pages = {}
    for section in PAGE_SECTIONS:
        for path in sorted((ROOT / "site" / section).glob("**/index.html")):
            name = path.relative_to(ROOT / "site").as_posix()
            if name in FILES:
                continue
            if not is_page(name):
                raise SystemExit(f"Página fora do padrão aceito pelo receptor: {name}")
            pages[name] = path
    if len(pages) > MAX_PAGES:
        raise SystemExit(f"Mais de {MAX_PAGES} páginas extras")
    return pages


FILES.update(_extra_pages())
if (ROOT / "site" / INDEXNOW_FILE).is_file():
    FILES[INDEXNOW_FILE] = ROOT / "site" / INDEXNOW_FILE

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
