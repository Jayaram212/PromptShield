"""Owner and customer sessions share a scanner, never credentials or privileges."""
from pathlib import Path
import re
from urllib.parse import parse_qs

from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, PlainTextResponse, RedirectResponse
from starlette.concurrency import run_in_threadpool

from backend import public_scanner, auth_pages, customers, vercel_owner as owner

GET = {"GET", "HEAD"}
PUBLIC = {"/signin", "/signup", "/check-email", "/resend-verification", "/forgot-password", "/reset-sent"}
POST = {"/signin", "/signup", "/resend-verification", "/forgot-password"}
LOGIN = "Email or password didn’t match. Try again."
UNAVAILABLE = "Sign-in is temporarily unavailable. Please try again shortly."
LIMIT = "Too many attempts. Please wait a minute and try again."
ASSETS = {
    "/auth-assets/access.css": ("access.css", "text/css"),
    "/auth-assets/access.js": ("access.js", "application/javascript"),
    "/auth-assets/brand.svg": ("assets/brand.svg", "image/svg+xml"),
    "/auth-assets/sans.ttf": ("assets/DMSans_400Regular.ttf", "font/ttf"),
    "/auth-assets/bold.ttf": ("assets/DMSans_700Bold.ttf", "font/ttf"),
    "/auth-assets/mono.ttf": ("assets/DMMono_400Regular.ttf", "font/ttf"),
}


def _cookie(response, name, token, seconds):
    response.set_cookie(name, token, max_age=seconds, path="/", secure=True, httponly=True, samesite="lax")


def _clear(response):
    for name in (customers.COOKIE, owner.COOKIE):
        response.delete_cookie(name, path="/", secure=True, httponly=True, samesite="lax")
    return response


async def _form(request, path):
    if request.headers.get("content-type", "").partition(";")[0].strip() != "application/x-www-form-urlencoded":
        raise ValueError
    body = bytearray()
    async for part in request.stream():
        if len(body) + len(part) > 4096:
            raise ValueError
        body.extend(part)
    data = parse_qs(body.decode(), strict_parsing=True, keep_blank_values=True, max_num_fields=3, errors="strict")
    expected = {"email"}
    if path != "/forgot-password":
        expected.add("password")
    if path == "/signup":
        expected.add("confirm")
    if set(data) != expected or any(len(v) != 1 for v in data.values()):
        raise ValueError
    return {name: values[0] for name, values in data.items()}


async def _auth_post(request, path, host, provider, record, page):
    if request.headers.get("origin") != "https://" + host:
        return PlainTextResponse("Use the form on this site.", 403)
    if path in {"/signout", "/_owner/logout"}:
        return _clear(RedirectResponse("/", 303))
    if path in POST and not provider:
        # A stale customer form must never become an owner sign-in attempt.
        return page(path, status=503)
    is_owner = path == "/_owner/login"
    if not ((is_owner and record) or (provider and path in POST)):
        return PlainTextResponse("Method not allowed.", 405)
    view = "/owner" if is_owner else path
    mail = path in {"/signup", "/resend-verification", "/forgot-password"}
    if owner._limited(request, "mail" if mail else view, 5 if mail else 8):
        return page(view, LIMIT, 429)
    try:
        fields = await _form(request, path)
    except (ValueError, UnicodeError):
        return page(view, "Please complete the form and try again.", 400)
    email = fields["email"].strip().lower()
    password = fields.get("password", "")
    if len(email) > 254 or not re.fullmatch(r"[^\s@\x00-\x1f]+@[^\s@\x00-\x1f]+\.[^\s@\x00-\x1f]+", email):
        return page(view, "Enter a valid email address.", 400)
    if path != "/forgot-password" and (not password or len(password) > 200 or "\0" in password):
        return page(view, "Enter your password.", 400)
    if is_owner:
        token = await run_in_threadpool(owner.issue, record, host, email, password)
        if not token:
            return page(view, LOGIN, 401)
        response = RedirectResponse("/scanner", 303)
        response.delete_cookie(customers.COOKIE, path="/", secure=True, httponly=True, samesite="lax")
        _cookie(response, owner.COOKIE, token, owner.TTL)
        return response

    try:
        if path == "/signup":
            if not 12 <= len(password) <= 128:
                return page(view, "Use a password with 12 to 128 characters.", 400)
            if password != fields["confirm"]:
                return page(view, "Your passwords don’t match. Please enter them again.", 400)
            await provider.create(email, password)
            return RedirectResponse("/check-email", 303)
        if path == "/forgot-password":
            await provider.reset(email)
            return RedirectResponse("/reset-sent", 303)
        resend = path == "/resend-verification"
        token, seconds = await provider.authenticate(email, password, resend)
        if token is None:
            return RedirectResponse("/check-email", 303)
        response = RedirectResponse("/scanner", 303)
        response.delete_cookie(owner.COOKIE, path="/", secure=True, httponly=True, samesite="lax")
        _cookie(response, customers.COOKIE, token, seconds)
        return response
    except customers.Rejected as exc:
        if str(exc) in {"QUOTA_EXCEEDED", "TOO_MANY_ATTEMPTS_TRY_LATER", "RESET_PASSWORD_EXCEED_LIMIT"}:
            return page(view, LIMIT, 429)
        if str(exc) in {"WEAK_PASSWORD", "PASSWORD_DOES_NOT_MEET_REQUIREMENTS"}:
            return page(view, "Try a stronger passphrase with numbers and symbols.", 400)
        if str(exc) == "INVALID_EMAIL":
            return page(view, "Enter a valid email address.", 400)
        return page(view, LOGIN, 401)
    except customers.Unavailable:
        return page(view, "We couldn’t complete this request. Please try again shortly.", 503)


async def dispatch(request, call_next, web):
    path, method = request.url.path, request.method
    host = request.headers.get("host", "").lower()
    if not re.fullmatch(r"[a-z0-9.-]+(?::[0-9]+)?", host):
        return PlainTextResponse("Invalid host.", 400)
    if method in GET and path in ASSETS:
        filename, mime = ASSETS[path]
        directory = web if filename.startswith("assets/") else Path(__file__).parent
        return FileResponse(directory / filename, media_type=mime)

    record = owner.setting()
    provider, issues = customers.configuration()

    def page(view, error="", status=200):
        return auth_pages.render(view, bool(provider), bool(record), error, status, issues=issues)

    if method == "POST":
        return await _auth_post(request, path, host, provider, record, page)
    if method not in GET:
        return PlainTextResponse("Method not allowed.", 405)
    if path in PUBLIC:
        if provider:
            return page(path)
        # Never display 'Check your inbox' or redirect to a different login when
        # the customer provider is unavailable.
        return page(path if path in POST else "/setup", status=503)
    if not provider and not record:
        if path in {"/scanner", "/index.html", "/owner"}:
            return page("/setup", status=503)
        return PlainTextResponse("Accounts are not configured.", 503)
    if path == "/owner" and record:
        return page(path)
    if path == "/owner":
        return RedirectResponse("/", 303)

    home = path in {"/scanner", "/index.html"}
    uid = None
    profile = None
    if record and owner._valid(request.cookies.get(owner.COOKIE, ""), record[2], host):
        profile = "owner"
    elif provider and customers.COOKIE in request.cookies:
        token = request.cookies[customers.COOKIE]
        try:
            account = await provider.identify(token)
            if account and account.verified and ((not home and path != "/policy.js") or await provider.active(token, account)):
                profile = provider.profile(account)
                uid = account.uid
        except customers.Unavailable:
            return page("/signin", UNAVAILABLE, 503) if home else PlainTextResponse(UNAVAILABLE, 503)
    if not profile:
        if not home:
            return PlainTextResponse("Sign in first.", 401)
        response = page("/signin" if provider else "/owner")
        if any(name in request.cookies for name in (owner.COOKIE, customers.COOKIE)):
            return _clear(response)
        return response

    if not (web / "index.html").is_file() or not (web / "policy.js").is_file():
        return PlainTextResponse("Scanner files missing. Deploy with dist/ included.", 503)
    if home:
        # Only the fixed owner label or a hex digest is interpolated, never a raw email.
        html = (web / "index.html").read_text(encoding="utf-8")
        html = html.replace('<html lang="en">', f'<html lang="en" data-ps-account="{profile}">', 1)
        html = html.replace("form-action 'none'", "form-action 'self'").replace('content="no-referrer"', 'content="same-origin"')
        html = html.replace('href="#scanner"><img', 'href="/"><img',1)
        html = html.replace('<div class="tools">', '<div class="tools"><form method="post" action="/signout"><button class="btn light">Sign out</button></form>', 1)
        return HTMLResponse(html)
    if path == "/api/health":
        return JSONResponse({"status": "ok", "policy": "static"})
    if path == "/policy.js":
        managed = public_scanner.team_policy(uid,profile=="owner")
        if managed is not None:
            return managed
        return FileResponse(web / "policy.js", media_type="application/javascript")
    return await call_next(request)
