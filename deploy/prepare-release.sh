#!/usr/bin/env sh
# Assemble a release staging directory. Run from the repository root on a POSIX host.
set -eu

release_dir=${1:?Usage: deploy/prepare-release.sh /absolute/staging/directory}
repo_root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)

case "$release_dir" in
  /*) ;;
  *) printf '%s\n' 'The staging directory must be absolute.' >&2; exit 2 ;;
esac
[ ! -e "$release_dir" ] || { printf '%s\n' 'Staging directory already exists.' >&2; exit 2; }

mkdir -p "$release_dir"
python3 - "$repo_root/deploy" "$release_dir" <<'PY'
import hashlib
import sys
from pathlib import Path

sys.path.insert(0, sys.argv[1])
from build_ci_bundle import FILES

release = Path(sys.argv[2])
manifest = {}
for name, source in FILES.items():
    target = release / name
    target.parent.mkdir(mode=0o755, parents=True, exist_ok=True)
    data = source.read_bytes()
    target.write_bytes(data)
    target.chmod(0o644)
    manifest[name] = hashlib.sha256(data).hexdigest()
(release / "public.sha256").write_text("".join(f"{sha}  {name}\n" for name, sha in manifest.items()))
PY
python3 "$repo_root/deploy/build-nginx.py" --html "$release_dir/index.html" --output "$release_dir/alphamercurymentory-https.conf"
awk '$2 == "index.html" {print $1}' "$release_dir/public.sha256" > "$release_dir/index.sha256"
cp "$repo_root/deploy/deploy-release.sh" "$release_dir/deploy-release.sh"
chmod 700 "$release_dir/deploy-release.sh"
printf 'Prepared staging: %s\n' "$release_dir"
