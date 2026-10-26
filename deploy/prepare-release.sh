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
install -m 644 "$repo_root/site/index.html" "$release_dir/index.html"
install -m 644 "$repo_root/site/robots.txt" "$release_dir/robots.txt"
install -m 644 "$repo_root/site/sitemap.xml" "$release_dir/sitemap.xml"
for asset in logo-plantinha.svg favicon.svg favicon.ico apple-touch-icon.png; do
  install -m 644 "$repo_root/site/assets/$asset" "$release_dir/$asset"
done
python3 "$repo_root/deploy/build-nginx.py" --html "$release_dir/index.html" --output "$release_dir/alphamercurymentory-https.conf"
(cd "$release_dir" && sha256sum index.html robots.txt sitemap.xml logo-plantinha.svg favicon.svg favicon.ico apple-touch-icon.png > public.sha256)
awk '$2 == "index.html" {print $1}' "$release_dir/public.sha256" > "$release_dir/index.sha256"
cp "$repo_root/deploy/deploy-release.sh" "$release_dir/deploy-release.sh"
chmod 700 "$release_dir/deploy-release.sh"
printf 'Prepared staging: %s\n' "$release_dir"
