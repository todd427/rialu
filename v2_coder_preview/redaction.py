"""
v2_coder_preview/redaction.py — Bounded output buffers and secret/URL/sentinel
redaction for untrusted coder stdout/stderr, logs, and serialized receipts.

Stdlib-only. Never logs or returns raw secrets, device codes, or callback URLs.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import re
from typing import Any, Iterable, Mapping

REDACTED_SENTINEL = "[REDACTED]"

FORBIDDEN_SECRET_KEYS: frozenset[str] = frozenset({
    "secret",
    "raw_secret",
    "token",
    "access_token",
    "refresh_token",
    "id_token",
    "api_key",
    "apikey",
    "password",
    "passwd",
    "private_key",
    "authorization",
    "cookie",
    "cookies",
    "device_code",
    "user_code",
    "verification_code",
    "auth_code",
    "challenge_code",
    "challenge_url",
    "verification_uri",
    "verification_uri_complete",
    "login_url",
    "callback_url",
    "raw_prompt",
    "env_dump",
    "credential",
    "credentials",
})

_FORBIDDEN_KEY_SUBSTRINGS: tuple[str, ...] = (
    "secret",
    "password",
    "passwd",
    "token",
    "api_key",
    "apikey",
    "private_key",
    "cookie",
    "device_code",
    "verification_code",
    "auth_code",
    "challenge_code",
    "challenge_url",
    "login_url",
    "callback_url",
)

# Regex rules: (category, compiled pattern)
_SECRET_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "private_key_block",
        re.compile(
            r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z0-9 ]*PRIVATE KEY-----",
            re.MULTILINE,
        ),
    ),
    (
        "bearer_header",
        re.compile(r"(?i)(authorization\s*:\s*bearer\s+)[^\s\"',;]+"),
    ),
    (
        "basic_auth_header",
        re.compile(r"(?i)(authorization\s*:\s*basic\s+)[A-Za-z0-9+/=._~-]+"),
    ),
    (
        "auth_header_generic",
        re.compile(r"(?i)(authorization\s*:\s*(?:token|apikey|digest|negotiate|aws4-hmac-sha256)\s+)[^\r\n,;\"']+"),
    ),
    (
        "cookie_header",
        re.compile(r"(?i)((?:set-)?cookie\s*:\s*)[^\r\n]+"),
    ),
    (
        "url_userinfo",
        re.compile(
            r"(?i)((?:https?|ftps?|ssh|git|postgres(?:ql)?|mysql|redis|amqp)://)([^/\s@\"'<>]+:[^/\s@\"'<>]+)(@)"
        ),
    ),
    (
        "bearer_token",
        re.compile(r"(?i)\b(bearer\s+)[A-Za-z0-9._~+/=-]{8,}"),
    ),
    (
        "provider_api_key",
        re.compile(
            r"\b(?:sk-ant-[A-Za-z0-9_-]{8,}|sk-proj-[A-Za-z0-9_-]{8,}|sk-[A-Za-z0-9_-]{12,}|AIza[0-9A-Za-z_-]{16,}|gh[pousr]_[A-Za-z0-9]{16,}|xox[baprs]-[A-Za-z0-9-]{10,}|mmx_[A-Za-z0-9_-]{10,}|taisce_raw_[A-Za-z0-9_-]{6,})\b"
        ),
    ),
    (
        "sensitive_url",
        re.compile(
            r"https?://[^\s\"'<>]*?(?:[?&](?:code|token|access_token|refresh_token|state|device_code|user_code|oauth_token|key|secret)=[^\s\"'<>&#]+|/(?:oauth|device|login|authorize|callback)[^\s\"'<>]*\?[^\s\"'<>]+)",
            re.IGNORECASE,
        ),
    ),
    (
        "kv_secret",
        re.compile(
            r"(?i)\b((?:api_?key|access_?token|refresh_?token|auth_?token|secret|password|passwd|device_?code|user_?code|verification_?code|auth_?code|session_?token|client_?secret)\s*[:=]\s*)(?:\"[^\"]*\"|'[^']*'|[^\s,;\"']+)"
        ),
    ),
    (
        "device_code_phrase",
        re.compile(
            r"(?i)((?:enter|one-time|verification|device)\s+code\s*[:=]?\s*)([A-Z0-9]{4,6}-[A-Z0-9]{4,6})"
        ),
    ),
)


@dataclass
class RedactionResult:
    """Result of redacting text without ever retaining raw matched secrets."""

    text: str
    redaction_count: int
    categories: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "text": self.text,
            "redaction_count": self.redaction_count,
            "categories": list(self.categories),
        }


class Redactor:
    """Deterministic redactor for stdout/stderr, logs, and structured payloads."""

    def __init__(self, extra_sentinels: Iterable[str] = ()) -> None:
        cleaned = sorted(
            {s for s in extra_sentinels if isinstance(s, str) and len(s) >= 4},
            key=len,
            reverse=True,
        )
        self._sentinels: tuple[str, ...] = tuple(cleaned)

    @property
    def sentinel_count(self) -> int:
        return len(self._sentinels)

    def redact_text(self, text: str) -> RedactionResult:
        if not text:
            return RedactionResult(text="", redaction_count=0, categories=())

        out = text
        count = 0
        cats: list[str] = []

        # 1. Exact sentinel literal scrubbing (longest-first to avoid partial leaks)
        for sentinel in self._sentinels:
            if sentinel in out:
                occurrences = out.count(sentinel)
                out = out.replace(sentinel, REDACTED_SENTINEL)
                count += occurrences
                if "sentinel" not in cats:
                    cats.append("sentinel")

        # 2. Pattern-based redaction
        for category, pattern in _SECRET_PATTERNS:
            if category in (
                "bearer_header",
                "basic_auth_header",
                "auth_header_generic",
                "cookie_header",
                "bearer_token",
                "kv_secret",
                "device_code_phrase",
            ):
                out, n = pattern.subn(rf"\g<1>{REDACTED_SENTINEL}", out)
            elif category == "url_userinfo":
                out, n = pattern.subn(rf"\g<1>{REDACTED_SENTINEL}\g<3>", out)
            else:
                out, n = pattern.subn(REDACTED_SENTINEL, out)
            if n > 0:
                count += n
                if category not in cats:
                    cats.append(category)

        return RedactionResult(text=out, redaction_count=count, categories=tuple(cats))

    def contains_secret(self, text: str) -> bool:
        """Return True if text contains any configured sentinel or secret pattern."""
        if not text:
            return False
        return self.redact_text(text).redaction_count > 0

    def _is_forbidden_key(self, key: str) -> bool:
        low = key.strip().lower()
        if low in FORBIDDEN_SECRET_KEYS:
            return True
        # Explicitly permit safe metadata reference fields ending in _ref, _count, _state, _status, _method, _url (only public docs)
        if low in {
            "account_ref",
            "credential_ref",
            "taisce_ref",
            "vault_ref",
            "auth_state",
            "auth_status",
            "auth_method",
            "public_docs_url",
            "docs_url",
            "token_metrics",
            "input_tokens",
            "output_tokens",
            "cached_tokens",
            "total_tokens",
            "redaction_count",
            "redacted_categories",
            "synthetic_challenge_ref",
        }:
            return False
        return any(sub in low for sub in _FORBIDDEN_KEY_SUBSTRINGS)

    def sanitize_mapping(self, data: Mapping[str, Any]) -> tuple[dict[str, Any], int, tuple[str, ...]]:
        """Deep-sanitize a mapping: replace forbidden keys and redact string values."""
        total_redactions = 0
        cats: list[str] = []

        def _walk(obj: Any) -> Any:
            nonlocal total_redactions
            if isinstance(obj, Mapping):
                clean: dict[str, Any] = {}
                for k, v in obj.items():
                    ks = str(k)
                    if self._is_forbidden_key(ks):
                        clean[ks] = REDACTED_SENTINEL
                        total_redactions += 1
                        if "forbidden_key" not in cats:
                            cats.append("forbidden_key")
                    else:
                        clean[ks] = _walk(v)
                return clean
            if isinstance(obj, list):
                return [_walk(item) for item in obj]
            if isinstance(obj, tuple):
                return [_walk(item) for item in obj]
            if isinstance(obj, str):
                res = self.redact_text(obj)
                total_redactions += res.redaction_count
                for c in res.categories:
                    if c not in cats:
                        cats.append(c)
                return res.text
            return obj

        sanitized = _walk(data)
        return sanitized, total_redactions, tuple(cats)


@dataclass
class BoundedBuffer:
    """Bounded line/byte buffer for untrusted subprocess stdout/stderr capture."""

    max_bytes: int = 65536
    max_lines: int = 500
    max_line_bytes: int = 8192
    _lines: list[str] = field(default_factory=list, init=False, repr=False)
    _stored_bytes: int = field(default=0, init=False, repr=False)
    dropped_lines: int = field(default=0, init=False)
    dropped_bytes: int = field(default=0, init=False)
    truncated_lines: int = field(default=0, init=False)
    total_lines_seen: int = field(default=0, init=False)
    total_bytes_seen: int = field(default=0, init=False)

    def __post_init__(self) -> None:
        if self.max_bytes <= 0 or self.max_lines <= 0 or self.max_line_bytes <= 0:
            raise ValueError("BoundedBuffer limits must be strictly positive")

    def append_line(self, line: str) -> bool:
        """Append one line if within limits; returns True if retained, False if dropped."""
        raw_bytes = line.encode("utf-8", errors="replace")
        self.total_lines_seen += 1
        self.total_bytes_seen += len(raw_bytes)

        clipped = line
        if len(raw_bytes) > self.max_line_bytes:
            clipped = raw_bytes[: self.max_line_bytes].decode("utf-8", errors="ignore") + "…[LINE_TRUNCATED]"
            self.truncated_lines += 1

        clipped_bytes = len(clipped.encode("utf-8", errors="replace"))
        if len(self._lines) >= self.max_lines or (self._stored_bytes + clipped_bytes) > self.max_bytes:
            self.dropped_lines += 1
            self.dropped_bytes += len(raw_bytes)
            return False

        self._lines.append(clipped)
        self._stored_bytes += clipped_bytes
        return True

    @property
    def truncated(self) -> bool:
        return self.dropped_lines > 0 or self.truncated_lines > 0

    @property
    def lines(self) -> tuple[str, ...]:
        return tuple(self._lines)

    @property
    def stored_bytes(self) -> int:
        return self._stored_bytes

    def summary(self) -> dict[str, Any]:
        return {
            "max_bytes": self.max_bytes,
            "max_lines": self.max_lines,
            "max_line_bytes": self.max_line_bytes,
            "stored_lines": len(self._lines),
            "stored_bytes": self._stored_bytes,
            "total_lines_seen": self.total_lines_seen,
            "total_bytes_seen": self.total_bytes_seen,
            "dropped_lines": self.dropped_lines,
            "dropped_bytes": self.dropped_bytes,
            "truncated_lines": self.truncated_lines,
            "truncated": self.truncated,
        }
