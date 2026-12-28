"""Experimental read-only stdio-to-HTTP MCP bridge; not mounted publicly yet."""
import asyncio
import os
from contextlib import asynccontextmanager
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.server.lowlevel import Server
from mcp.server.streamable_http_manager import StreamableHTTPSessionManager
from mcp.types import CallToolResult, TextContent

ROOT = Path(__file__).resolve().parent
# Explicitly reviewed pilot. Do not expose every discovered tool automatically.
ALLOW = frozenset({"cal_lexicon_lookup"})
COMMAND = "uvx"
ARGS = ["--constraint", str(ROOT / "agora/cal-constraints.txt"),
        "--from", "cal-mcp==0.7.1", "cal-mcp"]

@asynccontextmanager
async def upstream():
    # Do not forward deployment secrets, API keys or other credentials.
    env = {k: os.environ[k] for k in ("PATH", "HOME", "LANG", "SSL_CERT_FILE", "SSL_CERT_DIR") if k in os.environ}
    params = StdioServerParameters(command=COMMAND, args=ARGS, env=env)
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            yield session

def permitted(tools):
    return [tool for tool in tools if tool.name in ALLOW]

server = Server("agora-cal-pilot")
lock = asyncio.Lock()

@server.list_tools()
async def list_tools():
    async with lock, asyncio.timeout(90):
        async with upstream() as session:
            return permitted((await session.list_tools()).tools)

@server.call_tool()
async def call_tool(name, arguments):
    if name not in ALLOW:
        return CallToolResult(isError=True, content=[TextContent(type="text", text="Tool not allowed")])
    if not isinstance(arguments, dict) or len(str(arguments)) > 2000:
        return CallToolResult(isError=True, content=[TextContent(type="text", text="Invalid or excessive arguments")])
    async with lock, asyncio.timeout(90):
        async with upstream() as session:
            result = await session.call_tool(name, arguments)
            return result

manager = StreamableHTTPSessionManager(app=server, stateless=True, json_response=True)
