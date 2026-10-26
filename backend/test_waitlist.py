import http.client
import json
import os
import sqlite3
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from export_waitlist import safe_cell
from waitlist import (
    AppConfig,
    CONSENT_VERSION,
    RateLimiter,
    WaitlistServer,
    normalize_email,
    normalize_name,
    normalize_whatsapp,
)


ORIGIN = "https://www.alphamercurymentory.com.br"


class RunningServer:
    def __init__(self, db: Path, limiter=None):
        self.server = WaitlistServer(("127.0.0.1", 0), AppConfig(db), limiter)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *_args):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=3)

    @property
    def port(self):
        return self.server.server_address[1]

    def request(self, body, *, origin=ORIGIN, content_type="application/json", real_ip="203.0.113.5"):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        headers = {"Origin": origin, "Content-Type": content_type, "X-Real-IP": real_ip}
        conn.request("POST", "/api/waitlist", body=body, headers=headers)
        response = conn.getresponse()
        data = json.loads(response.read())
        conn.close()
        return response.status, data


def payload(index=1, **changes):
    data = {
        "name": f"Pessoa Teste {index}",
        "email": f"pessoa{index}@example.com",
        "whatsapp": f"(48) 99999-{index:04d}",
        "consent": True,
        "website": "",
        "consent_version": CONSENT_VERSION,
    }
    data.update(changes)
    return json.dumps(data).encode()


class ValidationTests(unittest.TestCase):
    def test_normalization(self):
        self.assertEqual(normalize_name("  José   da Silva "), "José da Silva")
        self.assertEqual(normalize_email("Pessoa@EXAMPLE.COM"), "pessoa@example.com")
        self.assertEqual(normalize_whatsapp("+55 (48) 99999-9999"), "+5548999999999")

    def test_bad_values(self):
        for bad in ("A", "123", "Pessoa\nInjetada"):
            with self.assertRaises(ValueError):
                normalize_name(bad)
        for bad in ("x@localhost", ".x@example.com", "x..y@example.com"):
            with self.assertRaises(ValueError):
                normalize_email(bad)
        for bad in ("123", "0048999999999", "48 abc 99999"):
            with self.assertRaises(ValueError):
                normalize_whatsapp(bad)

    def test_csv_formula_neutralization(self):
        for dangerous in ("=SUM(A1:A2)", "+5548999999999", " @command"):
            self.assertTrue(safe_cell(dangerous).startswith("'"))
        self.assertEqual(safe_cell("Pessoa"), "Pessoa")


class HttpTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db = Path(self.temp.name) / "state" / "waitlist.sqlite3"

    def tearDown(self):
        self.temp.cleanup()

    def count(self):
        with sqlite3.connect(self.db) as conn:
            return conn.execute("SELECT count(*) FROM waitlist").fetchone()[0]

    def test_success_health_permissions_and_no_pii_response(self):
        with RunningServer(self.db) as server:
            status, result = server.request(payload())
            self.assertEqual(status, 200)
            self.assertTrue(result["ok"])
            self.assertNotIn("pessoa1", json.dumps(result).lower())
            conn = http.client.HTTPConnection("127.0.0.1", server.port)
            conn.request("GET", "/healthz")
            response = conn.getresponse()
            self.assertEqual(response.status, 200)
            self.assertEqual(json.loads(response.read()), {"ok": True})
        self.assertEqual(self.count(), 1)
        if os.name == "posix":
            self.assertEqual(os.stat(self.db).st_mode & 0o777, 0o600)
            self.assertEqual(os.stat(self.db.parent).st_mode & 0o777, 0o700)

    def test_csrf_content_type_consent_and_unknown_field(self):
        with RunningServer(self.db) as server:
            self.assertEqual(server.request(payload(), origin="https://evil.example")[0], 403)
            self.assertEqual(server.request(payload(), content_type="text/plain", real_ip="203.0.113.6")[0], 415)
            self.assertEqual(server.request(payload(consent=False), real_ip="203.0.113.7")[0], 400)
            self.assertEqual(server.request(payload(extra="x"), real_ip="203.0.113.8")[0], 400)
        self.assertEqual(self.count(), 0)

    def test_honeypot_and_duplicates_are_non_enumerating(self):
        with RunningServer(self.db) as server:
            status_honey, response_honey = server.request(payload(1, website="bot"), real_ip="203.0.113.10")
            self.assertEqual(status_honey, 200)
            self.assertEqual(self.count(), 0)
            status1, response1 = server.request(payload(1), real_ip="203.0.113.11")
            status2, response2 = server.request(payload(2, email="PESSOA1@example.com"), real_ip="203.0.113.12")
            status3, response3 = server.request(payload(3, whatsapp="+55 48 99999-0001"), real_ip="203.0.113.13")
            self.assertEqual((status1, status2, status3), (200, 200, 200))
            self.assertEqual(response1, response2)
            self.assertEqual(response1, response3)
        self.assertEqual(self.count(), 1)

    def test_malformed_duplicate_json_body_limits_and_missing_length(self):
        with RunningServer(self.db) as server:
            self.assertEqual(server.request(b"{", real_ip="203.0.113.20")[0], 400)
            duplicated = b'{"name":"A","name":"B","email":"a@example.com","whatsapp":"48999999999","consent":true,"website":"","consent_version":"2026-10-25-v1"}'
            self.assertEqual(server.request(duplicated, real_ip="203.0.113.21")[0], 400)

            conn = http.client.HTTPConnection("127.0.0.1", server.port)
            conn.putrequest("POST", "/api/waitlist")
            conn.putheader("Origin", ORIGIN)
            conn.putheader("Content-Type", "application/json")
            conn.putheader("Content-Length", str(8193))
            conn.endheaders()
            response = conn.getresponse()
            self.assertEqual(response.status, 413)
            response.read()
            conn.close()

            conn = http.client.HTTPConnection("127.0.0.1", server.port)
            conn.putrequest("POST", "/api/waitlist")
            conn.putheader("Origin", ORIGIN)
            conn.putheader("Content-Type", "application/json")
            conn.endheaders()
            response = conn.getresponse()
            self.assertEqual(response.status, 411)
            response.read()
            conn.close()

    def test_rate_limit(self):
        limiter = RateLimiter(per_minute=2, per_hour=4)
        with RunningServer(self.db, limiter) as server:
            self.assertEqual(server.request(payload(1), real_ip="198.51.100.1")[0], 200)
            self.assertEqual(server.request(payload(2), real_ip="198.51.100.1")[0], 200)
            self.assertEqual(server.request(payload(3), real_ip="198.51.100.1")[0], 429)
            self.assertEqual(server.request(payload(4), real_ip="198.51.100.2")[0], 200)

    def test_rate_limit_client_table_is_strictly_bounded(self):
        limiter = RateLimiter(per_minute=2, per_hour=3, max_clients=4)
        # Three dedicated client buckets plus the preallocated overflow bucket.
        self.assertTrue(limiter.allow("198.51.100.1", now=1))
        self.assertTrue(limiter.allow("198.51.100.2", now=1))
        self.assertTrue(limiter.allow("198.51.100.3", now=1))
        # All further rotating addresses share the same limited bucket.
        self.assertTrue(limiter.allow("198.51.100.4", now=1))
        self.assertTrue(limiter.allow("198.51.100.5", now=1))
        self.assertFalse(limiter.allow("198.51.100.6", now=1))
        for suffix in range(7, 200):
            limiter.allow(f"198.51.100.{suffix % 255}", now=1)
        self.assertLessEqual(len(limiter._events), limiter.max_clients)
        self.assertLessEqual(sum(len(values) for values in limiter._events.values()), 5)

    def test_concurrent_distinct_and_duplicate_inserts(self):
        with RunningServer(self.db, RateLimiter(per_minute=100, per_hour=200)) as server:
            def post(index):
                # Five unique identities, each submitted four times concurrently.
                unique = index % 5
                return server.request(payload(unique), real_ip=f"203.0.113.{index + 30}")[0]

            with ThreadPoolExecutor(max_workers=10) as pool:
                statuses = list(pool.map(post, range(20)))
            self.assertEqual(statuses, [200] * 20)
        self.assertEqual(self.count(), 5)


if __name__ == "__main__":
    unittest.main(verbosity=2)
