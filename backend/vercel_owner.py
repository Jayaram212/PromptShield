"""Private Vercel deployment. Run python -m backend.vercel_owner locally to make the one owner setting."""
import base64
import getpass
import hashlib
import hmac
import json
import os
import re
import secrets
import sys
import time
from collections import OrderedDict

COOKIE = "__Host-ps_owner"
TTL = 7200
ATTEMPTS = OrderedDict()


def _b64(data):
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


def _derive(email, password, salt):
    # Same v1 record as the PromptShield Vercel launcher.
    material = json.dumps([email.strip().lower(), password], ensure_ascii=False, separators=(",", ":"))
    return hashlib.scrypt(material.encode(), salt=salt, n=32768, r=8, p=3, dklen=32, maxmem=64 * 1024 * 1024)


def make_owner(email, password):
    email = email.strip()
    if len(email) > 254 or not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
        raise ValueError("Enter a valid owner email.")
    if not 14 <= len(password) <= 200 or any(c in password for c in "\r\n\0"):
        raise ValueError("Use 14 to 200 characters for your new PromptShield password.")
    salt = secrets.token_bytes(16)
    return "v1." + _b64(salt + _derive(email, password, salt) + secrets.token_bytes(32))


def _setup():
    if not sys.stdin.isatty():
        raise SystemExit("Run this command from an interactive terminal.")
    print("Choose your private email login. Use a NEW password only for PromptShield.", file=sys.stderr)
    print("Owner email: ", file=sys.stderr, end="", flush=True)
    email = input()
    password = getpass.getpass("New PromptShield password (14-200 characters, hidden): ")
    if password != getpass.getpass("Repeat password: "):
        raise SystemExit("Passwords did not match. Run the command again.")
    try:
        value = make_owner(email, password)
    except ValueError as exc:
        raise SystemExit(str(exc)) from None
    print("\nCopy only the v1. line into Vercel as PROMPTSHIELD_OWNER (Sensitive, Production).", file=sys.stderr)
    print("Keep it secret. Never put this setting in Git or chat.", file=sys.stderr)
    print(value)


if __name__ == "__main__":
    _setup()
    raise SystemExit(0)


def _sign(key, host, value):
    return _b64(hmac.digest(key, (host + "\n" + value).encode(), "sha256"))


def _valid(token, key, host):
    if not re.fullmatch(r"\d{10}\.[\w-]{22}\.[\w-]{43}", token, flags=re.ASCII):
        return False
    data, sig = token.rsplit(".", 1)
    now = int(time.time())
    return now < int(data[:10]) <= now + TTL and hmac.compare_digest(sig, _sign(key, host, data))


def _limited(request, group="login", limit=8):
    # Per-instance throttle. Vercel firewall limits can provide a deployment-wide limit.
    key = (request.headers.get("x-vercel-forwarded-for") or
           request.headers.get("x-forwarded-for") or
           (request.client.host if request.client else "unknown")).split(",")[0].strip()
    key = (group, key)
    now = time.monotonic()
    cutoff, n = ATTEMPTS.get(key, (0, 0))
    if now >= cutoff:
        cutoff, n = now + 60, 0
    ATTEMPTS[key] = (cutoff, n + 1)
    if len(ATTEMPTS) > 1024:
        ATTEMPTS.popitem(last=False)
    return n >= limit


def setting():
    value = os.getenv("PROMPTSHIELD_OWNER", "").strip()
    if not re.fullmatch(r"v1\.[a-zA-Z0-9_-]{107}", value):
        return None
    record = base64.urlsafe_b64decode(value[3:] + "=")
    return record[:16], record[16:48], record[48:]


def issue(record, host, email, password):
    """Issue an owner cookie only after verifying the independent owner credential."""
    salt, verifier, key = record
    if not hmac.compare_digest(_derive(email, password, salt), verifier):
        return None
    data = str(int(time.time()) + TTL) + "." + secrets.token_urlsafe(16)
    return data + "." + _sign(key, host, data)
