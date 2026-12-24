"""Unit tests for CalendintClient dual-mode auth, CAS flow, session persistence, and 401 handling."""

from __future__ import annotations

import json
from pathlib import Path

import httpx
import pytest

from calendint_mcp.client import CalendintAPIError, CalendintClient

CAS_LOGIN_HTML = """
<!doctype html>
<html>
<body>
  <form id="fm1" action="login" method="post">
    <input type="text" name="username" value="" />
    <input type="password" name="password" value="" />
    <input type="hidden" name="execution" value="exec-token-123" />
    <input type="hidden" name="_eventId" value="submit" />
    <input type="hidden" name="geolocation" value="" />
    <input type="hidden" name="deviceFingerprint" value="" />
    <button type="submit" name="submitBtn">Login</button>
  </form>
</body>
</html>
"""

SAMPLE_USER = {
    "id": "11111111-1111-1111-1111-111111111111",
    "email": "alice@telecom-sudparis.eu",
    "full_name": "Alice Test",
    "is_superadmin": False,
}


def _make_cas_mock(
    *,
    expected_user: str = "alice",
    expected_pass: str = "secret",
    issued_tokens: list[str] | None = None,
    accepted_tokens: set[str] | None = None,
) -> tuple[httpx.MockTransport, list[httpx.Request]]:
    tokens = list(issued_tokens or ["jwt-valid-1"])
    valid = accepted_tokens if accepted_tokens is not None else set(tokens)
    seen: list[httpx.Request] = []
    captured_form: dict[str, str] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        url = str(request.url)

        if request.method == "GET" and url == "https://cal.minet.net/api/auth/login/campus":
            return httpx.Response(
                302,
                headers={
                    "Location": (
                        "https://cas7.imtbs-tsp.eu/cas/login"
                        "?service=https%3A%2F%2Fcal.minet.net%2Fapi%2Fauth%2Fcallback%2Fcampus"
                    )
                },
            )

        if request.method == "GET" and request.url.host == "cas7.imtbs-tsp.eu":
            return httpx.Response(200, text=CAS_LOGIN_HTML, headers={"content-type": "text/html"})

        if request.method == "POST" and request.url.host == "cas7.imtbs-tsp.eu":
            body = request.content.decode("utf-8")
            for pair in body.split("&"):
                if "=" in pair:
                    k, v = pair.split("=", 1)
                    captured_form[k] = v
            if (
                captured_form.get("username") == expected_user
                and captured_form.get("password") == expected_pass
                and captured_form.get("execution") == "exec-token-123"
            ):
                return httpx.Response(
                    302,
                    headers={
                        "Location": "https://cal.minet.net/api/auth/callback/campus?ticket=ST-999"
                    },
                )
            return httpx.Response(200, text=CAS_LOGIN_HTML, headers={"content-type": "text/html"})

        if request.method == "GET" and request.url.path == "/api/auth/callback/campus":
            tok = tokens.pop(0) if tokens else "jwt-default"
            valid.add(tok)
            return httpx.Response(
                302,
                headers={"Location": f"https://cal.minet.net/?token={tok}"},
            )

        if request.method == "GET" and url.startswith("https://cal.minet.net/?token="):
            return httpx.Response(200, text="<html>Calend'INT</html>")

        if request.method == "GET" and request.url.path == "/api/auth/me":
            auth = request.headers.get("authorization", "")
            if auth.startswith("Bearer ") and auth[7:] in valid:
                return httpx.Response(200, json=SAMPLE_USER)
            return httpx.Response(401, json={"detail": "Not authenticated"})

        if request.method == "GET" and request.url.path == "/api/events/":
            auth = request.headers.get("authorization", "")
            if auth and not (auth.startswith("Bearer ") and auth[7:] in valid):
                return httpx.Response(401, json={"detail": "Token expired"})
            return httpx.Response(200, json={"items": [{"id": "ev-1", "title": "Public"}]})

        if request.method == "GET" and request.url.path == "/api/subscriptions/me":
            auth = request.headers.get("authorization", "")
            if auth.startswith("Bearer ") and auth[7:] in valid:
                return httpx.Response(200, json={"organizations": []})
            return httpx.Response(401, json={"detail": "Not authenticated"})

        return httpx.Response(404, json={"detail": f"Unmocked {request.method} {url}"})

    return httpx.MockTransport(handler), seen


async def test_anonymous_mode_public_and_auth_required(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.delenv("CALENDINT_TOKEN", raising=False)
    monkeypatch.delenv("CALENDINT_USERNAME", raising=False)
    monkeypatch.delenv("CALENDINT_PASSWORD", raising=False)

    transport, seen = _make_cas_mock()
    client = CalendintClient(
        session_file=tmp_path / "session.json",
        transport=transport,
    )
    try:
        events = await client.get("/events/", require_auth=False)
        assert events["items"][0]["id"] == "ev-1"
        assert "authorization" not in seen[-1].headers

        status = client.status()
        assert status["mode"] == "anonymous"
        assert status["authenticated"] is False

        with pytest.raises(CalendintAPIError) as exc_info:
            await client.get("/subscriptions/me", require_auth=True)
        assert exc_info.value.status_code == 401
    finally:
        await client.aclose()


async def test_cas_login_flow_persists_token_without_password(tmp_path: Path) -> None:
    session_file = tmp_path / "session.json"
    transport, _ = _make_cas_mock(
        expected_pass="my-cas-pass-987",
        issued_tokens=["jwt-super-token"],
    )
    client = CalendintClient(session_file=session_file, transport=transport)
    try:
        status = await client.login("alice", "my-cas-pass-987", save_session=True)
        assert status["authenticated"] is True
        assert status["mode"] == "authenticated"
        assert status["user"]["email"] == "alice@telecom-sudparis.eu"
        # Ensure raw token and password never appear in status()
        status_json = json.dumps(status)
        assert "jwt-super-token" not in status_json
        assert "my-cas-pass-987" not in status_json

        # Ensure saved session file stores token only, never password
        saved_text = session_file.read_text(encoding="utf-8")
        assert "jwt-super-token" in saved_text
        assert "my-cas-pass-987" not in saved_text
    finally:
        await client.aclose()


async def test_cas_login_invalid_credentials_raises_401(tmp_path: Path) -> None:
    transport, _ = _make_cas_mock()
    client = CalendintClient(session_file=tmp_path / "session.json", transport=transport)
    try:
        with pytest.raises(CalendintAPIError) as exc_info:
            await client.login("alice", "wrong-password")
        assert exc_info.value.status_code == 401
        assert client.session.is_authenticated is False
    finally:
        await client.aclose()


async def test_set_token_and_reload_session_file_across_clients(tmp_path: Path) -> None:
    session_file = tmp_path / "session.json"
    transport, _ = _make_cas_mock(accepted_tokens={"jwt-direct"})

    first = CalendintClient(session_file=session_file, transport=transport)
    try:
        st = await first.set_token("Bearer jwt-direct", save_session=True)
        assert st["authenticated"] is True
        assert "jwt-direct" not in json.dumps(st)
    finally:
        await first.aclose()

    second = CalendintClient(session_file=session_file, transport=transport)
    try:
        subs = await second.get("/subscriptions/me", require_auth=True)
        assert subs == {"organizations": []}
        assert second.status()["auth_source"] == "session_file"
    finally:
        await second.aclose()


async def test_expired_token_reauthenticates_with_cas_credentials(tmp_path: Path) -> None:
    valid_tokens = {"jwt-fresh"}
    transport, _ = _make_cas_mock(
        issued_tokens=["jwt-fresh"],
        accepted_tokens=valid_tokens,
    )
    session_file = tmp_path / "session.json"
    session_file.write_text(
        json.dumps({"base_url": "https://cal.minet.net", "access_token": "jwt-stale", "user": None}),
        encoding="utf-8",
    )

    client = CalendintClient(session_file=session_file, transport=transport)
    try:
        await client.ensure_session()
        client._configured_username = "alice"
        client._configured_password = "secret"
        subs = await client.get("/subscriptions/me", require_auth=True)
        assert subs == {"organizations": []}
        assert client.session.access_token == "jwt-fresh"
    finally:
        await client.aclose()


async def test_expired_session_falls_back_to_anonymous_on_public_endpoint(tmp_path: Path) -> None:
    transport, _ = _make_cas_mock(accepted_tokens=set())
    session_file = tmp_path / "session.json"
    session_file.write_text(
        json.dumps({"base_url": "https://cal.minet.net", "access_token": "jwt-stale", "user": None}),
        encoding="utf-8",
    )

    client = CalendintClient(session_file=session_file, transport=transport)
    try:
        events = await client.get("/events/", require_auth=False)
        assert events["items"][0]["id"] == "ev-1"
        assert client.session.mode == "anonymous"
        assert not session_file.exists()
    finally:
        await client.aclose()


async def test_expired_session_raises_401_on_auth_endpoint_and_clears_file(tmp_path: Path) -> None:
    transport, _ = _make_cas_mock(accepted_tokens=set())
    session_file = tmp_path / "session.json"
    session_file.write_text(
        json.dumps({"base_url": "https://cal.minet.net", "access_token": "jwt-stale", "user": None}),
        encoding="utf-8",
    )

    client = CalendintClient(session_file=session_file, transport=transport)
    try:
        with pytest.raises(CalendintAPIError) as exc_info:
            await client.get("/subscriptions/me", require_auth=True)
        assert exc_info.value.status_code == 401
        assert client.session.mode == "anonymous"
        assert not session_file.exists()
    finally:
        await client.aclose()


async def test_logout_deletes_session_file_and_reverts_to_anonymous(tmp_path: Path) -> None:
    session_file = tmp_path / "session.json"
    transport, _ = _make_cas_mock(accepted_tokens={"jwt-1"})
    client = CalendintClient(session_file=session_file, transport=transport)
    try:
        await client.set_token("jwt-1", save_session=True)
        assert session_file.exists()
        st = await client.logout(clear_saved_session=True)
        assert st["mode"] == "anonymous"
        assert st["authenticated"] is False
        assert not session_file.exists()
    finally:
        await client.aclose()
