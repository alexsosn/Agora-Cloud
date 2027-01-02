"""Read-only CAL stdio bridge with one upstream process per service lifespan."""
import asyncio
import contextvars
import hmac
import base64
import time
import re
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.hazmat.primitives.serialization import load_pem_public_key
from cryptography.exceptions import InvalidSignature
import research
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
KEYED = frozenset({
    "cal_token_analysis_api", "cal_kwic_api", "cal_colloc_api",
    "cal_line_analysis_api", "cal_greek_text_api", "cal_compare_api",
})
COMMAND = "uvx"
ARGS = ["--constraint", str(ROOT / "agora/cal-constraints.txt"),
        "--from", "cal-mcp==0.10.0", "cal-mcp"]
authorized = contextvars.ContextVar("authorized", default=False)
_session = None
_tools = []
_lock = asyncio.Lock()
_pending = 0

# The upstream deployment records its own Hub ID. Duplicates have a different
# SPACE_ID and must provide their own key, even if they copied this file.
_reference = ROOT / "agora/reference-space.txt"
REFERENCE_SPACE_ID = _reference.read_text().strip().lower() if _reference.exists() else ""

# Public verification key for short-lived signatures from the owner Site.
SITE_PUBLIC_KEY = load_pem_public_key(b"""-----BEGIN PUBLIC KEY-----
MCowBQYDK2VwAyEAv/IIBlfEDDSzg1IBxyNqbA0X96bUm/LB/fFxE/+5fUY=
-----END PUBLIC KEY-----
""")
seen = {}


def site_identity():
    """Only the original Space trusts the bundled verification key."""
    host = os.environ.get("SPACE_HOST", "").split(",")[0].lower()
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,62}\.hf\.space", host):
        return None
    if REFERENCE_SPACE_ID and os.environ.get("SPACE_ID", "").lower() == REFERENCE_SPACE_ID:
        return SITE_PUBLIC_KEY, host.encode("ascii")
    raw = os.environ.get("AGORA_SITE_PUBLIC_KEY", "")
    if not raw:
        return None
    try:
        key = Ed25519PublicKey.from_public_bytes(base64.b64decode(raw, validate=True))
    except ValueError:
        return None
    return key, host.encode("ascii")


def verify_signature(token):
    try:
        version, stamp, nonce, signature = token.split(b".")
        now = int(time.time())
        if version != b"agora-v1" or abs(now-int(stamp)) > 60 or len(nonce)!=36:
            return False
        identity = site_identity()
        if identity is None:
            return False
        key, host = identity
        key.verify(base64.b64decode(signature, validate=True),
                   host + b"/" + token.rsplit(b".", 1)[0])
        for old in [k for k, expires in seen.items() if expires < now]:
            del seen[old]
        if nonce in seen:
            return False
        seen[nonce] = int(stamp) + 60
        return True
    except (ValueError, InvalidSignature):
        return False


def gateway(headers):
    header = dict(headers).get(b"authorization", b"")
    if not header.startswith(b"Bearer "):
        return False
    token = header[7:]
    if verify_signature(token):
        return True
    expected = os.environ.get("AGORA_ACCESS_TOKEN", "")
    return bool(expected and hmac.compare_digest(token, expected.encode()))


def upstream_env():
    env = {k: os.environ[k] for k in ("PATH", "HOME", "LANG", "SSL_CERT_FILE", "SSL_CERT_DIR") if k in os.environ}
    # Enable keyed access only when a separate gateway credential is configured.
    if (site_identity() or os.environ.get("AGORA_ACCESS_TOKEN")) and os.environ.get("CAL_API_KEY"):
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
    return bool(os.environ.get("CAL_API_KEY") and gateway(headers))

def error(message):
    return CallToolResult(isError=True, content=[TextContent(type="text", text=message)])

server = Server("agora-cal")

@server.list_tools()
async def list_tools():
    if not authorized.get():
        return []
    return permitted(_tools, bool(os.environ.get("CAL_API_KEY"))) + research.PRIVATE

@server.call_tool()
async def call_tool(name, arguments):
    global _pending
    if not authorized.get():
        return error("Authorization required")
    if not isinstance(arguments, dict) or len(json.dumps(arguments, ensure_ascii=False)) > 12000:
        return error("Invalid or excessive arguments")
    if authorized.get() and name in research.NAMES:
        return await research.dispatch(name, arguments, cal_call, _tools)
    if name not in ALLOW and not (authorized.get() and name in KEYED):
        return error("Tool not allowed")
    return await cal_call(name,arguments)


async def cal_call(name, arguments):
    global _pending
    if name in KEYED and not os.environ.get("CAL_API_KEY"):
        return error("CAL_API_KEY missing on the Space")
    if name not in research.ALLOW["cal"] or name not in {t.name for t in _tools}:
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
    token = authorized.set(gateway(scope.get("headers", [])))
    try:
        await manager.handle_request(scope, receive, send)
    finally:
        authorized.reset(token)
