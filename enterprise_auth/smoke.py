"""Exercise real OAuth code+PKCE, OIDC, two-client SSO and API authorization."""
import base64
import hashlib
import os
import secrets
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from urllib.parse import parse_qs, urlencode, urlsplit

import httpx
import jwt
from fastapi.testclient import TestClient
from playwright.sync_api import sync_playwright

from api import get_agent_runner
from enterprise_auth.api import app, ISSUER, AUDIENCE


class CallbackHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if urlsplit(self.path).path.startswith("/callback/energy-"):
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.end_headers()
            self.wfile.write(b"Local authorization callback received")
        else:
            self.send_error(404)
    def log_message(self, format, *args):
        pass  # Never log authorization codes or callback query strings.


@contextmanager
def callback_server():
    server = ThreadingHTTPServer(("127.0.0.1", 8766), CallbackHandler)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def authorize(page, session, metadata, client_id, username=None, reject_bad_verifier=False):
    state, nonce, verifier = (secrets.token_urlsafe(32) for _ in range(3))
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    redirect_uri = f"http://127.0.0.1:8766/callback/{client_id}"
    params = {"client_id": client_id, "response_type": "code", "scope": "openid",
        "redirect_uri": redirect_uri, "state": state, "nonce": nonce,
        "code_challenge": challenge, "code_challenge_method": "S256"}
    if username is None:
        params["prompt"] = "none"  # Must reuse existing IdP browser session, not a password grant.
    page.goto(metadata["authorization_endpoint"] + "?" + urlencode(params))
    if username is not None:
        page.locator("#username").fill(username)
        page.locator("#password").fill(os.environ["OIDC_LAB_PASSWORD"])
        page.locator("#kc-login").click()
    page.wait_for_url(redirect_uri + "?**", timeout=20000)
    target = urlsplit(page.url)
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
    with callback_server(), httpx.Client(timeout=15, trust_env=False) as session, sync_playwright() as pw:
        metadata = session.get(ISSUER + "/.well-known/openid-configuration").json()
        assert metadata["issuer"] == ISSUER
        for field in ("authorization_endpoint", "token_endpoint", "jwks_uri"):
            assert metadata[field].startswith(ISSUER + "/")
        browser = pw.chromium.launch(headless=True, channel=os.getenv("OIDC_BROWSER_CHANNEL") or None)
        try:
            def fresh_page():
                context = browser.new_context()
                return context, context.new_page()
            reader_context, page = fresh_page()
            first, sub_a = authorize(page, session, metadata, "energy-app-a", "reader")
            print("PASS: first application authorization code and verified ID token.", flush=True)
            second, sub_b = authorize(page, session, metadata, "energy-app-b")
            assert sub_a == sub_b
            print("PASS: authorization code + S256 PKCE and OIDC nonce; second client reused the same SSO browser session.")
            authorize(page, session, metadata, "energy-app-a", reject_bad_verifier=True)
            print("PASS: incorrect PKCE verifier rejected by identity provider.")
            wrong, _ = authorize(page, session, metadata, "energy-wrong-audience")
            reader_context.close()
            viewer_context, page = fresh_page()
            denied, _ = authorize(page, session, metadata, "energy-app-a", "viewer")
            viewer_context.close()
        finally:
            browser.close()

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
                if response.status_code != 200:
                    # Only log boolean diagnostics; never disclose the token or user identity.
                    c = jwt.decode(tokens["access_token"], options={"verify_signature": False})
                    aud = c.get("aud", [])
                    print("Access-token checks:", {"http_status": response.status_code,
                        "audience_ok": aud == AUDIENCE or (isinstance(aud, list) and AUDIENCE in aud),
                        "issuer_ok": c.get("iss") == ISSUER, "type_ok": c.get("typ") == "Bearer",
                        "client_ok": c.get("azp") == client,
                        "role_ok": "energy-reader" in c.get("realm_access", {}).get("roles", []),
                        "missing_claim_names": [k for k in ("exp", "iat", "iss", "aud", "sub") if k not in c]}, flush=True)
                assert response.status_code == 200, f"Valid access token rejected: {response.status_code}"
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
