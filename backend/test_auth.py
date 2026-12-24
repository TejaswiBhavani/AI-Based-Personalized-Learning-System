"""Sign-in rules of the hosted app. Offline: own RSA key, in-memory database.

Run from backend/:  python test_auth.py
"""
import os
import time
import types
import unittest

os.environ.update(DATABASE_URL='sqlite://', FIREBASE_PROJECT_ID='demo-project',
                  GEMINI_API_KEY='unused')

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa

KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
OTHER_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
jwt.PyJWKClient.get_signing_key_from_jwt = (
    lambda self, token: types.SimpleNamespace(key=KEY.public_key()))

from app import app, intervention_engine

intervention_engine.rl_agent.model_path = None  # keep test data out of rl_model.json


def token(uid='alice', key=KEY, **changes):
    now = int(time.time())
    claims = {'sub': uid, 'email': f'{uid}@example.com', 'iat': now, 'exp': now + 600,
              'aud': 'demo-project', 'iss': 'https://securetoken.google.com/demo-project'}
    claims.update(changes)
    return {'Authorization': 'Bearer ' + jwt.encode(claims, key, algorithm='RS256')}


class AuthTest(unittest.TestCase):
    def setUp(self):
        self.c = app.test_client()

    def test_health_is_public(self):
        self.assertEqual(self.c.get('/api/health').status_code, 200)

    def test_every_other_api_route_needs_sign_in(self):
        checked = 0
        for rule in app.url_map.iter_rules():
            if not rule.rule.startswith('/api/') or rule.endpoint == 'health_check':
                continue
            url = rule.rule
            for arg in rule.arguments:
                url = url.replace(f'<{arg}>', 'x')
            for method in rule.methods - {'HEAD', 'OPTIONS'}:
                self.assertEqual(self.c.open(url, method=method).status_code, 401, url)
                checked += 1
        self.assertGreaterEqual(checked, 19)

    def test_bad_tokens_are_rejected(self):
        now = int(time.time())
        bad = {
            'forged signature': token(key=OTHER_KEY),
            'expired': token(iat=now - 900, exp=now - 300),
            'other project': token(aud='someone-else'),
            'other issuer': token(iss='https://securetoken.google.com/someone-else'),
            'empty subject': token(uid=''),
            'not a token': {'Authorization': 'Bearer abc'},
            'unsigned': {'Authorization': 'Bearer ' + jwt.encode(
                {'sub': 'alice', 'aud': 'demo-project', 'iat': now, 'exp': now + 600,
                 'iss': 'https://securetoken.google.com/demo-project'}, None, algorithm='none')},
        }
        for name, headers in bad.items():
            self.assertEqual(self.c.get('/api/domains', headers=headers).status_code, 401, name)

    def test_only_own_record(self):
        self.assertEqual(self.c.get('/api/learners/bob', headers=token('alice')).status_code, 403)
        self.assertEqual(self.c.get('/api/learners/guest_user', headers=token('alice')).status_code, 403)
        self.assertEqual(self.c.put('/api/learners/bob/settings', json={'name': 'x'},
                                    headers=token('alice')).status_code, 403)
        for path in ('alice', 'me'):  # created on first use
            r = self.c.get(f'/api/learners/{path}', headers=token('alice'))
            self.assertEqual((r.status_code, r.json['id']), (200, 'alice'))

    def test_email_taken_by_another_profile(self):
        self.c.get('/api/learners/me', headers=token('mallory'))
        self.c.put('/api/learners/mallory/settings', headers=token('mallory'),
                   json={'email': 'frank@example.com'})
        r = self.c.get('/api/learners/me', headers=token('frank'))
        self.assertEqual((r.status_code, r.json['id']), (200, 'frank'))

    def test_signup_ignores_client_supplied_id(self):
        r = self.c.post('/api/learners', headers=token('carol'),
                        json={'id': 'victim', 'name': 'Carol', 'email': 'victim@example.com'})
        self.assertEqual(r.status_code, 201)
        self.assertEqual((r.json['id'], r.json['email']), ('carol', 'carol@example.com'))

    def test_activity_goes_to_the_caller(self):
        r = self.c.post('/api/interactions', headers=token('dave'), json={
            'concept_id': 'prog_c1', 'action': 'submit_answer', 'is_correct': True,
            'response_time_ms': 1000})
        self.assertEqual(r.status_code, 200)
        logs = {u: len(self.c.get(f'/api/learners/{u}', headers=token(u)).json['interaction_log'])
                for u in ('dave', 'erin')}
        self.assertEqual(logs, {'dave': 1, 'erin': 0})

    def test_unknown_api_path_is_not_the_frontend(self):
        self.assertEqual(self.c.get('/api/nope').status_code, 404)


if __name__ == '__main__':
    unittest.main()
