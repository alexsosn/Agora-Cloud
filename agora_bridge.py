"""Read-only CAL stdio bridge with one upstream process per service lifespan."""
import asyncio
import contextvars
import hmac
import json
import os
from contextlib import asynccontextmanager
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.server.lowlevel import Server
from mcp.server.streamable_http_manager import StreamableHTTPSessionManager
from mcp.types import CallToolResult, TextContent

ROOT = Path(__file__).resolve().parent
ALLOW = frozenset({"cal_lexicon_lookup"})
KEYED = frozenset({"cal_token_analysis_api", "cal_kwic_api", "cal_colloc_api"})
COMMAND = "uvx"
ARGS = ["--constraint", str(ROOT / "agora/cal-constraints.txt"),
        "--from", "cal-mcp==0.7.1", "cal-mcp"]
authorized = contextvars.ContextVar("authorized", default=False)
_session = None
_tools = []
_lock = asyncio.Lock()
_pending = 0

def upstream_env():
    env = {k: os.environ[k] for k in ("PATH", "HOME", "LANG", "SSL_CERT_FILE", "SSL_CERT_DIR") if k in os.environ}
    # Enable keyed access only when a separate gateway credential is configured.
    if os.environ.get("AGORA_ACCESS_TOKEN") and os.environ.get("CAL_API_KEY"):
        env["CAL_API_KEY"] = os.environ["CAL_API_KEY"]
    return env

@asynccontextmanager
async def upstream():
    params = StdioServerParameters(command=COMMAND, args=ARGS, env=upstream_env())
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            yield session

def permitted(tools, private=False):
    allow = ALLOW | KEYED if private else ALLOW
    return [tool for tool in tools if tool.name in allow]

def is_authorized(headers):
    expected = os.environ.get("AGORA_ACCESS_TOKEN", "")
    supplied = dict(headers).get(b"authorization", b"")
    return bool(expected and os.environ.get("CAL_API_KEY") and hmac.compare_digest(supplied, b"Bearer " + expected.encode()))

def error(message):
    return CallToolResult(isError=True, content=[TextContent(type="text", text=message)])

server = Server("agora-cal")

@server.list_tools()
async def list_tools():
    return permitted(_tools, authorized.get())

@server.call_tool()
async def call_tool(name, arguments):
    global _pending
    if name not in {t.name for t in permitted(_tools, authorized.get())}:
        return error("Tool not allowed")
    if not isinstance(arguments, dict) or len(json.dumps(arguments)) > 2000:
        return error("Invalid or excessive arguments")
    if _session is None or _pending >= 6:
        return error("Service unavailable or queue full")
    _pending += 1
    try:
        async with asyncio.timeout(180):
            async with _lock:
                return await _session.call_tool(name, arguments)
    except TimeoutError:
        return error("Request timed out")
    finally:
        _pending -= 1

manager = StreamableHTTPSessionManager(app=server, stateless=True, json_response=True)

@asynccontextmanager
async def bridge_lifespan():
    global _session, _tools
    async with upstream() as session:
        _session = session
        _tools = (await session.list_tools()).tools
        try:
            async with manager.run():
                yield
        finally:
            _session = None
            _tools = []

async def endpoint(scope, receive, send):
    token = authorized.set(is_authorized(scope.get("headers", [])))
    try:
        await manager.handle_request(scope, receive, send)
    finally:
        authorized.reset(token)
