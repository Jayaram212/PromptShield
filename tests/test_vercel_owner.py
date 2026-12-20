"""No network, real credentials, source code or database required."""
import importlib
import importlib.util
import os
from pathlib import Path
import secrets
import tomllib
import unittest
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
from backend import vercel_owner as auth

ROOT = Path(__file__).resolve().parents[1]
ORIGIN = "https://scanner.example.org"


class Hosted(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with (ROOT / "pyproject.toml").open("rb") as handle:
            entry = tomllib.load(handle)["tool"]["vercel"]["entrypoint"]
        module, symbol = entry.split(":")
        cls.app = getattr(importlib.import_module(module), symbol)
        cls.email = "example@example.org"
        cls.password = secrets.token_urlsafe(24)
        cls.setting = auth.make_owner(cls.email, cls.password)

    def setUp(self):
        env = patch.dict(os.environ, {"VERCEL":"1", "PROMPTSHIELD_OWNER":self.setting,
                                      "FIREBASE_WEB_API_KEY":"", "FIREBASE_PROJECT_ID":"",
                                      "POLICY_DB":"/unavailable/no-file.sqlite3", "DATABASE_URL":""})
        env.start()
        self.addCleanup(env.stop)
        auth.ATTEMPTS.clear()
        self.client = TestClient(self.app, base_url=ORIGIN, follow_redirects=False)
        self.addCleanup(self.client.close)

    def login(self, password=None, email=None):
        return self.client.post("/_owner/login", headers={"Origin":ORIGIN},
                                data={"email":email or self.email,"password":password or self.password})

    def test_entry(self):
        self.assertIsInstance(self.app, FastAPI)
        self.assertEqual(self.app.__class__.__name__, "FastAPI")

    def test_direct_load(self):
        for path in ("app.py", "backend/app.py"):
            with self.subTest(path=path):
                spec = importlib.util.spec_from_file_location("vc_handler", ROOT / path)
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)
                self.assertIsInstance(module.app, FastAPI)

    def test_private_even_without_platform_variables(self):
        with patch.dict(os.environ, {}, clear=True):
            with TestClient(self.app) as client:
                self.assertEqual(client.get("/scanner").status_code, 503)
                self.assertEqual(client.get("/app.js").status_code, 503)

    def test_missing_web_assets(self):
        self.assertEqual(self.login().status_code, 303)
        with patch.object(importlib.import_module("app"), "web", ROOT / "missing-test-dir"):
            self.assertEqual(self.client.get("/scanner").status_code, 503)
            self.assertEqual(self.client.get("/policy.js").status_code, 503)

    def test_missing_setting_locked(self):
        for value in ("", "invalid"):
            with patch.dict(os.environ, {"PROMPTSHIELD_OWNER":value}):
                self.assertEqual(self.client.get("/scanner").status_code,503)
                self.assertEqual(self.client.get("/app.js").status_code,503)

    def test_guest(self):
        page=self.client.get("/scanner")
        self.assertEqual(page.status_code,200)
        self.assertIn('type="password"',page.text)
        self.assertNotIn("engine.js",page.text)
        for path in ("/app.js","/engine.js","/policy.js","/promptshield-extension.zip","/api/health"):
            self.assertEqual(self.client.get(path).status_code,401,path)

    def test_sign_in_and_assets(self):
        response=self.login()
        self.assertEqual(response.status_code,303)
        self.assertIn("HttpOnly",response.headers["set-cookie"])
        self.assertIn("Secure",response.headers["set-cookie"])
        home=self.client.get("/scanner")
        self.assertIn('Sign out',home.text)
        self.assertIn("Code scanner",home.text)
        self.assertIn("no-store",home.headers["cache-control"])
        for path in ("/styles.css","/app.js","/engine.js","/assets/brand.svg","/policy.js","/promptshield-extension.zip"):
            self.assertEqual(self.client.get(path).status_code,200,path)
        self.assertEqual(self.client.get("/api/health").json()["status"], "ok")

    def test_wrong_credentials(self):
        self.assertEqual(self.login(password="incorrect").status_code,401)
        self.assertEqual(self.login(email="other@example.org").status_code,401)
        self.assertEqual(self.client.get("/engine.js").status_code,401)

    def test_cross_origin(self):
        r=self.client.post("/_owner/login",headers={"Origin":"https://other.example.org"},
                           data={"email":self.email,"password":self.password})
        self.assertEqual(r.status_code,403)

    def test_sign_out(self):
        self.assertEqual(self.login().status_code,303)
        self.assertEqual(self.client.post("/_owner/logout",headers={"Origin":ORIGIN}).status_code,303)
        self.assertEqual(self.client.get("/app.js").status_code,401)

    def test_session_expiry(self):
        self.assertEqual(self.login().status_code,303)
        future=auth.time.time()+auth.TTL+1
        with patch.object(auth.time,"time",return_value=future):
            self.assertEqual(self.client.get("/app.js").status_code,401)


if __name__ == "__main__":
    unittest.main()
