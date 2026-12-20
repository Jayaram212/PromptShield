"""Regression tests for the public homepage and private scanner on Vercel."""
import os
import secrets
import unittest
from unittest.mock import patch
from xml.etree import ElementTree
from fastapi.testclient import TestClient

from app import app
from backend import vercel_owner as owner

HOST = "shield.example.org"
ORIGIN = "https://" + HOST
ENV = {
    "VERCEL_ENV": "production", "VERCEL_TARGET_ENV": "production",
    "VERCEL_PROJECT_PRODUCTION_URL": HOST, "PROMPTSHIELD_PUBLIC_DOMAIN": "",
    "FIREBASE_WEB_API_KEY": "AIza" + "z"*35, "FIREBASE_PROJECT_ID": "registration-test",
    "PROMPTSHIELD_OWNER": "", "GOOGLE_SITE_VERIFICATION": "sample_token_demo",
}


class PublicHome(unittest.TestCase):
    def setUp(self):
        settings = patch.dict(os.environ, ENV)
        settings.start()
        self.addCleanup(settings.stop)
        self.client = TestClient(app, base_url=ORIGIN, follow_redirects=False)
        self.addCleanup(self.client.close)

    def test_only_root_is_listed(self):
        r = self.client.get("/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.headers["X-Robots-Tag"], "index, follow")
        self.assertIn(f'rel="canonical" href="{ORIGIN}/"', r.text)
        self.assertIn('name="google-site-verification" content="sample_token_demo"', r.text)
        self.assertIn("Share your code.", r.text)
        for needle in ('<form', 'type="password"', 'src="/engine.js"', 'data-ps-account', ENV['FIREBASE_WEB_API_KEY']):
            self.assertNotIn(needle, r.text)
        for p in ("/signup", "/signin", "/guest/", "/forgot-password"):
            self.assertIn(f'href="{p}"', r.text)
        self.assertIn('Sitemap: '+ORIGIN+'/sitemap.xml', self.client.get("/robots.txt").text)
        data = ElementTree.fromstring(self.client.get("/sitemap.xml").content)
        self.assertEqual([e.text for e in data.findall(".//{*}loc")], [ORIGIN+"/"])
        self.assertIn("noindex", self.client.get("/?x=1").headers["X-Robots-Tag"])
        self.assertTrue(self.client.head("/").headers["X-Robots-Tag"].startswith("index"))
        for p in ("/homepage.css","/auth-assets/brand.svg","/auth-assets/mono.ttf","/auth-assets/sans.ttf","/auth-assets/bold.ttf"):
            self.assertEqual(self.client.get(p).status_code,200)

    def test_preview_and_unapproved_origins_stay_out_of_search(self):
        for changes in [{"VERCEL_ENV":"preview"},{"VERCEL_TARGET_ENV":"staging"},
                        {"PROMPTSHIELD_PUBLIC_DOMAIN":"other.example.org"},
                        {"PROMPTSHIELD_PUBLIC_DOMAIN":"https://bad value/"}]:
            with self.subTest(changes=changes), patch.dict(os.environ, changes):
                page = self.client.get("/")
                self.assertIn("noindex",page.headers["X-Robots-Tag"])
                self.assertNotIn("canonical",page.text)
                self.assertNotIn("sample_token_demo",page.text)
                self.assertIn("Disallow: /", self.client.get("/robots.txt").text)
                self.assertEqual(self.client.get("/sitemap.xml").status_code,404)
        page = self.client.get("/",headers={"host":"alias.example.org","x-forwarded-host":HOST})
        self.assertNotIn("canonical",page.text)
        self.assertIn("noindex",page.headers["X-Robots-Tag"])

    def test_custom_domain_takes_priority(self):
        with patch.dict(os.environ, {"PROMPTSHIELD_PUBLIC_DOMAIN":HOST.upper(),
                        "VERCEL_PROJECT_PRODUCTION_URL":"old.example.org",
                        "GOOGLE_SITE_VERIFICATION":'invalid"><script>'}):
            page=self.client.get("/")
            self.assertIn('rel="canonical" href="'+ORIGIN+'/"',page.text)
            self.assertNotIn("google-site-verification",page.text)
            self.assertNotIn("old.example.org",self.client.get("/robots.txt").text)

    def test_guest_gets_no_scanner(self):
        for p in ("/scanner","/index.html","/signin","/signup","/forgot-password"):
            page = self.client.get(p)
            self.assertIn("noindex",page.headers["X-Robots-Tag"])
            self.assertNotIn("engine.js",page.text)
            self.assertIn('type="email"',page.text)
        for p in ("/engine.js","/app.js","/policy.js","/api/health","/promptshield-extension.zip"):
            self.assertEqual(self.client.get(p).status_code,401,p)

    def test_no_login_configuration_still_fails_closed(self):
        with patch.dict(os.environ, {"FIREBASE_PROJECT_ID":"","FIREBASE_WEB_API_KEY":""}):
            self.assertEqual(self.client.get("/").status_code,200)
            self.assertEqual(self.client.get("/scanner").status_code,503)
            self.assertEqual(self.client.get("/app.js").status_code,503)

    def test_owner_stays_private(self):
        pwd=secrets.token_urlsafe(28)
        email="owner@example.org"
        owner.ATTEMPTS.clear()
        with patch.dict(os.environ, {"PROMPTSHIELD_OWNER":owner.make_owner(email,pwd)}):
            login = self.client.post("/_owner/login",headers={"Origin":ORIGIN},
                                     data={"email":email,"password":pwd})
            self.assertEqual(login.headers["location"],"/scanner")
            scanner=self.client.get("/scanner")
            self.assertIn('data-ps-account="owner"',scanner.text)
            self.assertIn("noindex",scanner.headers["X-Robots-Tag"])
            self.assertNotIn("data-ps-account",self.client.get("/").text)
            response=self.client.post("/signout",headers={"Origin":ORIGIN})
            self.assertEqual(response.headers["location"],"/")
            self.assertEqual(self.client.get("/engine.js").status_code,401)
