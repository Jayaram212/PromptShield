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
from urllib.parse import parse_qs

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


def _login(message="", code=200):
    from fastapi.responses import HTMLResponse
    # Messages are fixed, never derived from submitted text.
    return HTMLResponse("""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Sign in | PromptShield</title>
<style>
*{box-sizing:border-box}body{margin:0;display:grid;place-items:center;min-height:100vh;font:16px/1.5 system-ui,sans-serif;background:#f7f8fc;color:#191c30}
main{width:min(92%,405px);padding:32px;background:white;border:1px solid #dce0ed;border-radius:18px;box-shadow:0 12px 38px #1619310a}
strong{color:#6041db;letter-spacing:-.04em;font-size:20px}h1{font-size:28px;margin:16px 0 8px;letter-spacing:-.04em}p{color:#535a73}
label{font-weight:600}button,input{width:100%;font:inherit;border-radius:9px;border:1px solid #cdd2e1;padding:11px 12px;margin:.35rem 0 1rem}
button{cursor:pointer;background:#6041db;color:white;border:0;font-weight:600;margin-bottom:0}
[role=alert]{color:#9a213e}small{display:block;margin-top:16px;color:#535a73}
</style></head><body><main><strong>PromptShield</strong><h1>Sign in</h1><p>Access your private code scanner.</p>""" +
        ('<p role="alert">' + message + '</p>' if message else '') + """
<form method="post" action="/_owner/login"><label>Email address<input autocomplete="username" type="email" name="email" maxlength="254" required></label>
<label>PromptShield password<input type="password" name="password" maxlength="200" autocomplete="current-password" required></label>
<button>Sign in</button></form><small>Owner access only. Your code is scanned locally.</small></main></body></html>""", status_code=code)


def _limited(request):
    # Per-instance throttle. Vercel firewall limits can provide a deployment-wide limit.
    key = (request.headers.get("x-vercel-forwarded-for") or
           request.headers.get("x-forwarded-for") or
           (request.client.host if request.client else "unknown")).split(",")[0].strip()
    now = time.monotonic()
    cutoff, n = ATTEMPTS.get(key, (0, 0))
    if now >= cutoff:
        cutoff, n = now + 60, 0
    ATTEMPTS[key] = (cutoff, n + 1)
    if len(ATTEMPTS) > 1024:
        ATTEMPTS.popitem(last=False)
    return n >= 8


async def dispatch(request, call_next, web):
    from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse, RedirectResponse
    from starlette.concurrency import run_in_threadpool

    setting = os.getenv("PROMPTSHIELD_OWNER", "").strip()
    if not re.fullmatch(r"v1\.[a-zA-Z0-9_-]{107}", setting):
        return PlainTextResponse("Private scanner locked. Configure PROMPTSHIELD_OWNER and redeploy.", 503)
    record = base64.urlsafe_b64decode(setting[3:] + "=")
    salt, verifier, key = record[:16], record[16:48], record[48:]
    host = request.headers.get("host", "").lower()
    if not re.fullmatch(r"[a-z0-9.-]+(?::[0-9]+)?", host):
        return PlainTextResponse("Invalid host.", 400)
    path = request.url.path
    if request.method == "POST" and path in ("/_owner/login", "/_owner/logout"):
        if request.headers.get("origin") != "https://" + host:
            return PlainTextResponse("Use the sign-in page on this host.", 403)
        response = RedirectResponse("/", 303)
        if path == "/_owner/logout":
            response.delete_cookie(COOKIE, path="/", secure=True, httponly=True, samesite="lax")
            return response
        if _limited(request):
            return _login("Please wait one minute and retry.", 429)
        if request.headers.get("content-type", "").split(";")[0] != "application/x-www-form-urlencoded":
            return PlainTextResponse("Invalid form.", 400)
        body = bytearray()
        async for chunk in request.stream():
            if len(body) + len(chunk) > 4096:
                return PlainTextResponse("Form too large.", 413)
            body.extend(chunk)
        try:
            form = parse_qs(body.decode("utf-8"), max_num_fields=3)
            email, password = form["email"][0], form["password"][0]
        except (UnicodeError, ValueError, KeyError):
            return _login("Enter your email and password.", 400)
        candidate = await run_in_threadpool(_derive, email, password, salt)
        if not hmac.compare_digest(candidate, verifier):
            return _login("Email or password did not match.", 401)
        data = str(int(time.time()) + TTL) + "." + secrets.token_urlsafe(16)
        response.set_cookie(COOKIE, data + "." + _sign(key, host, data), max_age=TTL,
                            secure=True, httponly=True, samesite="lax", path="/")
        return response
    if request.method not in {"GET", "HEAD"}:
        return PlainTextResponse("Method not allowed.", 405)
    if not _valid(request.cookies.get(COOKIE, ""), key, host):
        return _login() if path in ("/", "/index.html") else PlainTextResponse("Sign in first.", 401)
    if not (web / "index.html").is_file() or not (web / "policy.js").is_file():
        return PlainTextResponse(
            "Scanner files missing. Deploy from the repository root with dist/ included.", 503
        )
    if path in ("/", "/index.html"):
        page = (web / "index.html").read_text(encoding="utf-8")
        page = page.replace("form-action 'none'", "form-action 'self'").replace('content="no-referrer"', 'content="same-origin"')
        page = page.replace('<div class="tools">', '<div class="tools"><form method="post" action="/_owner/logout"><button class="btn light">Sign out</button></form>', 1)
        return HTMLResponse(page)
    # Use the packaged field policy on serverless hosts, never a writable local SQLite file.
    if path == "/policy.js":
        from fastapi.responses import FileResponse
        return FileResponse(web / "policy.js", media_type="application/javascript")
    if path == "/api/health":
        return JSONResponse({"status": "ok", "policy": "static"})
    return await call_next(request)
