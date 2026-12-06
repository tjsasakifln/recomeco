#!/usr/bin/env python3
"""Restricted GitHub Actions receiver for the RECOMECO public frontend.

Install a reviewed copy as ``/usr/local/sbin/recomeco-ci-receive`` owned by
root.  The SSH key must be restricted to that installed copy; this file is not
meant to be executed from a checkout during a deployment.
"""
from __future__ import annotations

import base64
import hashlib
import io
import json
import os
import re
import shutil
import signal
import ssl
import subprocess
import sys
import tarfile
import tempfile
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO, Callable, Mapping

try:  # Production is Linux; the fallback keeps the isolated test suite portable.
    import fcntl
except ImportError:  # pragma: no cover - exercised on Windows only
    fcntl = None


LEGACY_PUBLIC_FILES = (
    "index.html",
    "robots.txt",
    "sitemap.xml",
    "logo-plantinha.svg",
    "favicon.svg",
    "favicon.ico",
    "apple-touch-icon.png",
)
GUIDE_FILES = (
    "guias/index.html",
    "guias/organizar-dividas/index.html",
    "guias/negociar-dividas/index.html",
    "guias/acordo-cabe-no-orcamento/index.html",
)
PUBLIC_FILES = (*LEGACY_PUBLIC_FILES, *GUIDE_FILES, "404.html", "guias.css", "social-recomeco.jpg")
ARCHIVE_FILES = frozenset((*PUBLIC_FILES, "release.json"))
ARCHIVE_LAYOUTS = (frozenset((*LEGACY_PUBLIC_FILES, "release.json")), ARCHIVE_FILES)
# Extra static pages beyond the fixed set: one section and, optionally, one
# lowercase slug, always ending in index.html. The pattern is anchored and has
# no dots, double slashes or backslashes, so it cannot escape the release.
# The slug length keeps every name inside the 100-byte USTAR name field.
PAGE_SECTIONS = ("guias", "autor", "sobre")
PAGE_RE = re.compile(r"(?:" + "|".join(PAGE_SECTIONS) + r")/(?:[a-z0-9]+(?:-[a-z0-9]+)*/)?index\.html\Z")
MAX_SLUG = 80
# IndexNow key file (https://www.indexnow.org/documentation): optional, served
# from the site root so the key covers every URL of the host. Its name and
# content are the key itself; the key is public by design.
INDEXNOW_KEY = "7e712633e84836e5a236ea19e2b5147b"
INDEXNOW_FILE = INDEXNOW_KEY + ".txt"
MAX_PAGES = 300
MAX_PAGE_SIZE = 128 * 1024
MAX_ARCHIVE = 12 * 1024 * 1024
MAX_TOTAL = 12 * 1024 * 1024
MAX_FILE = {
    "index.html": 2 * 1024 * 1024,
    "robots.txt": 32 * 1024,
    "sitemap.xml": 64 * 1024,
    "logo-plantinha.svg": 128 * 1024,
    "favicon.svg": 128 * 1024,
    "favicon.ico": 512 * 1024,
    "apple-touch-icon.png": 1024 * 1024,
    **{name: 64 * 1024 for name in GUIDE_FILES},
    "404.html": 32 * 1024,
    "guias.css": 64 * 1024,
    "social-recomeco.jpg": 512 * 1024,
    "release.json": 64 * 1024,
    INDEXNOW_FILE: 128,
}


def is_page(name: str) -> bool:
    """True for a fixed guide or an extra page accepted by pattern."""
    if name in GUIDE_FILES:
        return True
    if not PAGE_RE.fullmatch(name):
        return False
    parts = name.split("/")
    return len(parts) == 2 or len(parts[1]) <= MAX_SLUG


def is_allowed(name: str) -> bool:
    return name in ARCHIVE_FILES or name == INDEXNOW_FILE or is_page(name)


def max_size(name: str) -> int:
    return MAX_FILE.get(name, MAX_PAGE_SIZE)


def valid_layout(names: frozenset[str]) -> bool:
    """The legacy layout, or every fixed file plus at most MAX_PAGES extra pages
    and, optionally, the IndexNow key file."""
    if names == ARCHIVE_LAYOUTS[0]:
        return True
    extra = names - ARCHIVE_FILES - {INDEXNOW_FILE}
    return ARCHIVE_FILES <= names and len(extra) <= MAX_PAGES and all(is_page(name) for name in extra)


COMMIT_RE = re.compile(r"[0-9a-f]{40}\Z")
SCRIPT_RE = re.compile(r"<script\b([^>]*)>(.*?)</script>", re.I | re.S)


class DeploymentError(RuntimeError):
    """Expected, safely reportable deployment failure."""


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise DeploymentError("duplicate JSON key")
        result[key] = value
    return result


def _tar_octal(field: bytes, label: str) -> int:
    """Parse a traditional USTAR octal field, rejecting GNU base-256."""
    value = field.strip(b" \0")
    if not value or any(byte < ord("0") or byte > ord("7") for byte in value):
        raise DeploymentError(f"archive has an invalid {label}")
    return int(value, 8)


def _scan_ustar(raw: bytes) -> None:
    """Validate the archive structure before tarfile interprets any metadata."""
    block = 512
    if not raw or len(raw) % block:
        raise DeploymentError("archive is not block-aligned USTAR")
    offset = 0
    names: set[str] = set()
    total = 0
    ended = False
    while offset + block <= len(raw):
        header = raw[offset : offset + block]
        if header == b"\0" * block:
            if raw[offset + block : offset + 2 * block] != b"\0" * block:
                raise DeploymentError("archive has an invalid end marker")
            if any(raw[offset + 2 * block :]):
                raise DeploymentError("archive has trailing data")
            ended = True
            break
        if header[257:263] != b"ustar\0" or header[263:265] != b"00":
            raise DeploymentError("archive must use uncompressed USTAR format")
        if any(header[345:500]):
            raise DeploymentError("archive path prefixes are not allowed")
        if any(header[157:257]):
            raise DeploymentError("archive link targets are not allowed")
        checksum = _tar_octal(header[148:156], "checksum")
        calculated = sum(header[:148]) + (8 * ord(" ")) + sum(header[156:])
        if checksum != calculated:
            raise DeploymentError("archive header checksum mismatch")
        name_field = header[:100]
        name_bytes, separator, padding = name_field.partition(b"\0")
        if not separator or any(padding):
            raise DeploymentError("archive filename is not canonical USTAR")
        try:
            name = name_bytes.decode("ascii")
        except UnicodeDecodeError as exc:
            raise DeploymentError("archive filename is not ASCII") from exc
        # This is an exact allowlist, including each literal nested path.
        if not is_allowed(name):
            raise DeploymentError("archive contains an unexpected path")
        if name in names:
            raise DeploymentError("archive contains a duplicate file")
        if header[156:157] not in (b"0", b"\0"):
            raise DeploymentError("archive contains a non-regular file")
        size = _tar_octal(header[124:136], "size")
        if size > max_size(name):
            raise DeploymentError(f"{name} exceeds its size limit")
        total += size
        if total > MAX_TOTAL:
            raise DeploymentError("unpacked payload exceeds 12 MiB")
        data_start = offset + block
        data_end = data_start + size
        padded_end = data_start + ((size + block - 1) // block) * block
        if data_end > len(raw) or padded_end > len(raw):
            raise DeploymentError("archive member extends beyond input")
        if any(raw[data_end:padded_end]):
            raise DeploymentError("archive member padding is not zeroed")
        names.add(name)
        offset = padded_end
    if not ended:
        raise DeploymentError("archive is missing its end marker")
    if not valid_layout(frozenset(names)):
        raise DeploymentError("archive is missing required files")


@dataclass(frozen=True)
class Bundle:
    files: Mapping[str, bytes]
    commit: str
    run_id: str
    run_attempt: str
    manifest: Mapping[str, str]

    @property
    def release_name(self) -> str:
        return f"ci-{self.commit}-{self.run_id}-{self.run_attempt}"


def read_bundle(stream: BinaryIO) -> Bundle:
    raw = stream.read(MAX_ARCHIVE + 1)
    if len(raw) > MAX_ARCHIVE:
        raise DeploymentError("archive exceeds 12 MiB")
    _scan_ustar(raw)
    files: dict[str, bytes] = {}
    total = 0
    try:
        with tarfile.open(fileobj=io.BytesIO(raw), mode="r:") as archive:
            if archive.pax_headers:
                raise DeploymentError("global PAX headers are not allowed")
            for member in archive:
                name = member.name
                if not is_allowed(name):
                    raise DeploymentError("archive contains an unexpected path")
                if name in files:
                    raise DeploymentError("archive contains a duplicate file")
                if not member.isreg() or member.issym() or member.islnk() or member.pax_headers:
                    raise DeploymentError("archive contains a non-regular file")
                if member.size < 0 or member.size > max_size(name):
                    raise DeploymentError(f"{name} exceeds its size limit")
                total += member.size
                if total > MAX_TOTAL:
                    raise DeploymentError("unpacked payload exceeds 12 MiB")
                source = archive.extractfile(member)
                if source is None:
                    raise DeploymentError("archive member cannot be read")
                content = source.read(member.size + 1)
                if len(content) != member.size:
                    raise DeploymentError("archive member size mismatch")
                files[name] = content
    except (tarfile.TarError, EOFError, OSError) as exc:
        raise DeploymentError("invalid tar archive") from exc
    if not valid_layout(frozenset(files)):
        raise DeploymentError("archive is missing required files")
    if INDEXNOW_FILE in files and files[INDEXNOW_FILE] != INDEXNOW_KEY.encode():
        raise DeploymentError("IndexNow key file must contain only the key")
    try:
        metadata = json.loads(files.pop("release.json"), object_pairs_hook=_unique_object)
    except (UnicodeDecodeError, json.JSONDecodeError, TypeError) as exc:
        raise DeploymentError("release.json is invalid") from exc
    if not isinstance(metadata, dict) or set(metadata) != {"commit", "runId", "runAttempt", "manifest"}:
        raise DeploymentError("release.json has unexpected fields")
    commit, run_id, attempt = metadata["commit"], metadata["runId"], metadata["runAttempt"]
    manifest = metadata["manifest"]
    if not isinstance(commit, str) or not COMMIT_RE.fullmatch(commit):
        raise DeploymentError("commit must be a lowercase 40-hex SHA")
    if isinstance(run_id, bool) or not isinstance(run_id, int) or not 0 < run_id < 10**20:
        raise DeploymentError("runId must be a positive integer")
    if isinstance(attempt, bool) or not isinstance(attempt, int) or not 0 < attempt < 10**20:
        raise DeploymentError("runAttempt must be a positive integer")
    if not isinstance(manifest, dict) or set(manifest) != set(files):
        raise DeploymentError("manifest must contain exactly the public files")
    for name in files:
        digest = manifest[name]
        if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest):
            raise DeploymentError("manifest contains an invalid SHA-256")
        if sha256(files[name]) != digest:
            raise DeploymentError(f"manifest mismatch for {name}")
    return Bundle(files, commit, str(run_id), str(attempt), manifest)


@dataclass(frozen=True)
class Paths:
    releases: Path = Path("/var/www/recomeco/releases")
    current: Path = Path("/var/www/recomeco/current")
    site_config: Path = Path("/etc/nginx/sites-available/alphamercurymentory.com.br")
    enabled_sites: Path = Path("/etc/nginx/sites-enabled")
    template: Path = Path("/etc/recomeco-deploy/nginx.template")
    state: Path = Path("/var/lib/recomeco-deploy")
    lock: Path = Path("/run/lock/recomeco-deploy.lock")


@dataclass(frozen=True)
class Response:
    status: int
    headers: Mapping[str, str]
    body: bytes


def run_command(argv: list[str]) -> None:
    subprocess.run(
        argv,
        check=True,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=60,
    )


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def fetch(url: str, method: str = "GET", body: bytes | None = None, headers=None) -> Response:
    opener = urllib.request.build_opener(NoRedirect(), urllib.request.HTTPSHandler(context=ssl.create_default_context()))
    request = urllib.request.Request(url, data=body, method=method, headers=headers or {})
    try:
        with opener.open(request, timeout=20) as response:
            return Response(response.status, dict(response.headers.items()), response.read(MAX_FILE["index.html"] + 1))
    except urllib.error.HTTPError as exc:
        return Response(exc.code, dict(exc.headers.items()), exc.read(64 * 1024))


class Deployer:
    base_url = "https://www.alphamercurymentory.com.br"

    def __init__(
        self,
        paths: Paths = Paths(),
        runner: Callable[[list[str]], None] = run_command,
        http: Callable[..., Response] = fetch,
    ) -> None:
        self.paths, self.runner, self.http = paths, runner, http

    def _command(self, *argv: str) -> None:
        try:
            self.runner(list(argv))
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired, OSError) as exc:
            raise DeploymentError(f"command failed: {argv[0]}") from exc

    def _health(self) -> None:
        response = self._request("http://127.0.0.1:18769/healthz")
        if response.status != 200:
            raise DeploymentError("wait-list health check failed")

    def _request(self, url: str, **kwargs) -> Response:
        try:
            return self.http(url, **kwargs)
        except (OSError, urllib.error.URLError) as exc:
            raise DeploymentError("HTTP validation request failed") from exc

    def _other_sites(self) -> dict[str, str]:
        result = {}
        own = self.paths.site_config.resolve()
        for entry in sorted(self.paths.enabled_sites.iterdir()):
            try:
                target = entry.resolve(strict=True)
            except (FileNotFoundError, OSError):
                continue
            if target == own or not target.is_file():
                continue
            result[entry.name] = f"{target}:{sha256(target.read_bytes())}"
        return result

    def _generate_config(self, html: bytes) -> bytes:
        csp = self._content_security_policy(html)
        try:
            template = self.paths.template.read_text(encoding="utf-8")
        except OSError as exc:
            raise DeploymentError("trusted Nginx template cannot be read") from exc
        marker = "    # CSP_HEADER"
        if template.count(marker) != 1:
            raise DeploymentError("trusted Nginx template has an invalid CSP marker")
        return template.replace(marker, f'    add_header Content-Security-Policy "{csp}" always;').encode()

    @staticmethod
    def _content_security_policy(html: bytes) -> str:
        try:
            text = html.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise DeploymentError("HTML must be UTF-8") from exc
        script_tags = SCRIPT_RE.findall(text)
        if any(re.search(r"\bsrc\s*=", attributes, re.I) for attributes, _body in script_tags):
            raise DeploymentError("external script sources are not allowed")
        scripts = [body for _attributes, body in script_tags]
        if len(scripts) != 3:
            raise DeploymentError("HTML must contain exactly three inline scripts")
        hashes = ["'sha256-" + base64.b64encode(hashlib.sha256(s.encode()).digest()).decode() + "'" for s in scripts]
        return "default-src 'self'; script-src " + " ".join(hashes) + "; script-src-attr 'none'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; font-src 'self' data:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'"

    @staticmethod
    def _write_atomic(path: Path, content: bytes, mode: int = 0o644) -> None:
        fd, temporary = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
        try:
            os.fchmod(fd, mode)
            with os.fdopen(fd, "wb") as output:
                output.write(content)
                output.flush()
                os.fsync(output.fileno())
            os.replace(temporary, path)
        except BaseException:
            try:
                os.unlink(temporary)
            except FileNotFoundError:
                pass
            raise

    def _public_readback(self, manifest: Mapping[str, str], expected_csp: str) -> None:
        for name, digest in manifest.items():
            path = "/" + name.removesuffix("index.html") if name == "index.html" or is_page(name) else "/" + name
            status = 200
            if name == "404.html":
                path, status = "/__recomeco_404_probe__", 404
            url = self.base_url + path
            response = self._request(url)
            if response.status != status or sha256(response.body) != digest:
                raise DeploymentError(f"public readback failed for {name}")
            if name.endswith(".html"):
                lowered = {key.lower(): value for key, value in response.headers.items()}
                for required in ("content-security-policy", "strict-transport-security", "x-content-type-options", "referrer-policy"):
                    if not lowered.get(required):
                        raise DeploymentError(f"missing public header: {required}")
                if lowered["content-security-policy"].strip() != expected_csp:
                    raise DeploymentError("published CSP does not match the HTML")
                if lowered.get("content-type", "").split(";", 1)[0].strip().lower() != "text/html":
                    raise DeploymentError(f"unexpected public content type for {name}")
        if "404.html" in manifest:
            for name in ("index.html", *sorted(n for n in manifest if is_page(n))):
                alias = self._request(f"{self.base_url}/{name}?ref=readback")
                expected = f"{self.base_url}/{name.removesuffix('index.html')}?ref=readback"
                location = next((value for key, value in alias.headers.items() if key.lower() == "location"), "")
                if alias.status != 308 or location != expected:
                    raise DeploymentError(f"canonical HTML redirect failed for {name}")
        redirects = (
            "http://alphamercurymentory.com.br/",
            "http://www.alphamercurymentory.com.br/",
            "https://alphamercurymentory.com.br/",
        )
        for url in redirects:
            response = self._request(url)
            location = next((value for key, value in response.headers.items() if key.lower() == "location"), "")
            if response.status != 308 or not location.startswith(self.base_url + "/"):
                raise DeploymentError("canonical redirect check failed")
        if self._request(self.base_url + "/api/waitlist").status not in (403, 405):
            raise DeploymentError("public API method guard failed")
        invalid = self._request(
            self.base_url + "/api/waitlist",
            method="POST",
            body=b"{}",
            headers={"Content-Type": "application/json", "Origin": "https://example.invalid"},
        )
        if invalid.status != 403:
            raise DeploymentError("public API origin guard failed")

    def _public_readback_retry(self, manifest: Mapping[str, str], expected_csp: str) -> None:
        failure: DeploymentError | None = None
        for attempt in range(3):
            try:
                self._public_readback(manifest, expected_csp)
                return
            except DeploymentError as exc:
                failure = exc
                if attempt < 2:
                    time.sleep(0.5)
        assert failure is not None
        raise failure

    def _rollback(self, previous: Path, previous_config: bytes, previous_hash: str, release: Path, proposed_hash: str) -> None:
        current_target = self.paths.current.resolve(strict=True)
        config_hash = sha256(self.paths.site_config.read_bytes())
        if current_target not in (previous, release) or config_hash not in (sha256(previous_config), proposed_hash):
            raise DeploymentError("rollback refused because deployment state changed concurrently")
        if config_hash == proposed_hash:
            self._write_atomic(self.paths.site_config, previous_config)
        if current_target == release:
            replacement = self.paths.current.parent / ".rollback-next"
            try:
                replacement.unlink()
            except FileNotFoundError:
                pass
            replacement.symlink_to(previous)
            os.replace(replacement, self.paths.current)
        self._command("nginx", "-t")
        self._command("systemctl", "reload", "nginx")
        self._command("systemctl", "is-active", "--quiet", "nginx")
        self._command("systemctl", "is-active", "--quiet", "recomeco-waitlist")
        self._health()
        response = self._request(self.base_url + "/")
        if response.status != 200 or sha256(response.body) != previous_hash:
            raise DeploymentError("rollback public readback failed")

    def deploy(self, bundle: Bundle) -> dict[str, object]:
        paths = self.paths
        paths.state.mkdir(mode=0o700, parents=True, exist_ok=True)
        paths.state.chmod(0o700)
        paths.lock.parent.mkdir(mode=0o755, parents=True, exist_ok=True)
        with paths.lock.open("a+b") as lock:
            if fcntl is not None:
                fcntl.flock(lock, fcntl.LOCK_EX)
                return self._deploy_locked(bundle)
            # The receiver is never installed on Windows.  This branch exists
            # only so its filesystem tests can run in the developer checkout.
            import msvcrt  # type: ignore

            if lock.seek(0, os.SEEK_END) == 0:
                lock.write(b"0")
                lock.flush()
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_LOCK, 1)
            try:
                return self._deploy_locked(bundle)
            finally:
                lock.seek(0)
                msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)

    def _deploy_locked(self, bundle: Bundle) -> dict[str, object]:
        p = self.paths
        if not p.current.is_symlink():
            raise DeploymentError("current release is not a symlink")
        previous = p.current.resolve(strict=True)
        releases_root = p.releases.resolve(strict=True)
        if previous.parent != releases_root:
            raise DeploymentError("current release has an unexpected target")
        previous_hash = sha256((previous / "index.html").read_bytes())
        previous_config = p.site_config.read_bytes()
        generated_config = self._generate_config(bundle.files["index.html"])
        expected_csp = self._content_security_policy(bundle.files["index.html"])
        proposed_hash = sha256(generated_config)
        self._command("nginx", "-t")
        self._command("systemctl", "is-active", "--quiet", "nginx")
        self._command("systemctl", "is-active", "--quiet", "recomeco-waitlist")
        self._health()
        baseline = self._other_sites()
        release = releases_root / bundle.release_name
        manifest_record = p.state / f"{bundle.release_name}.json"
        canonical = json.dumps(dict(bundle.manifest), sort_keys=True, separators=(",", ":")).encode()
        if release.exists():
            if not manifest_record.is_file() or manifest_record.read_bytes() != canonical:
                raise DeploymentError("release name already exists with different content")
            if p.current.resolve(strict=True) == release:
                self._public_readback_retry(bundle.manifest, expected_csp)
                return {"status": "unchanged", "release": bundle.release_name, "commit": bundle.commit}
            raise DeploymentError("release already exists but is not active")
        staging = Path(tempfile.mkdtemp(prefix="incoming-", dir=p.state))
        mutated = False
        try:
            os.chmod(staging, 0o700)
            for name, content in bundle.files.items():
                target = staging / name
                target.parent.mkdir(mode=0o755, parents=True, exist_ok=True)
                target.write_bytes(content)
                target.chmod(0o644)
            release.mkdir(mode=0o755)
            for name in bundle.files:
                target = release / name
                target.parent.mkdir(mode=0o755, parents=True, exist_ok=True)
                shutil.copyfile(staging / name, target)
                target.chmod(0o644)
            self._write_atomic(manifest_record, canonical, 0o600)
            if p.current.resolve(strict=True) != previous or p.site_config.read_bytes() != previous_config:
                raise DeploymentError("live deployment state changed concurrently")
            mutated = True
            self._write_atomic(p.site_config, generated_config)
            self._command("nginx", "-t")
            replacement = p.current.parent / ".ci-release-next"
            try:
                replacement.unlink()
            except FileNotFoundError:
                pass
            replacement.symlink_to(release)
            os.replace(replacement, p.current)
            self._command("systemctl", "reload", "nginx")
            self._command("systemctl", "is-active", "--quiet", "nginx")
            self._command("systemctl", "is-active", "--quiet", "recomeco-waitlist")
            self._health()
            self._public_readback_retry(bundle.manifest, expected_csp)
            if self._other_sites() != baseline:
                raise DeploymentError("another enabled Nginx site changed during deployment")
            mutated = False
            return {"status": "published", "release": bundle.release_name, "commit": bundle.commit}
        except BaseException as exc:
            if mutated:
                try:
                    if hasattr(signal, "alarm"):
                        signal.alarm(0)
                        signal.alarm(120)
                    try:
                        self._rollback(previous, previous_config, previous_hash, release, proposed_hash)
                    finally:
                        if hasattr(signal, "alarm"):
                            signal.alarm(0)
                except BaseException as rollback_exc:
                    raise DeploymentError(f"deployment failed and rollback failed: {rollback_exc}") from exc
            raise
        finally:
            shutil.rmtree(staging, ignore_errors=True)


def main() -> int:
    def interrupted(_signum, _frame):
        raise DeploymentError("deployment interrupted")

    signal.signal(signal.SIGTERM, interrupted)
    signal.signal(signal.SIGHUP, interrupted)
    if hasattr(signal, "SIGALRM"):
        signal.signal(signal.SIGALRM, interrupted)
    try:
        if hasattr(signal, "alarm"):
            signal.alarm(600)
        if len(sys.argv) != 1:
            raise DeploymentError("this receiver accepts no arguments")
        if hasattr(os, "geteuid") and os.geteuid() != 0:
            raise DeploymentError("this receiver must run as root")
        bundle = read_bundle(sys.stdin.buffer)
        result = Deployer().deploy(bundle)
        print(json.dumps(result, sort_keys=True, separators=(",", ":")))
        return 0
    except DeploymentError as exc:
        print(json.dumps({"status": "failed", "error": str(exc)}, sort_keys=True, separators=(",", ":")), file=sys.stderr)
        return 1
    except Exception:
        # Do not expose local paths, command output, or implementation details
        # through the restricted SSH channel.
        print('{"error":"internal deployment error","status":"failed"}', file=sys.stderr)
        return 1
    finally:
        if hasattr(signal, "alarm"):
            signal.alarm(0)


if __name__ == "__main__":
    raise SystemExit(main())
