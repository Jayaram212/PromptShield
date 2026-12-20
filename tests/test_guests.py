"""Check separation of the public scanner, member account and owner routes."""
import os, json, unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from app import app
from backend.public_scanner import STATIC, team_policy
from test_customers import IdentityService, TEST_EMAIL, ORIGIN

TEAM=json.dumps(dict(name="Team sample",members=["user1"],fields=["INTERNAL_REF"]))

class GuestCases(unittest.TestCase):
    def setUp(self):
        self.client=TestClient(app,base_url=ORIGIN,follow_redirects=False)
        self.addCleanup(self.client.close)

    def test_no_account(self):
        with patch.dict(os.environ,{"PROMPTSHIELD_TEAM":TEAM},clear=True):
            for page in ("/","/homepage.css","/homepage.js","/guest/","/guest/index.html"):
                r=self.client.get(page)
                self.assertEqual(r.status_code,200,page)
                self.assertIn("connect-src 'none'",r.headers['content-security-policy'])
                self.assertNotIn("INTERNAL_REF",r.text)
            self.assertIn('href="/guest/"',self.client.get('/').text)
            self.assertEqual(self.client.get("/guest").headers["location"],"/guest/")
            page=self.client.get("/guest/")
            self.assertIn("noindex",page.headers["X-Robots-Tag"])
            self.assertIn('data-ps-account="guest"',page.text)
            self.assertIn('Sign in',page.text)
            self.assertNotIn("Sign out",page.text)
            self.assertIn('Code scanner',page.text)
            for asset in STATIC:
                self.assertEqual(self.client.get('/guest/'+asset).status_code,200,asset)
            self.assertNotIn('Code scanner',self.client.get('/scanner').text)
            self.assertNotIn('INTERNAL_REF',self.client.get('/guest/policy.js').text)
            for path in ('/guest/api/health','/guest/backend/app.py','/guest/.env','/guest/owner','/guest/team.js'):
                self.assertEqual(self.client.get(path).status_code,404,path)
            self.assertNotEqual(self.client.post('/guest/').status_code,200)

    def test_signed_in_member_policy(self):
        stub=IdentityService().install()
        self.addCleanup(stub.close)
        with patch.dict(os.environ,{'PROMPTSHIELD_TEAM':TEAM}):
            data={'email':TEST_EMAIL,'password':'fictional-phrase-123'}
            self.assertEqual(self.client.post('/signup',headers={'origin':ORIGIN},data={**data,'confirm':data['password']}).status_code,303)
            stub.users[TEST_EMAIL]['verified']=True
            self.assertEqual(self.client.post('/signin',headers={'origin':ORIGIN},data=data).status_code,303)
            policy=self.client.get('/policy.js')
            self.assertIn('INTERNAL_REF',policy.text)
            self.assertNotIn('user1',policy.text)
            self.assertNotIn('INTERNAL_REF',self.client.get('/guest/policy.js').text)
            with patch.dict(os.environ,{'PROMPTSHIELD_TEAM':TEAM.replace('user1','other')}):
                self.assertNotIn('INTERNAL_REF',self.client.get('/policy.js').text)
            stub.disabled=True
            self.assertEqual(self.client.get('/policy.js').status_code,401)

    def test_invalid_policy_fails_closed(self):
        for value in ("bad JSON",TEAM.replace("INTERNAL_REF","BAD FIELD"),TEAM.replace("Team sample","<script>")):
            with patch.dict(os.environ,{'PROMPTSHIELD_TEAM':value}):
                self.assertIn(b' = null;',team_policy('user1',False).body)

    def test_owner_policy(self):
        with patch.dict(os.environ,{'PROMPTSHIELD_TEAM':TEAM}):
            self.assertIn(b'INTERNAL_REF',team_policy(None,True).body)
            self.assertNotIn(b'user1',team_policy(None,True).body)
            self.assertIsNone(team_policy('other',False))
