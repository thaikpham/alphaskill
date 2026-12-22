"""The server for the ChatGPT, Gemini and Claude apps with the user's own data: MCP over HTTP behind a login (OAuth 2.1, as those apps expect).

    alphaskill serve --login https://kho.example.com      listens on 127.0.0.1; a tunnel brings that address here

The data stays in the folder of this machine. One user, one key: whoever has the key can read and correct everything, so it is made here (144 random
bits) and never chosen by hand. Everything handed out (clients, codes, tokens) is signed with it and nothing is stored: deleting the key file and
restarting signs every app out."""
from __future__ import annotations

import asyncio
import base64
import hashlib
import hmac
import html
import json
import os
import secrets
import sys
import threading
import time
from urllib.parse import urlsplit

from mcp.server.auth.provider import (AccessToken, AuthorizationCode, AuthorizationParams, AuthorizeError, ProviderTokenVerifier, RefreshToken,
                                      RegistrationError, TokenError, construct_redirect_uri)
from mcp.server.auth.settings import AuthSettings, ClientRegistrationOptions
from mcp.server.transport_security import TransportSecuritySettings
from mcp.shared.auth import OAuthClientInformationFull, OAuthToken
from mcp.types import ToolAnnotations
from starlette.requests import Request
from starlette.responses import HTMLResponse, RedirectResponse, Response

from . import paths, server, sync

KEY_FILE = paths.CONFIG.with_name("login.key")
# Where each app takes the user back to after the login (Google: developers.google.com/connected-apps/mcp/oauth).
APPS = ("chatgpt.com", "oauth-redirect.googleusercontent.com", "oauth-redirect-sandbox.googleusercontent.com", "claude.ai", "claude.com")
HERE = ("localhost", "127.0.0.1")
SCOPE = "alphaskill"
HOUR = 3600
LIFE = {"login": HOUR // 6, "code": 60, "access": HOUR, "refresh": 60 * 24 * HOUR}


def load_key() -> tuple[str, bool]:
    """(key, just made). SONY_VN_LOGIN_KEY wins, for machines without a home folder that lasts."""
    key = os.environ.get("SONY_VN_LOGIN_KEY", "").strip()
    if key:
        if len(key) < 24:
            raise SystemExit("SONY_VN_LOGIN_KEY phải dài ít nhất 24 ký tự ngẫu nhiên")
        return key, False
    if KEY_FILE.exists():
        return KEY_FILE.read_text(encoding="utf-8").strip(), False
    key = secrets.token_urlsafe(18)
    KEY_FILE.parent.mkdir(parents=True, exist_ok=True)
    with os.fdopen(os.open(KEY_FILE, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8") as f:
        f.write(key + "\n")
    return key, True


class Login:
    """What the MCP SDK asks for (OAuthAuthorizationServerProvider); the SDK itself checks PKCE, redirect addresses, client secrets and expiry."""

    def __init__(self, url: str, key: str, apps: tuple = ()):
        self.url, self.key, self.apps = url.rstrip("/"), key, (*APPS, *apps)
        self.resource = f"{self.url}/mcp"
        self.used: dict[str, float] = {}  # codes already exchanged, until they would have expired

    # ---- signed values
    def _mac(self, text: str) -> str:
        return base64.urlsafe_b64encode(hmac.new(self.key.encode(), text.encode(), hashlib.sha256).digest()).decode().rstrip("=")

    def sign(self, kind: str, **data) -> str:
        data = {"k": kind, "id": secrets.token_urlsafe(9), **({"exp": int(time.time()) + LIFE[kind]} if kind in LIFE else {}), **data}
        body = base64.urlsafe_b64encode(json.dumps(data, separators=(",", ":")).encode()).decode().rstrip("=")
        return f"{body}.{self._mac(body)}"

    def read(self, kind: str, value: str) -> dict | None:
        body, _, mac = (value or "").partition(".")
        if not hmac.compare_digest(mac.encode(), self._mac(body).encode()):
            return None
        data = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
        return data if data["k"] == kind and data.get("exp", time.time() + 1) > time.time() else None

    # ---- clients: an app registers itself, and its own id carries what it registered
    async def register_client(self, client: OAuthClientInformationFull) -> None:
        for uri in client.redirect_uris or []:
            u = urlsplit(str(uri))
            if not (u.scheme == "https" and u.hostname in self.apps or u.scheme == "http" and u.hostname in HERE):
                print(f"alphaskill: từ chối ứng dụng trả về {u.hostname!r}. Nếu đúng là ứng dụng của bạn, chạy lại với --app {u.hostname}", file=sys.stderr)
                raise RegistrationError("invalid_redirect_uri", f"{u.hostname} is not an app this server knows")
        client.client_id = self.sign("client", uris=[str(u) for u in client.redirect_uris or []], name=(client.client_name or "")[:60],
                                     auth=client.token_endpoint_auth_method, scope=client.scope)
        if client.client_secret:
            client.client_secret = self._mac("secret:" + client.client_id)

    async def get_client(self, client_id: str) -> OAuthClientInformationFull | None:
        c = self.read("client", client_id)
        return c and OAuthClientInformationFull(client_id=client_id, redirect_uris=c["uris"], client_name=c["name"], token_endpoint_auth_method=c["auth"],
                                                client_secret=None if c["auth"] == "none" else self._mac("secret:" + client_id), scope=c["scope"])

    # ---- login page
    async def authorize(self, client: OAuthClientInformationFull, params: AuthorizationParams) -> str:
        if params.resource and params.resource.rstrip("/") not in (self.resource, self.url):
            raise AuthorizeError("invalid_request", "unknown resource")
        ask = self.sign("login", client=client.client_id, uri=str(params.redirect_uri), given=params.redirect_uri_provided_explicitly,
                        challenge=params.code_challenge, state=params.state)
        return construct_redirect_uri(f"{self.url}/login", ask=ask)

    async def page(self, request: Request) -> Response:
        sent = await request.form() if request.method == "POST" else {}
        ask = str(sent.get("ask") or request.query_params.get("ask") or "")
        a = self.read("login", ask)
        if not a:
            return self._html("Liên kết đăng nhập đã hết hạn. Quay lại ứng dụng và nối lại.", status=400)
        if request.method == "POST":
            if hmac.compare_digest(str(sent.get("key") or "").strip().encode(), self.key.encode()):
                code = self.sign("code", client=a["client"], uri=a["uri"], given=a["given"], challenge=a["challenge"])
                return RedirectResponse(construct_redirect_uri(a["uri"], code=code, state=a["state"]), 302, {"Cache-Control": "no-store"})
            await asyncio.sleep(0.5)
        app, host = self.read("client", a["client"]) or {"name": ""}, urlsplit(a["uri"]).hostname
        wrong = "<p class=bad>Khóa không đúng.</p>" if request.method == "POST" else ""
        return self._html(f"<b>{html.escape(app['name'] or host)}</b> ({html.escape(host)}) muốn đọc và ghi kho dữ liệu Sony Alpha Việt của bạn.</p>{wrong}"
                          f'<form method=post action="/login"><input type=hidden name=ask value="{html.escape(ask)}">'
                          "<label>Khóa đăng nhập <input type=password name=key autofocus autocomplete=current-password></label><button>Cho phép</button></form><p>"
                          "Chỉ nhập khóa nếu chính bạn vừa bấm nối trong ứng dụng đó.", form=f"{urlsplit(a['uri']).scheme}://{urlsplit(a['uri']).netloc}",
                          status=401 if wrong else 200)

    def _html(self, body: str, form: str = "", status: int = 200) -> HTMLResponse:
        return HTMLResponse('<!doctype html><html lang=vi><meta charset=utf-8><meta name=viewport content="width=device-width"><title>Sony Alpha Việt</title>'
                            "<style>body{font:16px/1.5 system-ui;max-width:26rem;margin:12vh auto;padding:0 1rem}input{display:block;width:100%;box-sizing:border-box;"
                            "font:inherit;padding:.6rem;margin:.3rem 0 1rem}button{font:inherit;padding:.6rem 1.2rem}.bad{color:#b00020}</style>"
                            f"<h1>Sony Alpha Việt</h1><p>{body}</p></html>", status, {
                                "Cache-Control": "no-store", "Referrer-Policy": "no-referrer", "X-Frame-Options": "DENY",
                                "Content-Security-Policy": f"default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'none'; form-action 'self' {form}".strip()})

    # ---- codes and tokens
    async def load_authorization_code(self, client, code: str) -> AuthorizationCode | None:
        c = self.read("code", code)
        if not c or c["client"] != client.client_id or c["id"] in self.used:
            return None
        return AuthorizationCode(code=code, scopes=[SCOPE], expires_at=c["exp"], client_id=c["client"], code_challenge=c["challenge"],
                                 redirect_uri=c["uri"], redirect_uri_provided_explicitly=c["given"], resource=self.resource)

    async def exchange_authorization_code(self, client, code: AuthorizationCode) -> OAuthToken:
        c = self.read("code", code.code)
        if not c or c["id"] in self.used:
            raise TokenError("invalid_grant", "code already used")
        self.used = {**{k: t for k, t in self.used.items() if t > time.time()}, c["id"]: c["exp"]}
        return self._tokens(client.client_id)

    async def load_refresh_token(self, client, token: str) -> RefreshToken | None:
        r = self.read("refresh", token)
        return RefreshToken(token=token, client_id=r["client"], scopes=[SCOPE], expires_at=r["exp"]) if r and r["client"] == client.client_id else None

    async def exchange_refresh_token(self, client, token: RefreshToken, scopes: list[str]) -> OAuthToken:
        return self._tokens(client.client_id)

    async def load_access_token(self, token: str) -> AccessToken | None:
        t = self.read("access", token)
        return t and AccessToken(token=token, client_id=t["client"], scopes=[SCOPE], expires_at=t["exp"], resource=self.resource)

    async def revoke_token(self, token) -> None:
        """Not offered: signed values cannot be taken back one by one. Deleting the key file takes all of them back."""

    def _tokens(self, client_id: str) -> OAuthToken:
        return OAuthToken(access_token=self.sign("access", client=client_id), refresh_token=self.sign("refresh", client=client_id),
                          expires_in=LIFE["access"], scope=SCOPE)


# These need files or programs of the machine the user sits at, or fetch an address the caller names (this server can reach the home network).
LOCAL_ONLY = ("xls_read", "xls_write", "xls_review", "xls_apply_agreed", "obsidian_export", "obsidian_import", "obsidian_audit_note", "ingest_docs",
              "ingest_helpguide", "colorlab_pack")


def make_private() -> None:
    """All of the user's data and the tools that learn, but no file path or web address that comes from a caller."""
    server.OWN_FILES = False
    os.environ["SONY_VN_NO_NET"] = "1"
    tools = server.mcp._tool_manager._tools
    for name in LOCAL_ONLY:
        tools.pop(name, None)
    tools["colorlab_html"].annotations = ToolAnnotations(readOnlyHint=True, openWorldHint=False)
    tools["citation_checker"].annotations = ToolAnnotations(readOnlyHint=True, openWorldHint=False)
    server.mcp._mcp_server.instructions = server.mcp._mcp_server.instructions.replace(server.FIRST, server.WHEN + (  # the apps cannot read the skill
        'gọi get_guidelines(section="lessons") rồi mới trả lời; người dùng sửa thì gọi record_lesson.'))


def build_app(url: str, key: str, apps: tuple = ()):
    """The ASGI app: /mcp and the login. No REST and no landing page here, they have no login."""
    u = urlsplit(url)
    if not (u.scheme == "https" or u.scheme == "http" and u.hostname in HERE) or not u.hostname or u.path.strip("/") or u.query:
        raise SystemExit("--login cần địa chỉ gốc dạng https://ten-mien, không kèm đường dẫn")
    make_private()
    login, mcp = Login(url, key, apps), server.mcp
    mcp.settings.stateless_http = mcp.settings.json_response = True
    mcp.settings.transport_security = TransportSecuritySettings(allowed_hosts=[u.netloc, "127.0.0.1:*", "localhost:*"],
                                                                allowed_origins=[login.url, *(f"https://{a}" for a in login.apps)])
    mcp.settings.auth = AuthSettings(issuer_url=login.url, resource_server_url=login.resource, required_scopes=[SCOPE], validate_token_resource=True,
                                     client_registration_options=ClientRegistrationOptions(enabled=True, valid_scopes=[SCOPE], default_scopes=[SCOPE]))
    mcp._auth_server_provider, mcp._token_verifier = login, ProviderTokenVerifier(login)
    mcp.custom_route("/login", methods=["GET", "POST"])(login.page)
    return mcp.streamable_http_app()


def keep_in_step(data, lock, every: int = 60) -> threading.Thread:
    """The apps never say that a conversation is over, so save and push what was learned every minute, and pull every ten."""
    def run():
        n = 0
        while True:
            time.sleep(every)
            n += 1
            with lock:
                done = sync.end(data)
            if n % 10 == 0:
                done = sync.pull(data, lock)
            if not done["ok"]:
                print(f"sony-alpha-viet: chưa đồng bộ được bộ nhớ: {done.get('why')}", file=sys.stderr)
    t = threading.Thread(target=run, daemon=True)
    t.start()
    return t


def serve(url: str, host: str, port: int, apps: tuple = ()) -> None:
    import uvicorn
    key, new = load_key()
    app = build_app(url, key, apps)
    if new:
        print(f"Khóa đăng nhập (chỉ hiện lần này, lưu ở {KEY_FILE}):\n\n    {key}\n", file=sys.stderr)
    print(f"Địa chỉ nối trong ứng dụng: {url.rstrip('/')}/mcp", file=sys.stderr)
    sync.start_background_pull(server.DATA, server.LOCK)
    keep_in_step(server.DATA, server.LOCK)
    uvicorn.run(app, host=host, port=port, log_level="warning")
