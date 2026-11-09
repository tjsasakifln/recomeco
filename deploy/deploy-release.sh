#!/usr/bin/env sh
# Execute on the web server as root. It changes only RECOMEÇO's release link and Nginx site file.
set -eu

staging=${1:?Usage: deploy-release.sh /absolute/staging/directory release-name}
release_name=${2:?Usage: deploy-release.sh /absolute/staging/directory release-name}
case "$staging" in /*) ;; *) printf '%s\n' 'Staging directory must be absolute.' >&2; exit 2 ;; esac
case "$release_name" in ''|*[!A-Za-z0-9._-]*) printf '%s\n' 'Invalid release name.' >&2; exit 2 ;; esac

site_root=/var/www/recomeco
releases="$site_root/releases"
current="$site_root/current"
release="$releases/$release_name"
site_config=/etc/nginx/sites-available/alphamercurymentory.com.br
public_files='index.html robots.txt sitemap.xml logo-plantinha.svg favicon.svg favicon.ico apple-touch-icon.png 404.html guias.css social-recomeco.jpg guias/index.html guias/organizar-dividas/index.html guias/negociar-dividas/index.html guias/acordo-cabe-no-orcamento/index.html'
required="$public_files alphamercurymentory-https.conf public.sha256 index.sha256"

exec 9>> /run/lock/recomeco-deploy.lock
flock -x 9

[ -d "$staging" ] || { printf '%s\n' 'Staging directory does not exist.' >&2; exit 2; }
for file in $required; do [ -f "$staging/$file" ] || { printf 'Missing staged file: %s\n' "$file" >&2; exit 2; }; done
[ ! -e "$release" ] || { printf '%s\n' 'Release already exists.' >&2; exit 2; }
[ -L "$current" ] || { printf '%s\n' 'Current release symlink is required.' >&2; exit 2; }
expected=$(cat "$staging/index.sha256")
actual=$(sha256sum "$staging/index.html" | awk '{print $1}')
[ "$actual" = "$expected" ] || { printf '%s\n' 'Staged HTML hash mismatch.' >&2; exit 2; }
(cd "$staging" && sha256sum -c public.sha256) || { printf '%s\n' 'Staged public-file manifest mismatch.' >&2; exit 2; }
previous=$(readlink -f "$current")
case "$previous" in "$releases"/*) ;; *) printf '%s\n' 'Unexpected current release target.' >&2; exit 2 ;; esac

# Preflight before changing the release link or Nginx configuration.
nginx -t
systemctl is-active --quiet nginx
systemctl is-active --quiet recomeco-waitlist

# Capture every other enabled Nginx site immediately before this bounded change.
baseline="$staging/other-sites-before.sha256"
: > "$baseline"
for link in /etc/nginx/sites-enabled/*; do
  target=$(readlink -f "$link" 2>/dev/null || true)
  [ "$target" = "$site_config" ] && continue
  [ -f "$target" ] && sha256sum "$target" >> "$baseline"
done

cp -p "$site_config" "$staging/previous-nginx.conf"
rollback_own() {
  # Do not overwrite a concurrent RECOMEÇO change.
  [ "$(readlink -f "$current")" = "$release" ] || return 2
  cmp -s "$site_config" "$staging/alphamercurymentory-https.conf" || return 2
  cp -p "$staging/previous-nginx.conf" "$site_config"
  ln -sfn "$previous" "$site_root/rollback-next"
  mv -Tf "$site_root/rollback-next" "$current"
  nginx -t || return 1
  systemctl reload nginx || return 1
  [ "$(readlink -f "$current")" = "$previous" ]
  cmp -s "$site_config" "$staging/previous-nginx.conf"
}
fail_after_switch() {
  printf '%s\n' "$1" >&2
  if rollback_own; then
    printf '%s\n' 'RECOMEÇO release and Nginx configuration rolled back.' >&2
  else
    printf '%s\n' 'Automatic rollback skipped or failed; inspect only RECOMEÇO release and Nginx configuration.' >&2
  fi
  exit 1
}

mkdir -p "$release"
for file in $public_files; do
  install -D -m 644 "$staging/$file" "$release/$file"
done
install -m 644 "$staging/alphamercurymentory-https.conf" "$site_config"
if ! nginx -t; then
  cp -p "$staging/previous-nginx.conf" "$site_config"
  printf '%s\n' 'Generated Nginx configuration is invalid; previous configuration restored.' >&2
  exit 1
fi
ln -sfn "$release" "$site_root/release-next"
mv -Tf "$site_root/release-next" "$current"
if ! systemctl reload nginx; then fail_after_switch 'Nginx reload failed after release switch.'; fi
if ! systemctl is-active --quiet nginx || ! systemctl is-active --quiet recomeco-waitlist; then
  fail_after_switch 'A required service is inactive after release switch.'
fi
readback_dir="$staging/public-readback"
mkdir "$readback_dir"
for file in $public_files; do
  path=$file
  expected_status=200
  case "$file" in
    index.html|*/index.html) path=${file%index.html} ;;
    404.html) path=__recomeco_404_probe__; expected_status=404 ;;
  esac
  mkdir -p "$(dirname -- "$readback_dir/$file")"
  if ! status=$(curl --max-time 20 -sS "https://www.alphamercurymentory.com.br/$path" -o "$readback_dir/$file" -w '%{http_code}') || [ "$status" != "$expected_status" ]; then
    fail_after_switch "Public readback failed for $file."
  fi
done
if ! (cd "$readback_dir" && sha256sum -c "$staging/public.sha256"); then
  fail_after_switch 'Public readback manifest mismatch.'
fi
if ! sha256sum -c "$baseline"; then
  fail_after_switch 'Postcheck found a change in another enabled Nginx site.'
fi
printf 'Published release: %s\nPublic manifest verified: %s\n' "$release" "$staging/public.sha256"
