from __future__ import annotations

import gzip
import hashlib
import io
import json
import multiprocessing
import os
import subprocess
import tarfile
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from deploy.ci_receive import (
    ARCHIVE_FILES,
    GUIDE_FILES,
    INDEXNOW_FILE,
    INDEXNOW_KEY,
    LEGACY_PUBLIC_FILES,
    MAX_ARCHIVE,
    MAX_FILE,
    MAX_PAGE_SIZE,
    MAX_PAGES,
    MAX_SLUG,
    PUBLIC_FILES,
    Bundle,
    Deployer,
    DeploymentError,
    Paths,
    Response,
    fcntl,
    read_bundle,
)


def digest(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def public_files(label: str = "new", *, legacy: bool = False, pages=(), page_size=None, key=None) -> dict[str, bytes]:
    files = {
        "index.html": f"<!doctype html><script>let a='{label}'</script><script>let b=2</script><script>let c=3</script>".encode(),
        "robots.txt": b"User-agent: *\nAllow: /\n",
        "sitemap.xml": b"<urlset></urlset>\n",
        "logo-plantinha.svg": b"<svg></svg>\n",
        "favicon.svg": b"<svg></svg>\n",
        "favicon.ico": b"ico",
        "apple-touch-icon.png": b"png",
    }
    if not legacy:
        files.update({name: f"<h1>{name}</h1>".encode() for name in GUIDE_FILES})
        files.update({"404.html": b"<h1>Not found</h1>", "guias.css": b"body{}", "social-recomeco.jpg": b"jpg"})
    for name in pages:
        files[name] = b"x" * page_size if page_size else f"<h1>{name}</h1>".encode()
    if key is not None:
        files[INDEXNOW_FILE] = key
    return files


def make_bundle(label: str = "new", *, legacy: bool = False, attempt: str = "1", pages=(), key=None) -> Bundle:
    files = public_files(label, legacy=legacy, pages=pages, key=key)
    return Bundle(files, "a" * 40, "12345", attempt, {name: digest(value) for name, value in files.items()})


def tar_payload(*, extra=None, omit=None, duplicate=None, link=None, special_type=None, pax=False, override=None, legacy=False, pages=(), page_size=None, key=None) -> bytes:
    files = public_files(legacy=legacy, pages=pages, page_size=page_size, key=key)
    metadata = {
        "commit": "a" * 40,
        "runId": 12345,
        "runAttempt": 1,
        "manifest": {name: digest(data) for name, data in files.items()},
    }
    members = {**files, "release.json": json.dumps(metadata).encode()}
    if omit:
        members.pop(omit)
    if extra:
        members[extra] = b"extra"
    if override:
        members.update(override)
    output = io.BytesIO()
    archive_format = tarfile.PAX_FORMAT if pax else tarfile.USTAR_FORMAT
    with tarfile.open(fileobj=output, mode="w", format=archive_format) as archive:
        for name, content in members.items():
            info = tarfile.TarInfo(name)
            info.size = len(content)
            if pax and name == "index.html":
                info.pax_headers = {"comment": "not allowed"}
            archive.addfile(info, io.BytesIO(content))
            if duplicate == name:
                archive.addfile(info, io.BytesIO(content))
        if link:
            info = tarfile.TarInfo(link)
            info.type = tarfile.SYMTYPE
            info.linkname = "index.html"
            archive.addfile(info)
        if special_type:
            info = tarfile.TarInfo("favicon.ico")
            info.type = special_type
            if special_type == tarfile.LNKTYPE:
                info.linkname = "index.html"
            archive.addfile(info)
    return output.getvalue()


def malformed_size_payload() -> bytes:
    payload = bytearray(tar_payload())
    payload[124:136] = b"000000000x\0"
    payload[148:156] = b"        "
    checksum = sum(payload[:512])
    payload[148:156] = f"{checksum:06o}\0 ".encode()
    return bytes(payload)


def gnu_longname_payload() -> bytes:
    output = io.BytesIO()
    with tarfile.open(fileobj=output, mode="w", format=tarfile.GNU_FORMAT) as archive:
        info = tarfile.TarInfo("x" * 101)
        info.size = 1
        archive.addfile(info, io.BytesIO(b"x"))
    return output.getvalue()


class BundleTests(unittest.TestCase):
    def test_valid_bundle(self):
        bundle = read_bundle(io.BytesIO(tar_payload()))
        self.assertEqual(bundle.release_name, f"ci-{'a' * 40}-12345-1")
        self.assertEqual(set(bundle.files), set(PUBLIC_FILES))

    def test_legacy_layout_remains_accepted(self):
        bundle = read_bundle(io.BytesIO(tar_payload(legacy=True)))
        self.assertEqual(set(bundle.files), set(LEGACY_PUBLIC_FILES))

    def test_fixed_guides_are_required_and_unsafe_paths_rejected(self):
        for payload in (
            tar_payload(omit=GUIDE_FILES[2]),
            tar_payload(extra="guias/../index.html"),
            tar_payload(extra="guias//index.html"),
            tar_payload(extra="guias\\index.html"),
            tar_payload(extra="guias/Outro/index.html"),
            tar_payload(extra="guias/outro/page.html"),
            tar_payload(extra="guias/a/b/index.html"),
            tar_payload(extra="guias/-x/index.html"),
            tar_payload(extra="guias/x--y/index.html"),
            tar_payload(extra="blog/outro/index.html"),
            tar_payload(extra="guias/" + "a" * (MAX_SLUG + 1) + "/index.html"),
            tar_payload(extra="guias/outro/index.html", legacy=True),
            tar_payload(omit=GUIDE_FILES[0], link=GUIDE_FILES[0]),
        ):
            with self.assertRaises(DeploymentError):
                read_bundle(io.BytesIO(payload))

    def test_extra_pages_matching_the_pattern_are_accepted(self):
        names = ("guias/limpar-o-nome/index.html", "autor/index.html", "sobre/index.html", "autor/kaoru-sasaki/index.html")
        bundle = read_bundle(io.BytesIO(tar_payload(pages=names)))
        self.assertEqual(set(bundle.files), set(PUBLIC_FILES) | set(names))

    def test_indexnow_key_file_is_optional_and_must_hold_the_key(self):
        key = INDEXNOW_KEY.encode()
        bundle = read_bundle(io.BytesIO(tar_payload(key=key)))
        self.assertEqual(set(bundle.files), set(PUBLIC_FILES) | {INDEXNOW_FILE})
        for payload in (
            tar_payload(key=b"other"),
            tar_payload(key=key + b"\n"),
            tar_payload(extra="0" * 32 + ".txt"),
            tar_payload(legacy=True, key=key),
        ):
            with self.assertRaises(DeploymentError):
                read_bundle(io.BytesIO(payload))

    def test_extra_page_limits(self):
        with self.assertRaises(DeploymentError):
            read_bundle(io.BytesIO(tar_payload(pages=[f"guias/p{i}/index.html" for i in range(MAX_PAGES + 1)])))
        with self.assertRaises(DeploymentError):
            read_bundle(io.BytesIO(tar_payload(pages=["guias/grande/index.html"], page_size=MAX_PAGE_SIZE + 1)))

    def test_malformed_and_missing_archives_are_rejected(self):
        for payload in (b"not a tar", tar_payload(omit="favicon.ico")):
            with self.subTest(size=len(payload)), self.assertRaises(DeploymentError):
                read_bundle(io.BytesIO(payload))

    def test_paths_duplicates_and_links_are_rejected(self):
        cases = (
            tar_payload(extra="../outside"),
            tar_payload(duplicate="index.html"),
            tar_payload(omit="favicon.ico", link="favicon.ico"),
        )
        for payload in cases:
            with self.subTest(size=len(payload)), self.assertRaises(DeploymentError):
                read_bundle(io.BytesIO(payload))

    def test_directories_hardlinks_devices_and_pax_are_rejected(self):
        cases = (
            tar_payload(omit="favicon.ico", special_type=tarfile.DIRTYPE),
            tar_payload(omit="favicon.ico", special_type=tarfile.LNKTYPE),
            tar_payload(omit="favicon.ico", special_type=tarfile.CHRTYPE),
            tar_payload(pax=True),
        )
        for payload in cases:
            with self.subTest(size=len(payload)), self.assertRaises(DeploymentError):
                read_bundle(io.BytesIO(payload))

    def test_archive_limit_is_enforced_before_tar_parsing(self):
        payload = tar_payload() + b"\0" * MAX_ARCHIVE
        with self.assertRaises(DeploymentError):
            read_bundle(io.BytesIO(payload))

    def test_non_ustar_metadata_compression_and_trailing_data_are_rejected_early(self):
        valid = tar_payload()
        cases = (
            gzip.compress(valid),
            gnu_longname_payload(),
            tar_payload(pax=True),
            valid + b"X" + (b"\0" * 511),
            valid + valid,
            malformed_size_payload(),
        )
        for payload in cases:
            with self.subTest(size=len(payload)), mock.patch(
                "deploy.ci_receive.tarfile.open", side_effect=AssertionError("tarfile parser reached")
            ), self.assertRaises(DeploymentError):
                read_bundle(io.BytesIO(payload))

    def test_oversized_file_is_rejected_before_extraction(self):
        oversized = b"x" * (MAX_FILE["robots.txt"] + 1)
        with self.assertRaises(DeploymentError):
            read_bundle(io.BytesIO(tar_payload(override={"robots.txt": oversized})))

    def test_manifest_mismatch_and_duplicate_json_keys_are_rejected(self):
        # A valid tar with bytes changed after its manifest was calculated.
        with self.assertRaises(DeploymentError):
            read_bundle(io.BytesIO(tar_payload(override={"favicon.ico": b"changed"})))
        files = public_files()
        bad_json = ('{"commit":"%s","commit":"%s","runId":"1","runAttempt":"1","manifest":{}}' % ("a" * 40, "a" * 40)).encode()
        with self.assertRaises(DeploymentError):
            read_bundle(io.BytesIO(tar_payload(override={"release.json": bad_json})))

    def test_string_or_boolean_run_identifiers_are_rejected(self):
        files = public_files()
        for run_id in ("12345", True, 0, -1):
            metadata = {
                "commit": "a" * 40,
                "runId": run_id,
                "runAttempt": 1,
                "manifest": {name: digest(data) for name, data in files.items()},
            }
            with self.subTest(run_id=run_id), self.assertRaises(DeploymentError):
                read_bundle(io.BytesIO(tar_payload(override={"release.json": json.dumps(metadata).encode()})))


class FakeRunner:
    def __init__(self, fail_call: int | None = None):
        self.calls: list[list[str]] = []
        self.fail_call = fail_call

    def __call__(self, argv: list[str]):
        self.calls.append(argv)
        if self.fail_call == len(self.calls):
            raise OSError("simulated command failure")


class Harness:
    def __init__(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        releases = root / "releases"
        releases.mkdir()
        self.old = releases / "old"
        self.old.mkdir()
        for name, content in public_files("old", legacy=True).items():
            (self.old / name).write_bytes(content)
        current = root / "current"
        current.symlink_to(self.old)
        available = root / "available"
        enabled = root / "enabled"
        available.mkdir()
        enabled.mkdir()
        site_config = available / "recomeco.conf"
        site_config.write_bytes(b"old config")
        (enabled / "recomeco.conf").symlink_to(site_config)
        other = available / "other.conf"
        other.write_bytes(b"other config")
        (enabled / "other.conf").symlink_to(other)
        template = root / "nginx.template"
        template.write_text("server {\n    # CSP_HEADER\n}\n", encoding="utf-8")
        state = root / "state"
        state.mkdir(mode=0o700)
        self.paths = Paths(releases, current, site_config, enabled, template, state, root / "deploy.lock")
        self.fail_public: str | None = None
        self.wrong_csp = False

    def close(self):
        self.temp.cleanup()

    def http(self, url: str, method="GET", body=None, headers=None) -> Response:
        if url == "http://127.0.0.1:18769/healthz":
            return Response(200, {}, b'{"ok":true}')
        if url.endswith("/api/waitlist"):
            return Response(403 if method == "POST" else 405, {}, b"{}")
        if url in (
            "http://alphamercurymentory.com.br/",
            "http://www.alphamercurymentory.com.br/",
            "https://alphamercurymentory.com.br/",
        ):
            return Response(308, {"Location": "https://www.alphamercurymentory.com.br/"}, b"")
        base = "https://www.alphamercurymentory.com.br/"
        path = url.removeprefix(base)
        if path.endswith("index.html?ref=readback"):
            canonical = base + path.replace("index.html?", "?")
            return Response(308, {"Location": canonical}, b"")
        missing = path == "__recomeco_404_probe__"
        name = "404.html" if missing else path + "index.html" if path.endswith("/") or not path else path
        active = self.paths.current.resolve()
        body_data = (active / name).read_bytes()
        if self.fail_public == name and active.name.startswith("ci-"):
            body_data += b"corrupt"
        response_headers = {}
        if name.endswith(".html"):
            response_headers = {
                "Content-Security-Policy": (
                    "default-src 'none'" if self.wrong_csp else Deployer._content_security_policy((active / "index.html").read_bytes())
                ),
                "Strict-Transport-Security": "max-age=1",
                "X-Content-Type-Options": "nosniff",
                "Referrer-Policy": "strict-origin",
                "Content-Type": "text/html",
            }
        return Response(404 if missing else 200, response_headers, body_data)


def lock_worker(paths: Paths, entered, release) -> None:
    deployer = Deployer(paths)

    def locked(_bundle):
        entered.set()
        if not release.wait(5):
            raise RuntimeError("lock test timed out")
        return {"status": "test"}

    deployer._deploy_locked = locked  # type: ignore[method-assign]
    deployer.deploy(make_bundle())


class DeploymentTests(unittest.TestCase):
    def setUp(self):
        self.h = Harness()

    def tearDown(self):
        self.h.close()

    def test_preflight_failure_leaves_live_state_untouched(self):
        runner = FakeRunner(fail_call=1)
        deployer = Deployer(self.h.paths, runner, self.h.http)
        with self.assertRaises(DeploymentError):
            deployer.deploy(make_bundle())
        self.assertEqual(self.h.paths.current.resolve(), self.h.old)
        self.assertEqual(self.h.paths.site_config.read_bytes(), b"old config")
        self.assertEqual([path.name for path in self.h.paths.releases.iterdir()], ["old"])

    def test_command_timeout_is_a_safe_preflight_failure(self):
        def timeout(_argv):
            raise subprocess.TimeoutExpired("nginx", 60)

        with self.assertRaises(DeploymentError):
            Deployer(self.h.paths, timeout, self.h.http).deploy(make_bundle())
        self.assertEqual(self.h.paths.current.resolve(), self.h.old)
        self.assertEqual(self.h.paths.site_config.read_bytes(), b"old config")

    def test_success_and_active_replay_are_idempotent(self):
        runner = FakeRunner()
        deployer = Deployer(self.h.paths, runner, self.h.http)
        first = deployer.deploy(make_bundle())
        self.assertEqual(first["status"], "published")
        active = self.h.paths.current.resolve()
        self.assertTrue(active.name.startswith("ci-"))
        second = deployer.deploy(make_bundle())
        self.assertEqual(second["status"], "unchanged")
        self.assertEqual(self.h.paths.current.resolve(), active)

    def test_legacy_new_and_legacy_transitions(self):
        deployer = Deployer(self.h.paths, FakeRunner(), self.h.http)
        deployer.deploy(make_bundle("legacy", legacy=True, attempt="2"))
        deployer.deploy(make_bundle())
        active = self.h.paths.current.resolve()
        self.assertEqual((active / GUIDE_FILES[2]).read_bytes(), public_files()[GUIDE_FILES[2]])
        deployer.deploy(make_bundle("legacy restored", legacy=True, attempt="3"))
        self.assertFalse((self.h.paths.current.resolve() / "guias").exists())

    def test_nginx_validation_failure_restores_config_before_switch(self):
        # Calls: preflight nginx, two service checks, then candidate nginx test.
        runner = FakeRunner(fail_call=4)
        deployer = Deployer(self.h.paths, runner, self.h.http)
        with self.assertRaises(DeploymentError):
            deployer.deploy(make_bundle())
        self.assertEqual(self.h.paths.current.resolve(), self.h.old)
        self.assertEqual(self.h.paths.site_config.read_bytes(), b"old config")

    def test_extra_pages_are_published_and_read_back(self):
        page = "guias/limpar-o-nome/index.html"
        deployer = Deployer(self.h.paths, FakeRunner(), self.h.http)
        deployer.deploy(make_bundle(pages=(page,)))
        self.assertEqual((self.h.paths.current.resolve() / page).read_bytes(), public_files(pages=(page,))[page])

    def test_indexnow_key_file_is_published_and_read_back(self):
        deployer = Deployer(self.h.paths, FakeRunner(), self.h.http)
        deployer.deploy(make_bundle(key=INDEXNOW_KEY.encode()))
        self.assertEqual((self.h.paths.current.resolve() / INDEXNOW_FILE).read_bytes(), INDEXNOW_KEY.encode())

    def test_indexnow_key_readback_failure_rolls_back(self):
        self.h.fail_public = INDEXNOW_FILE
        deployer = Deployer(self.h.paths, FakeRunner(), self.h.http)
        with self.assertRaises(DeploymentError):
            deployer.deploy(make_bundle(key=INDEXNOW_KEY.encode()))
        self.assertEqual(self.h.paths.current.resolve(), self.h.old)

    def test_extra_page_readback_failure_rolls_back(self):
        page = "guias/limpar-o-nome/index.html"
        self.h.fail_public = page
        deployer = Deployer(self.h.paths, FakeRunner(), self.h.http)
        with self.assertRaises(DeploymentError):
            deployer.deploy(make_bundle(pages=(page,)))
        self.assertEqual(self.h.paths.current.resolve(), self.h.old)

    def test_post_switch_readback_failure_rolls_back(self):
        self.h.fail_public = GUIDE_FILES[2]
        runner = FakeRunner()
        deployer = Deployer(self.h.paths, runner, self.h.http)
        with self.assertRaises(DeploymentError):
            deployer.deploy(make_bundle())
        self.assertEqual(self.h.paths.current.resolve(), self.h.old)
        self.assertEqual(self.h.paths.site_config.read_bytes(), b"old config")
        self.assertIn(["systemctl", "reload", "nginx"], runner.calls)

    def test_csp_mismatch_rolls_back(self):
        self.h.wrong_csp = True
        with self.assertRaises(DeploymentError):
            Deployer(self.h.paths, FakeRunner(), self.h.http).deploy(make_bundle())
        self.assertEqual(self.h.paths.current.resolve(), self.h.old)
        self.assertEqual(self.h.paths.site_config.read_bytes(), b"old config")

    def test_existing_release_with_different_manifest_is_rejected(self):
        bundle = make_bundle()
        release = self.h.paths.releases / bundle.release_name
        release.mkdir()
        (self.h.paths.state / f"{bundle.release_name}.json").write_text("{}")
        with self.assertRaises(DeploymentError):
            Deployer(self.h.paths, FakeRunner(), self.h.http).deploy(bundle)
        self.assertEqual(self.h.paths.current.resolve(), self.h.old)

    def test_other_site_change_triggers_own_rollback(self):
        original = self.h.http
        changed = False

        def changing_http(*args, **kwargs):
            nonlocal changed
            response = original(*args, **kwargs)
            if not changed and args[0].endswith("apple-touch-icon.png"):
                changed = True
                (self.h.paths.site_config.parent / "other.conf").write_bytes(b"changed externally")
            return response

        deployer = Deployer(self.h.paths, FakeRunner(), changing_http)
        with self.assertRaises(DeploymentError):
            deployer.deploy(make_bundle())
        self.assertEqual(self.h.paths.current.resolve(), self.h.old)
        self.assertEqual((self.h.paths.site_config.parent / "other.conf").read_bytes(), b"changed externally")

    @unittest.skipIf(fcntl is None, "production flock behavior is Linux-only")
    def test_concurrent_deployments_are_serialized(self):
        context = multiprocessing.get_context("fork")
        first_entered, first_release = context.Event(), context.Event()
        second_entered, second_release = context.Event(), context.Event()
        first = context.Process(target=lock_worker, args=(self.h.paths, first_entered, first_release))
        second = context.Process(target=lock_worker, args=(self.h.paths, second_entered, second_release))
        first.start()
        self.assertTrue(first_entered.wait(2))
        second.start()
        time.sleep(0.2)
        self.assertFalse(second_entered.is_set())
        first_release.set()
        self.assertTrue(second_entered.wait(2))
        second_release.set()
        first.join(2)
        second.join(2)
        self.assertEqual(first.exitcode, 0)
        self.assertEqual(second.exitcode, 0)


if __name__ == "__main__":
    unittest.main()
