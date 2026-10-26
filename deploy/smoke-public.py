#!/usr/bin/env python3
"""End-to-end smoke test for the published RECOMECO site.

Run on ec-prod after DNS and HTTPS are active.  It uses only synthetic data,
removes that data in finally, and writes a small result file without PII.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
import subprocess
import urllib.error
import urllib.request
from pathlib import Path

BASE = "https://www.alphamercurymentory.com.br"
APEX = "https://alphamercurymentory.com.br"
EXPECTED_SHA256 = "f8be3e4cf8108e14c4afec06ce5f2739b91a0f0df8481873736075b90b2abee6".lower()
QA_EMAIL = "qa-public-recomeco-v6-20261025@example.invalid"
QA_PHONE = "11999900007"
QA_IP = "198.51.100.55"
RESULT_PATH = Path("/root/recomeco-deploy-20261025/qa-public.json")


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


HTTP = urllib.request.build_opener(NoRedirect())


def request(url: str, method: str = "GET", data: bytes | None = None, headers: dict[str, str] | None = None):
    req = urllib.request.Request(url, data=data, headers=headers or {}, method=method)
    try:
        return HTTP.open(req, timeout=15)
    except urllib.error.HTTPError as exc:
        return exc


def body_json(response):
    return json.loads(response.read().decode("utf-8"))


def assert_status(response, expected):
    assert response.status == expected, f"expected {expected}, got {response.status}"


def post(payload, ip=QA_IP, origin=BASE):
    return request(
        BASE + "/api/waitlist",
        "POST",
        json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        {
            "Content-Type": "application/json",
            "Accept": "application/json",
            "Origin": origin,
            "X-Real-IP": ip,
        },
    )


def main():
    result: dict[str, object] = {}
    payload = {
        "name": "Teste publico RECOMECO",
        "email": QA_EMAIL,
        "whatsapp": QA_PHONE,
        "consent": True,
        "website": "",
        "consent_version": "2026-10-25-v1",
    }
    try:
        page = request(BASE + "/")
        assert_status(page, 200)
        html = page.read()
        assert hashlib.sha256(html).hexdigest() == EXPECTED_SHA256
        result["site_sha256"] = EXPECTED_SHA256
        for header in ("content-security-policy", "x-content-type-options", "referrer-policy", "strict-transport-security"):
            assert page.headers.get(header), f"missing security header {header}"
        csp = page.headers.get("content-security-policy", "")
        assert csp.count("'sha256-") == 3 and "connect-src 'self'" in csp
        result["site"] = "200 and expected hash/security headers"

        for url in ("http://alphamercurymentory.com.br/", "http://www.alphamercurymentory.com.br/", APEX + "/"):
            response = request(url)
            assert response.status == 308, f"{url} expected 308, got {response.status}"
            assert response.headers.get("location", "").startswith(BASE + "/")
        result["canonical_redirects"] = True

        for path in ("/healthz", "/.env", "/waitlist.sqlite3"):
            response = request(BASE + path)
            assert response.status in (403, 404), f"{path} exposed with {response.status}"
        api_get = request(BASE + "/api/waitlist")
        assert api_get.status in (403, 405)
        result["private_paths"] = True

        bad_origin = post(payload, ip="198.51.100.56", origin="https://example.invalid")
        assert_status(bad_origin, 403)
        result["csrf_origin"] = 403

        first = post(payload)
        first_body = body_json(first)
        assert_status(first, 200)
        assert first_body.get("ok") is True
        duplicate = post({**payload, "name": "Outro nome sintético"})
        duplicate_body = body_json(duplicate)
        assert_status(duplicate, 200)
        assert duplicate_body == first_body
        result["save_and_duplicate"] = "200 with identical response"

        with sqlite3.connect("/var/lib/recomeco-waitlist/waitlist.sqlite3") as db:
            rows = db.execute(
                "SELECT name, consent_version, whatsapp_e164 FROM waitlist WHERE email_normalized = ?",
                (QA_EMAIL,),
            ).fetchall()
        assert rows == [(payload["name"], payload["consent_version"], "+55" + QA_PHONE)]
        result["db_single_row"] = True

        spam = {**payload, "email": "qa-honeypot-public@example.invalid", "website": "spam"}
        rate_codes = [post(spam, ip=QA_IP).status for _ in range(4)]
        rate_codes.append(post(spam, ip=QA_IP).status)
        assert rate_codes == [200, 200, 200, 429, 429], rate_codes
        result["rate_limit"] = rate_codes
    finally:
        subprocess.run(
            ["/usr/bin/python3", "/opt/recomeco-waitlist/delete_interest.py", "--email", QA_EMAIL, "--confirm", "DELETE"],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        with sqlite3.connect("/var/lib/recomeco-waitlist/waitlist.sqlite3") as db:
            remaining = db.execute(
                "SELECT COUNT(*) FROM waitlist WHERE email_normalized IN (?, ?)",
                (QA_EMAIL, "qa-honeypot-public@example.invalid"),
            ).fetchone()[0]
        assert remaining == 0
        result["synthetic_records_removed"] = True
        RESULT_PATH.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
