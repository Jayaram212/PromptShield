"""Provider contract and integration tests, with ephemeral keys and no external I/O."""
import os
import secrets
import re
import time
import unittest
from unittest.mock import patch, AsyncMock
import datetime as dt

import httpx
import jwt
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient

from app import app
from backend import customers, vercel_owner as owner

ORIGIN = "https://example.test"
PROJECT = "registration-test"
ENV = {"FIREBASE_PROJECT_ID": PROJECT, "FIREBASE_WEB_API_KEY": "AIza" + "z" * 35,
       "PROMPTSHIELD_OWNER": "", "VERCEL": "1"}
TEST_EMAIL = "person@example.org"


class IdentityService:
    """Act like the minimal Google endpoints used by the app."""
    def __init__(self):
        self.private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        now = dt.datetime.now(dt.timezone.utc)
        name = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, "test.invalid")])
        cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name)
                .serial_number(1).public_key(self.private.public_key())
                .not_valid_before(now - dt.timedelta(minutes=5))
                .not_valid_after(now + dt.timedelta(hours=1)).sign(self.private, hashes.SHA256()))
        self.pem = cert.public_bytes(serialization.Encoding.PEM).decode()
        self.users = {}
        self.outbox = []
        self.requests = []
        self.disabled = False
        self.valid_since = 0
        self.error = ""
        self.issue_as = {}

    def token(self, email=TEST_EMAIL, uid="user1", verified=True, **changes):
        now = int(time.time())
        fields = {"iat": now, "auth_time": now, "exp": now+3600, "email": email, "aud": PROJECT,
                  "iss": "https://securetoken.google.com/" + PROJECT, "email_verified": verified,
                  "sub": uid, "firebase": {"sign_in_provider": "password"}}
        fields.update(changes)
        return jwt.encode(fields, self.private, algorithm="RS256", headers={"kid":"mockkey"})

    async def get(self, url):
        assert url == customers.CERTS
        return httpx.Response(200, request=httpx.Request("GET", url), json={"mockkey": self.pem},
                              headers={"cache-control":"public,max-age=1000"})

    async def post(self, url, params, json):
        assert url.startswith(customers.API)
        assert params == {"key": ENV["FIREBASE_WEB_API_KEY"]}
        op = url.split(":")[-1]
        self.requests.append(op)
        def fail(message):
            return httpx.Response(400, json={"error": {"message": message}})
        if self.error:
            return fail(self.error)
        email = json.get("email")
        if op == "sendOobCode":
            if json["requestType"] == "PASSWORD_RESET":
                if email not in self.users:
                    return fail("EMAIL_NOT_FOUND")
            else:
                assert json["requestType"] == "VERIFY_EMAIL"
                email = self.decode(json["idToken"])["email"]
            self.outbox.append((json["requestType"],email))
            return httpx.Response(200,json={"email":email})
        if op == "lookup":
            claims = self.decode(json["idToken"])
            email = claims["email"]
            if email not in self.users:
                return fail("USER_NOT_FOUND")
            return httpx.Response(200, json={"users":[{
                "localId": self.users[email]["uid"], "emailVerified": self.users[email]["verified"],
                "validSince":str(self.valid_since), "disabled":self.disabled,
            }]})
        assert op in ("signUp","signInWithPassword")
        assert set(json) == {"email","password","returnSecureToken"}
        assert json["returnSecureToken"] is True
        if op == "signUp":
            if email in self.users:
                return fail("EMAIL_EXISTS")
            self.users[email] = {"password":json["password"], "verified":False, "uid":"user"+str(len(self.users)+1)}
        if email not in self.users or json["password"] != self.users[email]["password"]:
            return fail("INVALID_LOGIN_CREDENTIALS")
        user = self.users[email]
        token = self.token(email, user["uid"], user["verified"], **self.issue_as)
        return httpx.Response(200, json={"idToken":token, "localId":user["uid"], "refreshToken":"ignored"})

    def decode(self, token):
        return jwt.decode(token,self.private.public_key(),algorithms=["RS256"],audience=PROJECT)

    def install(self):
        self.hooks = [
            patch.dict(os.environ, ENV),
            patch.object(customers,"_public_keys",{}),
            patch.object(customers,"_refresh_at",0),
            patch.object(customers,"_next_retry",0),
            patch.object(httpx.AsyncClient,"post", self.post),
            patch.object(httpx.AsyncClient,"get", self.get),
        ]
        for hook in self.hooks:
            hook.start()
        owner.ATTEMPTS.clear()
        return self

    def close(self):
        for hook in reversed(self.hooks):
            hook.stop()
        owner.ATTEMPTS.clear()


class Customers(unittest.TestCase):
    def setUp(self):
        self.google = IdentityService().install()
        self.addCleanup(self.google.close)
        self.client = TestClient(app,base_url=ORIGIN,follow_redirects=False)
        self.addCleanup(self.client.close)
        self.password = secrets.token_urlsafe(24)

    def post(self, path, **extra):
        fields = {"email": TEST_EMAIL}
        if path != "/forgot-password":
            fields["password"] = self.password
        if path == "/signup":
            fields["confirm"] = self.password
        fields.update(extra)
        return self.client.post(path, headers={"origin": ORIGIN}, data=fields)

    def verified(self):
        self.assertEqual(self.post("/signup").status_code,303)
        self.google.users[TEST_EMAIL]["verified"] = True
        return self.post("/signin")

    def test_signup_without_owner_key_and_guest_lock(self):
        self.assertIn('href="/signup"',self.client.get("/scanner").text)
        for path in ("/signin","/signup","/forgot-password","/resend-verification","/check-email","/reset-sent"):
            response = self.client.get(path)
            self.assertEqual(response.status_code,200)
            self.assertIn("no-store",response.headers["cache-control"])
            self.assertIn("connect-src 'none'",response.headers["content-security-policy"])
            self.assertNotIn(ENV["FIREBASE_WEB_API_KEY"],response.text)
        for path in ("/app.js","/engine.js","/policy.js","/api/health","/promptshield-extension.zip","/backend/app.py"):
            self.assertEqual(self.client.get(path).status_code,401)
        self.assertEqual(self.post("/_owner/login").status_code,405)

    def test_verify_and_login(self):
        self.assertEqual(self.post("/signup").headers["location"], "/check-email")
        self.assertEqual(self.google.outbox,[("VERIFY_EMAIL",TEST_EMAIL)])
        self.assertNotIn(customers.COOKIE,self.client.cookies)
        self.assertEqual(self.post("/signin").headers["location"],"/check-email")
        self.assertEqual(self.client.get("/app.js").status_code,401)
        self.assertEqual(self.post("/resend-verification").headers["location"],"/check-email")
        self.assertEqual(len(self.google.outbox), 2)
        self.google.users[TEST_EMAIL]["verified"] = True
        result = self.post("/signin")
        self.assertEqual(result.headers["location"],"/scanner")
        for flag in ("HttpOnly","Secure","SameSite=lax","Path=/"):
            self.assertIn(flag,result.headers["set-cookie"])
        self.assertNotIn(owner.COOKIE,self.client.cookies)
        home=self.client.get("/scanner")
        self.assertIn("Code scanner",home.text)
        self.assertNotIn(TEST_EMAIL,home.text)
        self.assertNotIn(self.password,home.text)
        self.assertIn("Sign out",home.text)
        self.assertEqual(self.client.get("/app.js").status_code,200)
        self.assertEqual(self.client.get("/api/health").json()["policy"],"static")
        self.assertEqual(self.client.post("/signout",headers={"Origin":ORIGIN}).status_code,303)
        self.assertNotIn(customers.COOKIE,self.client.cookies)
        self.assertEqual(self.client.get("/engine.js").status_code,401)

    def test_unknown_and_duplicate_responses(self):
        self.assertEqual(self.post("/forgot-password").headers["location"],"/reset-sent")
        self.assertFalse(self.google.outbox)
        self.post("/signup")
        repeat = self.post("/signup")
        self.assertEqual(repeat.headers["location"],"/check-email")
        self.assertEqual(len(self.google.outbox),1)
        self.assertEqual(self.post("/forgot-password").headers["location"],"/reset-sent")
        self.assertEqual(self.google.outbox[-1],("PASSWORD_RESET",TEST_EMAIL))
        self.assertEqual(self.post("/signin",password="wrong").text,
                         self.post("/signin",email="unknown@example.org").text)

    def test_validations_before_provider(self):
        self.assertEqual(self.post("/signup",email="invalid").status_code,400)
        self.assertEqual(self.post("/signup",password="short",confirm="short").status_code,400)
        self.assertEqual(self.post("/signup",confirm="different").status_code,400)
        self.assertEqual(self.post("/signup",role="owner").status_code,400)
        self.assertEqual(self.post("/signin",password="x"*4800).status_code,400)
        self.assertEqual(self.post("/signin",email=["one@example.org","two@example.org"]).status_code,400)
        self.assertFalse(self.google.requests)

    def test_cross_site_and_wrong_methods(self):
        for path in ("/signup","/signin","/forgot-password","/resend-verification","/signout"):
            self.assertEqual(self.client.post(path,headers={"origin":"https://unrelated.example"}).status_code,403)
            self.assertEqual(self.client.post(path).status_code,403)
        self.assertEqual(self.client.put("/signup").status_code,405)
        self.assertEqual(self.client.post("/signup",headers={"origin":ORIGIN},json={}).status_code,400)
        self.assertFalse(self.google.requests)

    def test_provider_failure_is_safe(self):
        self.google.error = "unknown response with sensitive details"
        response=self.post("/signin")
        self.assertEqual(response.status_code,503)
        self.assertNotIn(self.google.error,response.text)
        self.google.error="TOO_MANY_ATTEMPTS_TRY_LATER"
        self.assertEqual(self.post("/signin").status_code,429)
        with patch.object(httpx.AsyncClient, "post", AsyncMock(side_effect=httpx.ConnectTimeout("provider down"))):
            self.assertEqual(self.post("/signup").status_code,503)

    def test_resend_needs_valid_password(self):
        self.post("/signup")
        self.assertEqual(self.post("/resend-verification",password="wrong").status_code,401)
        self.assertEqual(len(self.google.outbox),1)

    def test_mail_throttle(self):
        for _ in range(5):
            self.assertEqual(self.post("/forgot-password").status_code,303)
        self.assertEqual(self.post("/signup").status_code,429)
        self.assertEqual(len(self.google.requests),5)

    def test_signed_tokens_must_be_verified_current_and_from_this_project(self):
        now=int(time.time())
        invalid = [
            self.google.token(verified=False), self.google.token(aud="another-project"),
            self.google.token(iss="https://example.org"), self.google.token(email_verified="true"),
            self.google.token(firebase={"sign_in_provider":"anonymous"}),
            self.google.token(firebase={"sign_in_provider":"password","tenant":"other"}),
            self.google.token(auth_time=now+60), self.google.token(exp=now-2),
            self.google.token(uid=""), "invalid", IdentityService().token(),
        ]
        for token in invalid:
            self.client.cookies.set(customers.COOKIE,token)
            self.assertEqual(self.client.get("/engine.js").status_code,401)

    def test_deactivated_accounts_lose_access_on_reload(self):
        self.verified()
        self.google.disabled=True
        self.assertIn("Welcome back",self.client.get("/scanner").text)
        self.assertNotIn(customers.COOKIE,self.client.cookies)
        self.google.disabled=False
        self.google.valid_since=int(time.time())+5
        self.assertEqual(self.post("/signin").status_code,401)

    def test_profile_separation(self):
        self.verified()
        profile=lambda:re.search('data-ps-account="([a-f0-9]+)"',self.client.get("/scanner").text)[1]
        first=profile()
        second_email="second@example.org"
        self.post("/signup",email=second_email)
        self.google.users[second_email]["verified"]=True
        self.post("/signin",email=second_email)
        self.assertNotEqual(first,profile())
        self.post("/signin")
        self.assertEqual(first,profile())

    def test_owner_and_customer_are_independent(self):
        private=secrets.token_urlsafe(24)
        with patch.dict(os.environ,{"PROMPTSHIELD_OWNER":owner.make_owner(TEST_EMAIL,private)}):
            self.assertIn('href="/owner"',self.client.get("/scanner").text)
            self.verified()
            self.assertEqual(self.post("/_owner/login").status_code,401)
            self.assertNotIn(owner.COOKIE,self.client.cookies)
            self.assertEqual(self.post("/_owner/login",password=private).status_code,303)
            self.assertIn('data-ps-account="owner"',self.client.get("/scanner").text)
            self.assertNotIn(customers.COOKIE,self.client.cookies)
            self.post("/signin")
            self.assertNotIn(owner.COOKIE,self.client.cookies)

    def test_configuration_fails_closed(self):
        with patch.dict(os.environ,{"FIREBASE_PROJECT_ID":""}):
            self.assertEqual(self.client.get("/scanner").status_code,503)
            self.assertEqual(self.client.get("/signup").status_code,503)
            self.assertFalse(self.google.requests)

    def assert_customer_actions(self, html):
        for path, label in (("/signup", "Sign up"), ("/forgot-password", "Forgot password?")):
            self.assertEqual(html.count(f'href="{path}"'), 1)
            link = html.split(f'href="{path}">', 1)[1].split("</a>", 1)[0]
            self.assertIn('<svg ', link)
            self.assertIn('aria-hidden="true"', link)
            self.assertEqual(link.split("</svg>")[-1], label)

    def test_both_sign_in_pages_link_to_customer_forms(self):
        with patch.dict(os.environ, {"PROMPTSHIELD_OWNER": owner.make_owner(TEST_EMAIL, self.password)}):
            for path in ("/scanner", "/owner", "/signin"):
                self.assert_customer_actions(self.client.get(path).text)
            self.assert_customer_actions(self.post("/_owner/login", password="wrong").text)
            for path in ("/signup", "/forgot-password"):
                result = self.client.get(path)
                self.assertEqual(result.status_code, 200)
                self.assertIn(f'<form method="post" action="{path}">', result.text)
                self.assertNotIn("/_owner/login", result.text)
                self.assertNotIn("FIREBASE_WEB_API_KEY", result.text)

    def test_without_provider_links_stay_visible_without_taking_credentials(self):
        record = owner.make_owner(TEST_EMAIL, self.password)
        for record_value in (record, ""):
            with patch.dict(os.environ, {"PROMPTSHIELD_OWNER": record_value, "FIREBASE_WEB_API_KEY": ""}):
                for path in ("/scanner", "/signin", "/owner"):
                    html = self.client.get(path).text
                    self.assert_customer_actions(html)
                    self.assertIn("FIREBASE_WEB_API_KEY is missing", html)
                    self.assertNotIn("FIREBASE_PROJECT_ID", html)
                    self.assertNotIn(record, html)
                for path in ("/signin", "/signup", "/forgot-password", "/resend-verification"):
                    for result in (self.client.get(path), self.post(path)):
                        self.assertEqual(result.status_code, 503)
                        self.assertNotIn("<form", result.text)
                        self.assertNotIn(self.password, result.text)
                        self.assertNotIn("location", result.headers)
                        self.assertNotIn("set-cookie", result.headers)
                for path in ("/reset-sent", "/check-email"):
                    self.assertNotIn("Check your inbox", self.client.get(path).text)
                self.assertIn(self.client.get("/engine.js").status_code, (401, 503))
        self.assertFalse(self.google.requests)

    def test_setting_format_diagnostics_never_echo_supplied_values(self):
        for name, value in (("FIREBASE_PROJECT_ID", "123456798765"),
                            ("FIREBASE_PROJECT_ID", "projectId: 'example-site', projectId: 'second-site'"),
                            ("FIREBASE_WEB_API_KEY", "<b>private key text</b>"),
                            ("FIREBASE_WEB_API_KEY", 'projectId: "' + ENV["FIREBASE_WEB_API_KEY"] + '"')):
            with patch.dict(os.environ, {name: value}):
                result = self.client.get("/signup")
                self.assertEqual(result.status_code, 503)
                self.assertIn(name + " has an invalid format", result.text)
                self.assertNotIn(value, result.text)
                self.assertNotIn(ENV["FIREBASE_WEB_API_KEY"], result.text)
        self.assertFalse(self.google.requests)

    def test_firebase_config_lines_and_quoted_values(self):
        key = ENV["FIREBASE_WEB_API_KEY"]
        for project, api in ((f'  "{PROJECT}", ', f"'{key}'"),
                             (f'projectId: "{PROJECT}",', f'"apiKey": "{key}",')):
            with patch.dict(os.environ, {"FIREBASE_PROJECT_ID": project, "FIREBASE_WEB_API_KEY": api}):
                provider, issues = customers.configuration()
                self.assertFalse(issues)
                self.assertEqual(provider.project, PROJECT)
                self.assertEqual(provider.api_key, key)
                self.assert_customer_actions(self.client.get("/scanner").text)
        with patch.dict(os.environ, {"FIREBASE_PROJECT_ID": project, "FIREBASE_WEB_API_KEY": api}):
            self.assertEqual(self.verified().status_code, 303)
            self.assertEqual(self.post("/forgot-password").headers["location"], "/reset-sent")
            self.assertEqual(self.google.outbox[-1], ("PASSWORD_RESET", TEST_EMAIL))

    def test_public_assets_are_allowlisted(self):
        for name in ("access.js","access.css","sans.ttf","bold.ttf","mono.ttf","brand.svg"):
            self.assertEqual(self.client.get("/auth-assets/"+name).status_code,200)
        for path in ("/auth-assets/engine.js","/auth-assets/app.js","/auth-assets/customers.py"):
            self.assertEqual(self.client.get(path).status_code,401)

if __name__ == "__main__":
    unittest.main()
