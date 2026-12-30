"""JWT unit regression tests with isolated generated RSA keys."""
import time
import unittest
from types import SimpleNamespace
import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import HTTPException
from enterprise_auth.api import TokenVerifier, ISSUER, AUDIENCE


class JWTTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        cls.other_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)

    def setUp(self):
        public = self.key.public_key()
        self.verifier = TokenVerifier(SimpleNamespace(
            get_signing_key_from_jwt=lambda _: SimpleNamespace(key=public)))
        now = int(time.time())
        self.claims = {"iss": ISSUER, "aud": AUDIENCE, "sub": "test-user", "iat": now,
            "exp": now+300, "typ": "Bearer", "azp": "energy-app-a",
            "realm_access": {"roles": ["energy-reader"]}}

    def token(self, changes=None, key=None):
        return jwt.encode({**self.claims, **(changes or {})}, key or self.key,
                          algorithm="RS256", headers={"kid": "lab-test"})

    def assert_rejected(self, status, token):
        with self.assertRaises(HTTPException) as raised:
            self.verifier.verify(token)
        self.assertEqual(raised.exception.status_code, status)

    def test_valid(self):
        self.assertEqual(self.verifier.verify(self.token())["sub"], "test-user")

    def test_invalid_claims(self):
        cases = [{"exp": int(time.time()) - 1}, {"iss": "wrong"},
            {"aud": "wrong"}, {"typ": "ID"}, {"azp": "wrong"}]
        for case in cases:
            with self.subTest(case=case):
                self.assert_rejected(401, self.token(case))

    def test_invalid_signature(self):
        self.assert_rejected(401, self.token(key=self.other_key))

    def test_missing_role(self):
        self.assert_rejected(403, self.token({"realm_access": {"roles": []}}))

    def test_wrong_alg_and_garbage(self):
        self.assert_rejected(401, jwt.encode(self.claims, "test-only" * 8, algorithm="HS256"))
        self.assert_rejected(401, "not-a-token")
