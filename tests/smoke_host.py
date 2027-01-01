"""Exercise the actual CAL subprocess over Streamable HTTP on loopback."""
import asyncio
import socket
from contextlib import asynccontextmanager

import uvicorn
from starlette.applications import Starlette
from starlette.routing import Mount
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client
from app import create_app

async def main():
    import os, secrets
    token = secrets.token_urlsafe(32)
    os.environ["AGORA_ACCESS_TOKEN"] = token
    app = create_app()
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(app, log_level="warning"))
    task = asyncio.create_task(server.serve(sockets=[sock]))
    try:
        async with asyncio.timeout(240):
            while not server.started:
                if task.done():
                    await task
                    raise RuntimeError("Server exited")
                await asyncio.sleep(.1)
            import httpx
            async with httpx.AsyncClient() as client:
                from research import REV
                info = await client.get(f"http://127.0.0.1:{port}/agora/version")
                assert info.json()["agora_revision"] == REV
            url = f"http://127.0.0.1:{port}/agora/cal/mcp/"
            async with streamablehttp_client(url) as (read, write, _):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    assert not (await session.list_tools()).tools
            async with streamablehttp_client(url, headers={"Authorization": "Bearer " + token}) as (read, write, _):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    names = {t.name for t in (await session.list_tools()).tools}
                    assert {"cal_lexicon_lookup", "agora_tools", "agora_call", "tf_search"} <= names
                    assert not {"similar_passages", "get_passage"} & names
                    directory = await session.call_tool("agora_tools", {})
                    assert directory.structuredContent["services"]["sefaria-developers"] == 5
                    result = await session.call_tool("cal_lexicon_lookup", {"query":"br", "lemma_key":"br N"})
                    assert not result.isError, result
                    assert result.content
                    print("CAL live lookup returned", len(result.content), "content blocks")
    finally:
        server.should_exit = True
        await task
        sock.close()

if __name__ == "__main__":
    asyncio.run(main())
