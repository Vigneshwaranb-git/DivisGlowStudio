"""Time-based one-time passwords (RFC 6238, HMAC-SHA1, 6 digits, 30 s), compatible with Google Authenticator,
Microsoft Authenticator, Authy and 1Password. Standard library only. Also recovery codes for a lost phone.

Replay protection: `verify` takes the last accepted time step and refuses anything not newer, so a code that was
just used (or shoulder-surfed) cannot be used again.
"""

import base64
import hashlib
import hmac
import secrets
import struct
import time
from urllib.parse import quote

PERIOD = 30
DIGITS = 6


def new_secret() -> str:
    return base64.b32encode(secrets.token_bytes(20)).decode().rstrip("=")


def _key(secret: str) -> bytes:
    return base64.b32decode(secret.upper() + "=" * (-len(secret) % 8))


def code_at(secret: str, step: int) -> str:
    mac = hmac.new(_key(secret), struct.pack(">Q", step), hashlib.sha1).digest()
    offset = mac[-1] & 0x0F
    value = (struct.unpack(">I", mac[offset : offset + 4])[0] & 0x7FFFFFFF) % 10**DIGITS
    return f"{value:0{DIGITS}d}"


def current_step(now: float | None = None) -> int:
    return int((time.time() if now is None else now) // PERIOD)


def verify(
    secret: str,
    code: str,
    *,
    last_step: int | None = None,
    now: float | None = None,
    window: int = 1,
) -> int | None:
    """Return the matched time step (store it as `last_step`), or None. Tolerates +-`window` steps of clock drift."""
    code = "".join(ch for ch in code if ch.isdigit())
    if len(code) != DIGITS:
        return None
    cur = current_step(now)
    for step in range(cur - window, cur + window + 1):
        if last_step is not None and step <= last_step:
            continue
        if hmac.compare_digest(code_at(secret, step), code):
            return step
    return None


def otpauth_uri(secret: str, account: str, issuer: str) -> str:
    label = quote(f"{issuer}:{account}")
    return f"otpauth://totp/{label}?secret={secret}&issuer={quote(issuer)}&algorithm=SHA1&digits={DIGITS}&period={PERIOD}"


# --- recovery codes -----------------------------------------------------------------------------------


def _normalise(code: str) -> str:
    return "".join(ch for ch in code.lower() if ch.isalnum())


def hash_recovery(code: str) -> str:
    return hashlib.sha256(_normalise(code).encode()).hexdigest()


def new_recovery_codes(n: int = 8) -> list[str]:
    """Shown to the user once, e.g. 'a1b2c-3d4e5'. Only their hashes are stored."""
    return [f"{(h := secrets.token_hex(5))[:5]}-{h[5:]}" for _ in range(n)]


def consume_recovery(hashes: list[str] | None, code: str) -> list[str] | None:
    """The remaining hashes with this code removed, or None when it does not match any."""
    target = hash_recovery(code)
    for i, h in enumerate(hashes or []):
        if hmac.compare_digest(h, target):
            return [x for j, x in enumerate(hashes or []) if j != i]
    return None
