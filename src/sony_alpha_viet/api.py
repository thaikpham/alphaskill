"""HTTP API for alphaskill: MCP (Streamable HTTP) at /mcp and REST JSON at /v1/<tool>.

GET  /v1                    -> version, data counts, every tool with its JSON-schema params
GET  /v1/<tool>?arg=value   -> call a tool with query parameters
POST /v1/<tool>  {"arg": …} -> call a tool with a JSON body

Local:   uv run sony-alpha-viet-mcp --http --read-only        Vercel: `api/index.py` (vercel.json rewrites every path to it).
"""
from __future__ import annotations

import asyncio
import faulthandler
import json

import anyio
from starlette.requests import Request
from starlette.responses import HTMLResponse, JSONResponse, Response

from . import server

CORS = {"Access-Control-Allow-Origin": "*", "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
        "Access-Control-Allow-Headers": "content-type, mcp-protocol-version, mcp-session-id"}


def _version() -> str:
    try:
        from importlib.metadata import version
        return version("sony-alpha-viet")
    except Exception:
        return "dev"


def _coerce(value: str, spec: dict):
    """Query strings are text; turn them into the type the tool's schema declares."""
    kind = spec.get("type") or next((x.get("type") for x in spec.get("anyOf", []) if x.get("type") != "null"), "string")
    if kind == "integer":
        return int(value)
    if kind == "number":
        return float(value)
    if kind == "boolean":
        return value.lower() in ("1", "true", "yes", "on")
    if kind in ("array", "object"):
        return json.loads(value)
    return value


def _json(data, status: int = 200) -> JSONResponse:
    return JSONResponse(data, status_code=status, headers=CORS)


async def index(request: Request) -> JSONResponse:
    tools = server.mcp._tool_manager._tools
    return _json({"name": "sony-alpha-viet", "version": _version(), "mcp": "/mcp", "rest": "/v1/<tool>",
                  "data": server.data_info(),
                  "tools": {n: {"description": (t.description or "").strip().split("\n")[0],
                                "params": t.parameters.get("properties", {}),
                                "required": t.parameters.get("required", [])} for n, t in sorted(tools.items())}})


async def call(request: Request) -> Response:
    if request.method == "OPTIONS":
        return Response(status_code=204, headers=CORS)
    name = request.path_params["tool"]
    tool = server.mcp._tool_manager._tools.get(name)
    if tool is None:
        return _json({"error": f"không có tool '{name}'", "tools": "/v1"}, 404)
    props = tool.parameters.get("properties", {})
    try:
        if request.method == "GET":
            args = {k: _coerce(v, props.get(k, {})) for k, v in request.query_params.items()}
        else:
            args = await request.json()
            if not isinstance(args, dict):
                raise ValueError("body phải là một JSON object")
        return _json(await tool.run(args))
    except Exception as e:  # bad arguments or a tool error: the caller can fix and retry
        return _json({"error": str(e)[:500]}, 400)


class BodyLimit:
    """ASGI: refuse a request body over `most` bytes before anything holds it in memory."""

    def __init__(self, app, most: int):
        self.app, self.most = app, most

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        told = dict(scope["headers"]).get(b"content-length", b"")
        if told.isdigit() and int(told) > self.most:
            return await _json({"error": f"tối đa {self.most // 1000} KB mỗi yêu cầu"}, 413)(scope, receive, send)
        got = 0

        async def counted():  # no Content-Length: count what comes in
            nonlocal got
            message = await receive()
            got += len(message.get("body", b""))
            if got > self.most:
                raise ValueError(f"tối đa {self.most // 1000} KB mỗi yêu cầu")
            return message
        return await self.app(scope, counted, send)


async def _alive(limit: float) -> None:
    """One regular expression that explodes holds the whole interpreter: no other request is answered and no Python code can stop it. This timer
    is not Python: when the event loop has not moved for `limit` seconds the process ends, and the Worker starts a new container."""
    try:
        while True:
            faulthandler.dump_traceback_later(limit, exit=True)
            await anyio.sleep(limit / 4)
    finally:
        faulthandler.cancel_dump_traceback_later()


def run(app, host: str, port: int, watch: bool = False, limit: float = 30) -> None:
    import uvicorn

    async def serve():  # no access log: the address of a GET holds the text somebody sent (PRIVACY.md)
        async with anyio.create_task_group() as tg:
            if watch:
                tg.start_soon(_alive, limit)
            await uvicorn.Server(uvicorn.Config(app, host=host, port=port, access_log=False)).serve()
            tg.cancel_scope.cancel()
    try:
        anyio.run(serve)
    except (KeyboardInterrupt, asyncio.CancelledError):  # Ctrl+C (the second one: Python 3.10); uvicorn has already shut down
        pass


def build_app():
    """The ASGI app (MCP + REST). `server.mcp` is a module singleton, so build once per process."""
    import os
    from pathlib import Path
    from mcp.server.transport_security import TransportSecuritySettings

    # Read landing page once at build time
    landing_html = (Path(__file__).parent / "landing.html").read_text(encoding="utf-8")

    def landing(request: Request) -> HTMLResponse:
        return HTMLResponse(landing_html)

    mcp = server.mcp
    mcp.settings.stateless_http = True   # serverless: no session affinity between requests
    mcp.settings.json_response = True
    # /mcp keeps DNS-rebinding protection: only these Host headers (Vercel sets VERCEL_URL per deployment).
    hosts = ["127.0.0.1:*", "localhost:*", "api.alphacolorlab.com",
             *(os.environ.get(k) for k in ("VERCEL_URL", "VERCEL_PROJECT_PRODUCTION_URL") if os.environ.get(k)),
             *filter(None, os.environ.get("SONY_VN_HOSTS", "").split(","))]
    mcp.settings.transport_security = TransportSecuritySettings(
        allowed_hosts=hosts, allowed_origins=["https://alphacolorlab.com", "https://www.alphacolorlab.com",
                                              "http://localhost:*", "http://127.0.0.1:*"])
    mcp.custom_route("/v1", methods=["GET"])(index)
    mcp.custom_route("/v1/{tool}", methods=["GET", "POST", "OPTIONS"])(call)
    mcp.custom_route("/", methods=["GET"])(landing)
    return BodyLimit(mcp.streamable_http_app(), 400_000)  # 60,000 Vietnamese characters, each written as \u1ea3
