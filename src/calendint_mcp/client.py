"""Async HTTP client and dual-mode authentication manager for the Calend'INT API."""

from __future__ import annotations

import asyncio
import json
import mimetypes
import os
from dataclasses import dataclass, field
from html.parser import HTMLParser
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urljoin, urlparse

import httpx

DEFAULT_BASE_URL = "https://cal.minet.net"
DEFAULT_SESSION_FILENAME = ".calendint_session.json"
USER_AGENT = "calendint-mcp/0.1.0"

AUTH_REQUIRED_MESSAGE = (
    "This operation requires an authenticated Calend'INT account. "
    "Authenticate via `auth_login_window`, `auth_login(username, password)`, "
    "`auth_set_token(token)`, `calendint-mcp login`, or by setting "
    "CALENDINT_USERNAME/CALENDINT_PASSWORD or CALENDINT_TOKEN."
)


class CalendintAPIError(Exception):
    """Raised when the Calend'INT API returns an error or authentication fails."""

    def __init__(
        self,
        status_code: int,
        message: str,
        *,
        details: Any = None,
    ) -> None:
        self.status_code = status_code
        self.message = message
        self.details = details
        super().__init__(f"HTTP {status_code}: {message}")


@dataclass
class SessionState:
    """In-memory session metadata (never stores raw passwords)."""

    mode: str = "anonymous"  # "anonymous" | "authenticated"
    access_token: str | None = None
    user: dict[str, Any] | None = field(default=None)
    auth_source: str | None = None  # None | env_token | session_file | env_credentials | login | token

    @property
    def is_authenticated(self) -> bool:
        return self.mode == "authenticated" and bool(self.access_token)


def resolve_session_file(session_file: str | Path | None = None) -> Path:
    """Resolve the local session file path without introducing hardcoded absolute paths."""
    if session_file is not None and str(session_file).strip():
        return Path(session_file)
    env_value = (os.environ.get("CALENDINT_SESSION_FILE") or "").strip()
    if env_value:
        return Path(env_value)
    return Path(DEFAULT_SESSION_FILENAME)


class _CASFormParser(HTMLParser):
    """Minimal HTML parser extracting the CAS login form action and input fields."""

    def __init__(self) -> None:
        super().__init__()
        self.forms: list[dict[str, Any]] = []
        self._current: dict[str, Any] | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = {k.lower(): (v or "") for k, v in attrs}
        lower_tag = tag.lower()
        if lower_tag == "form":
            self._current = {
                "id": attr_map.get("id", ""),
                "action": attr_map.get("action", ""),
                "method": attr_map.get("method", "post").lower(),
                "inputs": {},
            }
            self.forms.append(self._current)
        elif lower_tag == "input" and self._current is not None:
            name = attr_map.get("name", "")
            if not name:
                return
            input_type = attr_map.get("type", "text").lower()
            if input_type in ("checkbox", "radio") and "checked" not in {
                k.lower() for k, _ in attrs
            }:
                return
            self._current["inputs"][name] = attr_map.get("value", "")

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "form":
            self._current = None

    def find_login_form(self) -> dict[str, Any] | None:
        for form in self.forms:
            if form["id"] == "fm1":
                return form
        for form in self.forms:
            inputs = form["inputs"]
            if "username" in inputs and "password" in inputs:
                return form
        return None


def _extract_param_from_urls(urls: list[str], param: str) -> str | None:
    """Return the first non-empty query parameter value found across candidate URLs."""
    for raw_url in urls:
        if not raw_url:
            continue
        parsed = urlparse(raw_url)
        values = parse_qs(parsed.query).get(param)
        if values and values[0]:
            return values[0]
    return None


def _collect_candidate_urls(response: httpx.Response) -> list[str]:
    """Collect final URL, redirect history URLs, and Location headers."""
    candidates: list[str] = [str(response.url)]
    if loc := response.headers.get("location"):
        candidates.append(urljoin(str(response.url), loc))
    for hist in reversed(response.history):
        if loc := hist.headers.get("location"):
            candidates.append(urljoin(str(hist.url), loc))
        candidates.append(str(hist.url))
    return candidates


def _normalize_base_url(base_url: str | None) -> tuple[str, str]:
    """Return (origin_url, api_base_url) from a configured Calend'INT base URL."""
    resolved = (
        base_url
        or os.environ.get("CALENDINT_BASE_URL")
        or DEFAULT_BASE_URL
    ).strip().rstrip("/")
    if resolved.endswith("/api"):
        return resolved[:-4], resolved
    return resolved, f"{resolved}/api"


class CalendintClient:
    """Async client for Calend'INT supporting both anonymous (public) and authenticated access."""

    def __init__(
        self,
        *,
        base_url: str | None = None,
        token: str | None = None,
        username: str | None = None,
        password: str | None = None,
        session_file: str | Path | None = None,
        timeout: float = 60.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.origin_url, self.api_base_url = _normalize_base_url(base_url)

        self._configured_token = (
            token.strip()
            if token is not None
            else (os.environ.get("CALENDINT_TOKEN") or "").strip()
        ) or None
        self._configured_username = (
            username.strip()
            if username is not None
            else (
                os.environ.get("CALENDINT_USERNAME")
                or os.environ.get("CAS_USERNAME")
                or os.environ.get("LOGIN")
                or ""
            ).strip()
        ) or None
        self._configured_password = (
            password
            if password is not None
            else (
                os.environ.get("CALENDINT_PASSWORD")
                or os.environ.get("CAS_PASSWORD")
                or os.environ.get("PASSWORD")
                or ""
            )
        ) or None

        self._session_file = resolve_session_file(session_file)
        self._timeout = timeout
        self._transport = transport
        self._http: httpx.AsyncClient | None = None
        self._auth_lock = asyncio.Lock()
        self._initialized = False
        self.session = SessionState()

    @property
    def session_file(self) -> Path:
        return self._session_file

    def _display_session_file(self) -> str:
        if self._session_file.is_absolute():
            return self._session_file.name
        return str(self._session_file)

    def _get_http(self) -> httpx.AsyncClient:
        if self._http is None or self._http.is_closed:
            self._http = httpx.AsyncClient(
                base_url=self.api_base_url,
                timeout=self._timeout,
                follow_redirects=True,
                transport=self._transport,
                headers={"User-Agent": USER_AGENT},
            )
        return self._http

    async def aclose(self) -> None:
        if self._http is not None and not self._http.is_closed:
            await self._http.aclose()
        self._http = None

    # ------------------------------------------------------------------
    # Local session persistence (never stores passwords)
    # ------------------------------------------------------------------

    def _save_session_file(self, access_token: str, user: dict[str, Any] | None) -> None:
        payload = {
            "base_url": self.origin_url,
            "access_token": access_token,
            "user": user,
        }
        self._session_file.parent.mkdir(parents=True, exist_ok=True)
        self._session_file.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        if os.name != "nt":
            try:
                os.chmod(self._session_file, 0o600)
            except OSError:
                pass

    def _load_session_file_data(self) -> dict[str, Any] | None:
        if not self._session_file.is_file():
            return None
        try:
            data = json.loads(self._session_file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        if not isinstance(data, dict):
            return None
        token = data.get("access_token")
        if not isinstance(token, str) or not token.strip():
            return None
        saved_base = data.get("base_url")
        if isinstance(saved_base, str) and saved_base.strip():
            saved_origin, _ = _normalize_base_url(saved_base)
            if saved_origin != self.origin_url:
                return None
        return {
            "access_token": token.strip(),
            "user": data.get("user") if isinstance(data.get("user"), dict) else None,
        }

    def _delete_session_file(self) -> None:
        try:
            if self._session_file.exists():
                self._session_file.unlink()
        except OSError:
            pass

    # ------------------------------------------------------------------
    # Authentication (Anonymous, CAMPUS CAS, Direct JWT, Session File)
    # ------------------------------------------------------------------

    def status(self) -> dict[str, Any]:
        """Return safe session status without exposing raw tokens or passwords."""
        user_summary = None
        if self.session.user:
            user_summary = {
                k: self.session.user.get(k)
                for k in ("id", "email", "full_name", "is_superadmin")
                if k in self.session.user
            }
        return {
            "base_url": self.origin_url,
            "mode": self.session.mode,
            "authenticated": self.session.is_authenticated,
            "auth_source": self.session.auth_source,
            "has_configured_credentials": bool(
                self._configured_username and self._configured_password
            ),
            "has_session_file": self._session_file.is_file(),
            "session_file": self._display_session_file(),
            "user": user_summary,
        }

    async def _fetch_me_with_token(self, token: str) -> dict[str, Any]:
        http = self._get_http()
        resp = await http.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
        data = self._parse_json_or_raise(resp)
        if not isinstance(data, dict):
            raise CalendintAPIError(500, "Unexpected response from /auth/me.")
        return data

    async def _authenticate_campus_token(self, username: str, password: str) -> str:
        """Perform the CAMPUS CAS login redirect flow and return the Calend'INT JWT token."""
        async with httpx.AsyncClient(
            follow_redirects=True,
            timeout=self._timeout,
            transport=self._transport,
            headers={"User-Agent": USER_AGENT},
        ) as cas_http:
            start_url = f"{self.api_base_url}/auth/login/campus"
            login_page = await cas_http.get(start_url)

            # Check if CAS already returned a token via SSO redirect.
            initial_candidates = _collect_candidate_urls(login_page)
            if existing_token := _extract_param_from_urls(initial_candidates, "token"):
                return existing_token

            parser = _CASFormParser()
            parser.feed(login_page.text)
            form = parser.find_login_form()
            if form is None:
                raise CalendintAPIError(
                    502,
                    "Could not find the CAMPUS CAS login form at the authentication endpoint.",
                )

            action_url = urljoin(str(login_page.url), form["action"] or str(login_page.url))
            payload = dict(form["inputs"])
            payload["username"] = username
            payload["password"] = password

            auth_resp = await cas_http.post(action_url, data=payload)
            candidates = _collect_candidate_urls(auth_resp)

            token = _extract_param_from_urls(candidates, "token")
            if token:
                return token

            error = _extract_param_from_urls(candidates, "error")
            if error:
                raise CalendintAPIError(401, f"CAMPUS authentication failed: {error}")

            raise CalendintAPIError(
                401,
                "CAMPUS CAS authentication failed: invalid credentials or no token returned.",
            )

    async def _login_locked(
        self,
        username: str,
        password: str,
        *,
        save_session: bool = True,
        auth_source: str = "login",
    ) -> dict[str, Any]:
        token = await self._authenticate_campus_token(username, password)
        user = await self._fetch_me_with_token(token)
        self.session = SessionState(
            mode="authenticated",
            access_token=token,
            user=user,
            auth_source=auth_source,
        )
        # Keep credentials in memory only for transparent re-authentication on 401.
        self._configured_username = username
        self._configured_password = password
        self._initialized = True
        if save_session:
            self._save_session_file(token, user)
        return self.status()

    async def login(
        self,
        username: str,
        password: str,
        *,
        save_session: bool = True,
    ) -> dict[str, Any]:
        """Authenticate via CAMPUS CAS and optionally persist the JWT locally."""
        cleaned_user = username.strip()
        if not cleaned_user or not password:
            raise CalendintAPIError(400, "Both username and password are required.")
        async with self._auth_lock:
            return await self._login_locked(
                cleaned_user,
                password,
                save_session=save_session,
                auth_source="login",
            )

    async def set_token(
        self,
        token: str,
        *,
        save_session: bool = True,
        auth_source: str = "token",
    ) -> dict[str, Any]:
        """Verify and activate a Calend'INT JWT token."""
        cleaned_token = token.strip()
        if cleaned_token.lower().startswith("bearer "):
            cleaned_token = cleaned_token[7:].strip()
        if not cleaned_token:
            raise CalendintAPIError(400, "A non-empty JWT token is required.")

        async with self._auth_lock:
            user = await self._fetch_me_with_token(cleaned_token)
            self.session = SessionState(
                mode="authenticated",
                access_token=cleaned_token,
                user=user,
                auth_source=auth_source,
            )
            self._initialized = True
            if save_session:
                self._save_session_file(cleaned_token, user)
            return self.status()

    async def reload_session_file(self) -> dict[str, Any]:
        """Reload and validate the token stored in the local session file."""
        async with self._auth_lock:
            data = self._load_session_file_data()
            if data is None:
                raise CalendintAPIError(
                    401,
                    "No valid local Calend'INT session file was found.",
                )
            user = await self._fetch_me_with_token(data["access_token"])
            self.session = SessionState(
                mode="authenticated",
                access_token=data["access_token"],
                user=user,
                auth_source="session_file",
            )
            self._initialized = True
            return self.status()

    async def logout(self, *, clear_saved_session: bool = True) -> dict[str, Any]:
        """Clear in-memory auth state and optionally remove the local session file."""
        async with self._auth_lock:
            self.session = SessionState()
            self._configured_token = None
            self._configured_username = None
            self._configured_password = None
            self._initialized = True
            if clear_saved_session:
                self._delete_session_file()
            return self.status()

    async def ensure_session(self) -> None:
        """Lazily resolve authentication state once, defaulting to anonymous public access."""
        if self._initialized:
            return
        async with self._auth_lock:
            if self._initialized:
                return
            self._initialized = True

            if self.session.is_authenticated:
                return

            if self._configured_token:
                try:
                    user = await self._fetch_me_with_token(self._configured_token)
                    self.session = SessionState(
                        mode="authenticated",
                        access_token=self._configured_token,
                        user=user,
                        auth_source="env_token",
                    )
                    return
                except CalendintAPIError as exc:
                    if exc.status_code != 401:
                        raise
                    self._configured_token = None
                    self.session = SessionState()

            saved = self._load_session_file_data()
            if saved is not None:
                self.session = SessionState(
                    mode="authenticated",
                    access_token=saved["access_token"],
                    user=saved["user"],
                    auth_source="session_file",
                )
                return

            if self._configured_username and self._configured_password:
                await self._login_locked(
                    self._configured_username,
                    self._configured_password,
                    save_session=True,
                    auth_source="env_credentials",
                )
                return

            self.session = SessionState()

    async def _handle_unauthorized(self, *, require_auth: bool) -> bool:
        """Handle a 401 response for an authenticated request.

        Returns True if the request should be retried, False otherwise.
        """
        async with self._auth_lock:
            if self._configured_username and self._configured_password:
                try:
                    await self._login_locked(
                        self._configured_username,
                        self._configured_password,
                        save_session=(self.session.auth_source in ("session_file", "login", "env_credentials")),
                        auth_source=self.session.auth_source or "env_credentials",
                    )
                    return True
                except (CalendintAPIError, httpx.HTTPError):
                    pass

            if self.session.auth_source == "session_file":
                self._delete_session_file()
            self.session = SessionState()

            return not require_auth

    # ------------------------------------------------------------------
    # Core HTTP request helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _clean_params(params: dict[str, Any] | None) -> dict[str, Any] | None:
        if not params:
            return None
        return {k: v for k, v in params.items() if v is not None}

    @staticmethod
    def _raise_for_response(resp: httpx.Response) -> None:
        details: Any = None
        message = resp.reason_phrase or "Request failed"
        try:
            body = resp.json()
            if isinstance(body, dict):
                detail = body.get("detail")
                if isinstance(detail, str):
                    message = detail
                    details = body
                elif detail is not None:
                    details = detail
                    message = str(detail)
                elif isinstance(body.get("message"), str):
                    message = body["message"]
                    details = body
                else:
                    details = body
            else:
                details = body
                message = str(body)
        except ValueError:
            text = resp.text.strip()
            if text:
                message = text[:500]
        raise CalendintAPIError(resp.status_code, message, details=details)

    def _parse_json_or_raise(self, resp: httpx.Response) -> Any:
        if resp.status_code >= 400:
            self._raise_for_response(resp)
        if resp.status_code == 204 or not resp.content:
            return {"ok": True}
        content_type = resp.headers.get("content-type", "")
        if "json" in content_type:
            return resp.json()
        return {"text": resp.text}

    async def request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        json: Any = None,
        files: Any = None,
        headers: dict[str, str] | None = None,
        require_auth: bool = False,
        skip_session: bool = False,
        raw: bool = False,
    ) -> Any:
        """Perform an API request with lazy session resolution and 401 handling."""
        if not skip_session:
            await self.ensure_session()

        if require_auth and not self.session.is_authenticated:
            raise CalendintAPIError(401, AUTH_REQUIRED_MESSAGE)

        http = self._get_http()
        cleaned_params = self._clean_params(params)

        for attempt in range(2):
            req_headers = dict(headers or {})
            was_authenticated = not skip_session and self.session.is_authenticated
            if was_authenticated and self.session.access_token:
                req_headers.setdefault(
                    "Authorization", f"Bearer {self.session.access_token}"
                )

            resp = await http.request(
                method,
                path,
                params=cleaned_params,
                json=json,
                files=files,
                headers=req_headers,
            )

            if resp.status_code == 401 and was_authenticated and attempt == 0:
                should_retry = await self._handle_unauthorized(require_auth=require_auth)
                if should_retry:
                    continue
                raise CalendintAPIError(
                    401,
                    "Calend'INT session expired. Please log in again.",
                )

            if raw:
                if resp.status_code >= 400:
                    self._raise_for_response(resp)
                return resp

            return self._parse_json_or_raise(resp)

        raise CalendintAPIError(401, "Calend'INT session expired. Please log in again.")

    async def get(
        self,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        require_auth: bool = False,
        skip_session: bool = False,
    ) -> Any:
        return await self.request(
            "GET",
            path,
            params=params,
            require_auth=require_auth,
            skip_session=skip_session,
        )

    async def post(
        self,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        json: Any = None,
        files: Any = None,
        headers: dict[str, str] | None = None,
        require_auth: bool = False,
        skip_session: bool = False,
    ) -> Any:
        return await self.request(
            "POST",
            path,
            params=params,
            json=json,
            files=files,
            headers=headers,
            require_auth=require_auth,
            skip_session=skip_session,
        )

    async def put(
        self,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        json: Any = None,
        require_auth: bool = False,
    ) -> Any:
        return await self.request(
            "PUT",
            path,
            params=params,
            json=json,
            require_auth=require_auth,
        )

    async def patch(
        self,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        json: Any = None,
        require_auth: bool = False,
    ) -> Any:
        return await self.request(
            "PATCH",
            path,
            params=params,
            json=json,
            require_auth=require_auth,
        )

    async def delete(
        self,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        require_auth: bool = False,
    ) -> Any:
        return await self.request(
            "DELETE",
            path,
            params=params,
            require_auth=require_auth,
        )

    async def get_raw(
        self,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        require_auth: bool = False,
    ) -> httpx.Response:
        return await self.request(
            "GET",
            path,
            params=params,
            require_auth=require_auth,
            raw=True,
        )

    async def upload_local_file(
        self,
        path: str,
        local_file_path: str | Path,
        *,
        field_name: str = "file",
        require_auth: bool = True,
    ) -> Any:
        """Upload a local file via multipart/form-data to the given API endpoint."""
        resolved = Path(local_file_path).expanduser().resolve()
        if not resolved.is_file():
            raise FileNotFoundError(f"Local file not found: {resolved}")
        guessed_mime = mimetypes.guess_type(resolved.name)[0] or "application/octet-stream"
        data = resolved.read_bytes()
        return await self.post(
            path,
            files={field_name: (resolved.name, data, guessed_mime)},
            require_auth=require_auth,
        )
