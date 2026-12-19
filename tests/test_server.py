"""Exercise the ASGI app without opening network sockets."""
import json
import os
import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

from fastapi.testclient import TestClient
from backend.app import app, web
from backend import policy


class Assets(HTMLParser):
    def __init__(self):
        super().__init__()
        self.urls = set()
        self.ids = []
    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if "id" in attrs:
            self.ids.append(attrs["id"])
        for key in ("src", "href"):
            if key in attrs and not attrs[key].startswith("#"):
                self.urls.add(attrs[key])


class Integration(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir=web.parent.parent)
        self.addCleanup(tmp.cleanup)
        env = patch.dict(os.environ, {"POLICY_DB":str(Path(tmp.name)/"test.db"), "DATABASE_URL":""})
        env.start()
        self.addCleanup(env.stop)
        self.client = TestClient(app)
        self.addCleanup(self.client.close)

    def test_initial(self):
        self.assertEqual(self.client.get("/api/health").json(), {"status":"ok","managed_fields":0})

    def test_read_only(self):
        for method in ("POST","DELETE","PUT","PATCH"):
            self.assertEqual(self.client.request(method,"/policy.js",content=b"fixture").status_code,405)
        self.assertEqual(self.client.get("/api/scan").status_code,404)

    def test_policy(self):
        policy.change("add","TENANT_ID")
        policy.change("add","tenant_id")
        self.assertEqual(self.client.get("/policy.js").text, 'globalThis.PROMPTSHIELD_FIELDS = ["tenant_id"];')
        self.assertEqual(self.client.get("/api/health").json()["managed_fields"],1)
        policy.change("remove","TENANT_ID")
        self.assertEqual(policy.fields(),[])

    def test_field_name_validation(self):
        for bad in ["<img>", "user=secret", " ", ".", "A"*65]:
            with self.assertRaises(ValueError):
                policy.change("add",bad)
        self.assertFalse(policy.fields())

    def test_limit_and_rollback(self):
        for i in range(50):
            policy.change("add",f"rule_{i}")
        with self.assertRaises(ValueError):
            policy.change("add","overflow")
        self.assertEqual(len(policy.fields()),50)
        self.assertNotIn("overflow",policy.fields())

    def test_headers_and_assets(self):
        result = self.client.get("/")
        parser = Assets()
        parser.feed(result.text)
        self.assertEqual(len(parser.ids),len(set(parser.ids)))
        self.assertIn("connect-src 'none'",result.headers["content-security-policy"])
        self.assertIn("connect-src 'none'",result.text)
        for url in parser.urls:
            self.assertNotIn("://",url)
            self.assertEqual(self.client.get("/"+url).status_code,200,url)
        self.assertEqual(self.client.get("/backend/app.py").status_code,404)
        self.assertEqual(self.client.get("/.env").status_code,404)

    def test_extension(self):
        with ZipFile(web / "promptshield-extension.zip") as archive:
            self.assertIsNone(archive.testzip())
            settings = json.loads(archive.read("manifest.json"))
            for prop in ("permissions","host_permissions","content_scripts"):
                self.assertNotIn(prop,settings)
            self.assertEqual(settings["manifest_version"],3)
            self.assertIn("connect-src 'none'",settings["content_security_policy"]["extension_pages"])
            for name in ("app.js","styles.css","engine.js","index.html","policy.js","icons.js"):
                self.assertEqual(archive.read(name),(web/name).read_bytes())
            for name in settings["icons"].values():
                self.assertIn(name,archive.namelist())
        self.assertEqual(self.client.get("/promptshield-extension.zip").status_code,200)

    def test_static_client(self):
        js = (web / "app.js").read_text()
        for token in ["fetch(", "XMLHttpRequest", "sendBeacon", "WebSocket", "eval("]:
            self.assertNotIn(token,js)
        self.assertNotIn("source.value", (web / "engine.js").read_text())


if __name__ == "__main__":
    unittest.main()
