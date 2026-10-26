#!/usr/bin/env python3
"""Private wait-list intake service for Alpha Mercury Mentory.

Only the POST intake and a non-sensitive health check are exposed. Administrative
operations live in separate local CLI programs and are never routed over HTTP.
"""

from __future__ import annotations

import ipaddress
import json
import os
import re
import socket
import sqlite3
import threading
import time
import unicodedata
from collections import deque
from dataclasses import dataclass
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any


CONSENT_VERSION = "2026-10-25-v1"
ALLOWED_ORIGINS = frozenset(
    {
        "https://www.alphamercurymentory.com.br",
        "https://alphamercurymentory.com.br",
    }
)
SUCCESS_MESSAGE = (
    "Interesse registrado. Avisaremos quando a mentoria abrir e houver "
    "informações sobre as condições especiais da lista de espera."
)
MAX_BODY = 8 * 1024
EMAIL_RE = re.compile(r"^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[^@\s]+$")
PHONE_ALLOWED_RE = re.compile(r"^[+0-9().\-\s]+$")


class ValidationError(ValueError):
    pass


def normalize_name(value: Any) -> str:
    if not isinstance(value, str):
        raise ValidationError("Informe seu nome.")
    value = unicodedata.normalize("NFC", value).strip()
    if any(unicodedata.category(ch).startswith("C") for ch in value):
        raise ValidationError("O nome contém caracteres inválidos.")
    value = " ".join(value.split())
    if not 2 <= len(value) <= 100:
        raise ValidationError("Informe um nome entre 2 e 100 caracteres.")
    if not any(ch.isalpha() for ch in value):
        raise ValidationError("Informe um nome válido.")
    return value


def normalize_email(value: Any) -> str:
    if not isinstance(value, str):
        raise ValidationError("Informe um e-mail válido.")
    value = unicodedata.normalize("NFKC", value).strip()
    if len(value) > 254 or not EMAIL_RE.fullmatch(value):
        raise ValidationError("Informe um e-mail válido.")
    local, domain = value.rsplit("@", 1)
    if len(local) > 64 or local.startswith(".") or local.endswith(".") or ".." in local:
        raise ValidationError("Informe um e-mail válido.")
    try:
        ascii_domain = domain.rstrip(".").encode("idna").decode("ascii").lower()
    except UnicodeError as exc:
        raise ValidationError("Informe um e-mail válido.") from exc
    labels = ascii_domain.split(".")
    if (
        len(labels) < 2
        or any(not label or len(label) > 63 for label in labels)
        or any(label.startswith("-") or label.endswith("-") for label in labels)
        or any(not re.fullmatch(r"[a-z0-9-]+", label) for label in labels)
    ):
        raise ValidationError("Informe um e-mail válido.")
    normalized = f"{local.casefold()}@{ascii_domain}"
    if len(normalized) > 254:
        raise ValidationError("Informe um e-mail válido.")
    return normalized


def normalize_whatsapp(value: Any) -> str:
    if not isinstance(value, str) or len(value) > 32 or not PHONE_ALLOWED_RE.fullmatch(value.strip()):
        raise ValidationError("Informe um WhatsApp brasileiro válido.")
    digits = re.sub(r"\D", "", value)
    if digits.startswith("55") and len(digits) in (12, 13):
        digits = digits[2:]
    if len(digits) not in (10, 11) or digits[0] == "0" or digits[1] == "0":
        raise ValidationError("Informe um WhatsApp brasileiro com DDD.")
    return "+55" + digits


def no_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValidationError("JSON contém campos repetidos.")
        result[key] = value
    return result


def validate_payload(payload: Any) -> tuple[str, str, str]:
    if not isinstance(payload, dict):
        raise ValidationError("Envie os dados do formulário.")
    allowed = {"name", "email", "whatsapp", "consent", "website", "consent_version"}
    if set(payload) - allowed:
        raise ValidationError("O formulário contém campos desconhecidos.")
    if payload.get("consent") is not True or payload.get("consent_version") != CONSENT_VERSION:
        raise ValidationError("Confirme a autorização de contato.")
    website = payload.get("website", "")
    if not isinstance(website, str):
        raise ValidationError("Formulário inválido.")
    return (
        normalize_name(payload.get("name")),
        normalize_email(payload.get("email")),
        normalize_whatsapp(payload.get("whatsapp")),
    )


def configure_database(db_path: Path) -> None:
    db_path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(db_path.parent, 0o700)
    with sqlite3.connect(db_path, timeout=5) as conn:
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA synchronous=FULL")
        conn.execute("PRAGMA busy_timeout=5000")
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS waitlist (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                email_normalized TEXT NOT NULL UNIQUE,
                whatsapp_e164 TEXT NOT NULL UNIQUE,
                consent_version TEXT NOT NULL,
                source TEXT NOT NULL CHECK(source = 'website_waitlist'),
                created_at TEXT NOT NULL
            ) STRICT
            """
        )
        conn.commit()
    os.chmod(db_path, 0o600)


def save_interest(db_path: Path, name: str, email: str, whatsapp: str) -> None:
    created_at = datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
    with sqlite3.connect(db_path, timeout=5, isolation_level=None) as conn:
        conn.execute("PRAGMA busy_timeout=5000")
        conn.execute("BEGIN IMMEDIATE")
        conn.execute(
            """
            INSERT OR IGNORE INTO waitlist
              (name, email_normalized, whatsapp_e164, consent_version, source, created_at)
            VALUES (?, ?, ?, ?, 'website_waitlist', ?)
            """,
            (name, email, whatsapp, CONSENT_VERSION, created_at),
        )
        conn.commit()


class RateLimiter:
    _OVERFLOW_BUCKET = "\0overflow"

    def __init__(self, per_minute: int = 5, per_hour: int = 20, max_clients: int = 10_000):
        if max_clients < 2:
            raise ValueError("max_clients must reserve room for a client and the overflow bucket")
        self.per_minute = per_minute
        self.per_hour = per_hour
        self.max_clients = max_clients
        # The shared overflow bucket gives unknown clients a fail-closed global
        # limit after the bounded table is full. Rotating IPs therefore cannot
        # grow memory or obtain a fresh bucket per address.
        self._events: dict[str, deque[float]] = {self._OVERFLOW_BUCKET: deque()}
        self._lock = threading.Lock()

    def allow(self, client: str, now: float | None = None) -> bool:
        now = time.monotonic() if now is None else now
        with self._lock:
            if client not in self._events and len(self._events) >= self.max_clients:
                expired = [
                    key
                    for key, values in self._events.items()
                    if key != self._OVERFLOW_BUCKET and (not values or values[-1] <= now - 3600)
                ]
                for key in expired:
                    self._events.pop(key, None)
                if len(self._events) >= self.max_clients:
                    client = self._OVERFLOW_BUCKET
            events = self._events.setdefault(client, deque())
            while events and events[0] <= now - 3600:
                events.popleft()
            recent_minute = sum(timestamp > now - 60 for timestamp in events)
            allowed = recent_minute < self.per_minute and len(events) < self.per_hour
            if allowed:
                events.append(now)
            return allowed


@dataclass(frozen=True)
class AppConfig:
    db_path: Path
    allowed_origins: frozenset[str] = ALLOWED_ORIGINS


class WaitlistServer(ThreadingHTTPServer):
    # Let server_close wait for in-flight writes so shutdown cannot abandon a
    # transaction halfway through.
    daemon_threads = False
    allow_reuse_address = True
    request_queue_size = 32

    def __init__(self, address: tuple[str, int], config: AppConfig, limiter: RateLimiter | None = None):
        self.config = config
        self.limiter = limiter or RateLimiter()
        configure_database(config.db_path)
        super().__init__(address, WaitlistHandler)

    def handle_error(self, _request: Any, _client_address: Any) -> None:
        # socketserver's default includes the client address in stderr. Keep the
        # journal free of IP addresses and request-related data.
        return


class WaitlistHandler(BaseHTTPRequestHandler):
    server: WaitlistServer
    protocol_version = "HTTP/1.1"
    server_version = "Waitlist"
    sys_version = ""

    def log_message(self, _format: str, *_args: Any) -> None:
        # Intentionally silent: request bodies, headers, IPs and PII must not enter logs.
        return

    def _json(self, status: int, payload: dict[str, Any]) -> None:
        body = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(body)
        self.close_connection = True

    def _client_key(self) -> str:
        peer = ipaddress.ip_address(self.client_address[0])
        forwarded = self.headers.get("X-Real-IP")
        if peer.is_loopback and forwarded:
            try:
                return str(ipaddress.ip_address(forwarded.strip()))
            except ValueError:
                return str(peer)
        return str(peer)

    def do_GET(self) -> None:
        if self.path != "/healthz":
            self._json(404, {"ok": False})
            return
        try:
            with sqlite3.connect(self.server.config.db_path, timeout=2) as conn:
                conn.execute("SELECT 1").fetchone()
            self._json(200, {"ok": True})
        except sqlite3.Error:
            self._json(503, {"ok": False})

    def do_POST(self) -> None:
        if self.path != "/api/waitlist":
            self._json(404, {"ok": False})
            return
        origin_values = self.headers.get_all("Origin") or []
        if len(origin_values) != 1 or origin_values[0] not in self.server.config.allowed_origins:
            self._json(403, {"ok": False, "message": "Origem não autorizada."})
            return
        content_types = self.headers.get_all("Content-Type") or []
        if len(content_types) != 1 or content_types[0].split(";", 1)[0].strip().lower() != "application/json":
            self._json(415, {"ok": False, "message": "Envie o formulário em JSON."})
            return
        if self.headers.get("Transfer-Encoding") is not None:
            self._json(400, {"ok": False, "message": "Requisição inválida."})
            return
        lengths = self.headers.get_all("Content-Length") or []
        if len(lengths) != 1:
            self._json(411, {"ok": False, "message": "Tamanho da requisição ausente."})
            return
        try:
            length = int(lengths[0])
        except ValueError:
            self._json(400, {"ok": False, "message": "Tamanho da requisição inválido."})
            return
        if length < 2:
            self._json(400, {"ok": False, "message": "Requisição inválida."})
            return
        if length > MAX_BODY:
            self._json(413, {"ok": False, "message": "Formulário muito grande."})
            return
        if not self.server.limiter.allow(self._client_key()):
            self._json(429, {"ok": False, "message": "Muitas tentativas. Aguarde e tente novamente."})
            return
        try:
            self.connection.settimeout(5)
            raw = self.rfile.read(length)
            if len(raw) != length:
                raise ValidationError("Requisição incompleta.")
            payload = json.loads(raw.decode("utf-8"), object_pairs_hook=no_duplicate_keys)
            # Honeypot submissions receive the ordinary response but are never stored.
            if isinstance(payload, dict) and isinstance(payload.get("website", ""), str) and payload.get("website", "").strip():
                self._json(200, {"ok": True, "message": SUCCESS_MESSAGE})
                return
            name, email, whatsapp = validate_payload(payload)
            save_interest(self.server.config.db_path, name, email, whatsapp)
            self._json(200, {"ok": True, "message": SUCCESS_MESSAGE})
        except (UnicodeDecodeError, json.JSONDecodeError, ValidationError) as exc:
            message = str(exc) if isinstance(exc, ValidationError) else "JSON inválido."
            self._json(400, {"ok": False, "message": message})
        except (sqlite3.Error, OSError, socket.timeout):
            self._json(503, {"ok": False, "message": "Não foi possível registrar agora. Tente novamente."})


def main() -> None:
    host = os.environ.get("WAITLIST_HOST", "127.0.0.1")
    port = int(os.environ.get("WAITLIST_PORT", "18769"))
    db_path = Path(os.environ.get("WAITLIST_DB", "/var/lib/recomeco-waitlist/waitlist.sqlite3"))
    server = WaitlistServer((host, port), AppConfig(db_path=db_path))
    server.serve_forever(poll_interval=0.5)


if __name__ == "__main__":
    main()
