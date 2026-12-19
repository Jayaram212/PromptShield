"""Firebase Email/Password via Identity Toolkit, with server-side ID token verification.

Only account operations use this module. The scanner runs in the browser.
See https://firebase.google.com/docs/auth/admin/verify-id-tokens
and https://firebase.google.com/docs/reference/rest/auth.
"""
from dataclasses import dataclass
import hashlib
import os
import re
import time

import httpx
import jwt
from cryptography import x509
from cryptography.hazmat.primitives.asymmetric.rsa import RSAPublicKey


COOKIE = "__Host-ps_customer"
API = "https://identitytoolkit.googleapis.com/v1/accounts:"
CERTS = "https://www.googleapis.com/robot/v1/metadata/x509/securetoken@system.gserviceaccount.com"
# Only public keys are cached, never account data, passwords or tokens.
_public_keys = {}
_refresh_at = 0.0
_next_retry = 0.0


class Unavailable(Exception):
    """Configuration, network or provider failure. Never render the response body."""


class Rejected(Exception):
    """Expected account error identified by a short provider code."""


@dataclass(frozen=True)
class Account:
    uid: str
    verified: bool
    expires: int
    auth_time: int


def _web_value(name, field):
    """Allow a raw value, a quoted value or one matching Firebase Config line."""
    raw = os.getenv(name, "").strip()
    # Never interpret a script or search a multi-project blob for a usable value.
    if not raw or len(raw) > 256:
        return raw
    value = raw.removesuffix(",").strip()
    if ":" in value:
        label, value = value.split(":", 1)
        if label.strip() not in (field, '"' + field + '"', "'" + field + "'"):
            return raw
        value = value.strip()
    if len(value) >= 2 and value[0] in ('"', "'") and value[-1] == value[0]:
        value = value[1:-1].strip()
    return value


def configuration():
    """Return the provider or safe, fixed diagnostics. Never include setting values."""
    project = _web_value("FIREBASE_PROJECT_ID", "projectId")
    api_key = _web_value("FIREBASE_WEB_API_KEY", "apiKey")
    issues = []
    if not project:
        issues.append("FIREBASE_PROJECT_ID is missing. Copy projectId from your Firebase web app.")
    elif not re.fullmatch(r"[a-z][a-z0-9-]{4,28}[a-z0-9]", project):
        issues.append("FIREBASE_PROJECT_ID has an invalid format. Use the lowercase projectId from Config.")
    if not api_key:
        issues.append("FIREBASE_WEB_API_KEY is missing. Copy apiKey from your Firebase web app.")
    elif not re.fullmatch(r"AIza[A-Za-z0-9_-]{35}", api_key):
        issues.append("FIREBASE_WEB_API_KEY has an invalid format. Check that apiKey starts with AIza and has 39 characters.")
    return (None, tuple(issues)) if issues else (Firebase(project, api_key), ())


async def keys_for(kid):
    global _public_keys, _refresh_at, _next_retry
    now = time.monotonic()
    if now < _refresh_at and (kid in _public_keys or now < _next_retry):
        return _public_keys
    if now < _next_retry:
        raise Unavailable()
    # Avoid fetching repeatedly for unknown key IDs once the cache is warm.
    if now < _refresh_at:
        _next_retry = now + 20
    try:
        async with httpx.AsyncClient(timeout=6, trust_env=False) as client:
            response = await client.get(CERTS)
        response.raise_for_status()
        source = response.json()
        if not isinstance(source, dict) or not source:
            raise Unavailable()
        loaded = {}
        for key_id, pem in source.items():
            key = x509.load_pem_x509_certificate(pem.encode("ascii")).public_key()
            if isinstance(key, RSAPublicKey):
                loaded[key_id] = key
        if not loaded:
            raise Unavailable()
        match = re.search(r"max-age=(\d+)", response.headers.get("cache-control", ""))
        ttl = min(int(match[1]), 21600) if match else 300
        _public_keys, _refresh_at = loaded, now + ttl
        _next_retry = now + min(ttl, 20)
        return loaded
    except (httpx.HTTPError, ValueError, TypeError, AttributeError):
        raise Unavailable() from None


@dataclass(frozen=True, repr=False)
class Firebase:
    project: str
    api_key: str

    async def call(self, operation, body):
        # Never forward a caller-supplied URL or arbitrary form fields.
        if operation not in {"signUp", "signInWithPassword", "sendOobCode", "lookup"}:
            raise Unavailable()
        try:
            async with httpx.AsyncClient(timeout=9, trust_env=False) as client:
                response = await client.post(API + operation, params={"key": self.api_key}, json=body)
            if response.status_code == 429:
                raise Rejected("TOO_MANY_ATTEMPTS_TRY_LATER")
            if response.status_code >= 500:
                raise Unavailable()
            data = response.json()
            if not isinstance(data, dict):
                raise Unavailable()
            if response.status_code != 200 or "error" in data:
                msg = data.get("error", {}).get("message", "").split(" : ", 1)[0]
                if msg in {"EMAIL_EXISTS", "EMAIL_NOT_FOUND", "INVALID_LOGIN_CREDENTIALS",
                           "INVALID_PASSWORD", "INVALID_EMAIL", "WEAK_PASSWORD", "USER_DISABLED",
                           "TOKEN_EXPIRED", "INVALID_ID_TOKEN", "USER_NOT_FOUND",
                           "TOO_MANY_ATTEMPTS_TRY_LATER", "RESET_PASSWORD_EXCEED_LIMIT",
                           "PASSWORD_DOES_NOT_MEET_REQUIREMENTS", "QUOTA_EXCEEDED"}:
                    raise Rejected(msg)
                raise Unavailable()
            return data
        except (httpx.HTTPError, ValueError, TypeError, AttributeError):
            raise Unavailable() from None

    async def identify(self, token):
        """Require Google's signature, this project, a live password sign-in and an email."""
        if not isinstance(token, str) or not 80 <= len(token) <= 3700:
            return None
        try:
            header = jwt.get_unverified_header(token)
            kid = header.get("kid")
            if (header.get("alg") != "RS256" or not isinstance(kid, str)
                    or not re.fullmatch(r"[a-zA-Z0-9_-]{1,128}", kid)):
                return None
            key = (await keys_for(kid)).get(kid)
            if key is None:
                return None
            data = jwt.decode(
                token, key, algorithms=["RS256"], audience=self.project,
                issuer="https://securetoken.google.com/" + self.project,
                options={"strict_aud": True, "require": [
                    "iat", "exp", "auth_time", "sub", "iss", "aud", "email", "firebase"
                ]},
            )
            uid = data["sub"]
            if not isinstance(uid, str) or not 1 <= len(uid) <= 128:
                return None
            if (not isinstance(data["email"], str) or "@" not in data["email"]
                    or data["firebase"].get("sign_in_provider") != "password"
                    or data["firebase"].get("tenant") is not None):
                return None
            if not all(type(data[n]) is int for n in ("auth_time", "iat", "exp")):
                return None
            if not 0 < data["auth_time"] <= data["iat"] <= time.time() < data["exp"]:
                return None
            if data["exp"] - data["iat"] > 3600:
                return None
            return Account(uid, data.get("email_verified") is True, data["exp"], data["auth_time"])
        except (jwt.PyJWTError, ValueError, TypeError, KeyError, AttributeError, OverflowError):
            return None

    async def active(self, token, account):
        """Recheck current verification, revocation and disabled state on scanner entry."""
        try:
            result = await self.call("lookup", {"idToken": token})
            user = result["users"][0]
            return (user["localId"] == account.uid and user.get("emailVerified") is True
                    and not user.get("disabled") and int(user.get("validSince", 0)) <= account.auth_time)
        except (Rejected, IndexError, ValueError, TypeError, KeyError, AttributeError):
            return False

    async def create(self, email, password):
        try:
            data = await self.call("signUp", {"email": email, "password": password, "returnSecureToken": True})
        except Rejected as exc:
            if str(exc) == "EMAIL_EXISTS":
                return
            raise
        token = data.get("idToken")
        identity = await self.identify(token)
        if not identity or identity.uid != data.get("localId"):
            raise Unavailable()
        await self.call("sendOobCode", {"requestType": "VERIFY_EMAIL", "idToken": token})

    async def authenticate(self, email, password, resend=False):
        result = await self.call("signInWithPassword", {
            "email": email, "password": password, "returnSecureToken": True,
        })
        token = result.get("idToken")
        identity = await self.identify(token)
        if not identity or identity.uid != result.get("localId"):
            raise Unavailable()
        if not identity.verified:
            if resend:
                await self.call("sendOobCode", {"requestType": "VERIFY_EMAIL", "idToken": token})
            return None, 0
        if not await self.active(token, identity):
            raise Rejected("INVALID_LOGIN_CREDENTIALS")
        return token, max(0, identity.expires - int(time.time()))

    async def reset(self, email):
        try:
            await self.call("sendOobCode", {"requestType": "PASSWORD_RESET", "email": email})
        except Rejected as exc:
            if str(exc) not in {"EMAIL_NOT_FOUND", "USER_NOT_FOUND", "USER_DISABLED"}:
                raise

    def profile(self, identity):
        return hashlib.sha256((self.project + "/" + identity.uid).encode()).hexdigest()[:32]
