"""Exercise real OAuth code+PKCE, OIDC, two-client SSO and API authorization."""
import base64
import hashlib
import os
import secrets
from html.parser import HTMLParser
from urllib.parse import parse_qs, urljoin, urlsplit

import httpx
import jwt
from fastapi.testclient import TestClient

from api import get_agent_runner
from enterprise_auth.api import app, ISSUER, AUDIENCE


class LoginForm(HTMLParser):
    action = None
    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "form" and attrs.get("id") == "kc-form-login":
            self.action = attrs.get("action")


def authorize(session, metadata, client_id, username=None, reject_bad_verifier=False):
    state, nonce, verifier = (secrets.token_urlsafe(32) for _ in range(3))
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    redirect_uri = f"http://127.0.0.1:8766/callback/{client_id}"
    params = {"client_id": client_id, "response_type": "code", "scope": "openid",
        "redirect_uri": redirect_uri, "state": state, "nonce": nonce,
        "code_challenge": challenge, "code_challenge_method": "S256"}
    if username is None:
        params["prompt"] = "none"  # Must reuse existing IdP browser session, not a password grant.
    response = session.get(metadata["authorization_endpoint"], params=params, follow_redirects=False)
    if username is not None:
        assert response.status_code == 200, "Expected IdP login form"
        parser = LoginForm()
        parser.feed(response.text)
        assert parser.action, "Login form missing"
        action = urljoin(str(response.url), parser.action)
        assert urlsplit(action).netloc == urlsplit(ISSUER).netloc, "Unexpected login origin"
        response = session.post(action, data={"username": username,
            "password": os.environ["OIDC_LAB_PASSWORD"], "credentialId": ""}, follow_redirects=False)
    assert response.status_code in (302, 303), "Authorization callback not returned"
    target = urlsplit(response.headers["location"])
    expected = urlsplit(redirect_uri)
    assert (target.scheme, target.netloc, target.path) == (expected.scheme, expected.netloc, expected.path)
    query = parse_qs(target.query)
    assert query.get("state") == [state] and "code" in query and "error" not in query
    token_request = {"grant_type": "authorization_code", "code": query["code"][0],
        "client_id": client_id, "redirect_uri": redirect_uri, "code_verifier": verifier}
    if reject_bad_verifier:
        token_request["code_verifier"] = secrets.token_urlsafe(32)
    response = session.post(metadata["token_endpoint"], data=token_request)
    if reject_bad_verifier:
        assert response.status_code == 400 and response.json().get("error") == "invalid_grant"
        return None
    assert response.status_code == 200, "Code exchange failed"
    tokens = response.json()
    key = jwt.PyJWKClient(metadata["jwks_uri"], timeout=5).get_signing_key_from_jwt(tokens["id_token"]).key
    identity = jwt.decode(tokens["id_token"], key, algorithms=["RS256"], issuer=ISSUER,
        audience=client_id, options={"require": ["exp", "iat", "iss", "aud", "sub", "nonce"]})
    assert identity["nonce"] == nonce
    return tokens, identity["sub"]


def headers(token):
    return {"Authorization": f"Bearer {token}"}


def run():
    os.environ["ENERGY_OIDC_LAB"] = "1"
    with httpx.Client(timeout=15, trust_env=False) as session:
        metadata = session.get(ISSUER + "/.well-known/openid-configuration").json()
        assert metadata["issuer"] == ISSUER
        for field in ("authorization_endpoint", "token_endpoint", "jwks_uri"):
            assert metadata[field].startswith(ISSUER + "/")
        first, sub_a = authorize(session, metadata, "energy-app-a", "reader")
        second, sub_b = authorize(session, metadata, "energy-app-b")
        assert sub_a == sub_b
        print("PASS: authorization code + S256 PKCE and OIDC nonce; second client reused the same SSO session.")
        authorize(session, metadata, "energy-app-a", reject_bad_verifier=True)
        print("PASS: incorrect PKCE verifier rejected by identity provider.")
        wrong, _ = authorize(session, metadata, "energy-wrong-audience")
    with httpx.Client(timeout=15, trust_env=False) as viewer:
        denied, _ = authorize(viewer, metadata, "energy-app-a", "viewer")

    # An authorized request is sent through the real OIDC adapter; fake only the paid model.
    calls = []
    def fake_agent(question):
        calls.append(question)
        return {"answer": "synthetic smoke result", "tools_used": [], "trace_id": "lab-trace", "latency_ms": 1}
    app.dependency_overrides[get_agent_runner] = lambda: fake_agent
    try:
        with TestClient(app) as api:
            assert api.get("/identity").status_code == 401
            for tokens, client in [(first, "energy-app-a"), (second, "energy-app-b")]:
                response = api.get("/identity", headers=headers(tokens["access_token"]))
                assert response.status_code == 200, "Valid access token rejected"
                assert response.json() == {"sub": sub_a, "client": client, "role": "energy-reader"}
            assert api.get("/identity", headers=headers(first["id_token"])).status_code == 401
            assert api.get("/identity", headers=headers(wrong["access_token"])).status_code == 401
            assert api.get("/identity", headers=headers(denied["access_token"])).status_code == 403
            assert api.post("/ask", json={"question": "test"}).status_code == 401
            assert api.post("/ask", headers=headers(denied["access_token"]), json={"question": "test"}).status_code == 403
            assert calls == []
            result = api.post("/ask", headers=headers(first["access_token"]), json={"question": "test"})
            assert result.status_code == 200 and result.json()["answer"] == "synthetic smoke result"
            assert calls == ["test"]
        print("PASS: valid token accepted; missing/ID/wrong-audience tokens rejected (401); wrong role rejected (403); protected agent route invoked with mock.")
    finally:
        app.dependency_overrides.clear()


if __name__ == "__main__":
    run()
