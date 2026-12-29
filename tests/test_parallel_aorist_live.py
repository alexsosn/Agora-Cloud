"""Live readiness checks for Hebrew–Greek and Greek–Gothic research.

Run on the private gateway host with AGORA_LIVE_PARALLEL=1.
Never downloads or publishes licensed alignment data itself.
"""
import asyncio
import os

import pytest
import research as r

pytestmark = pytest.mark.skipif(
    os.environ.get("AGORA_LIVE_PARALLEL") != "1",
    reason="Requires private host and licensed parallel corpora",
)


async def call(name, args):
    for _ in range(60):
        result = await r.dispatch(name, args, None, [])
        data = result.structuredContent
        if data.get("status") != "pending":
            assert not result.isError, data
            return data
        await asyncio.sleep(10)
    pytest.fail(f"Timed out: {name} {args}")


def test_hebrew_greek_readiness():
    async def check():
        bhsa = await call("tf_features", {"corpus": "bhsa"})
        assert "vt" in bhsa["node_features"]
        schema = await call("agora_tools", {"service": "context", "tool": "load_corpus"})
        allowed = schema["tool"]["inputSchema"]["properties"]["resource_id"]["enum"]
        assert "lxx" in allowed, "LXX catalog entry is not cloud-loadable"
        modules = await call("agora_call", {
            "service": "context", "tool": "list_available_corpora",
            "arguments": {"query": "catss", "kind": "feature-module"},
        })
        assert modules["result"]["result"], "No registered CATSS feature module"
        # Registration is only a prerequisite; it does not prove token alignment.
    asyncio.run(check())


def test_greek_gothic_readiness():
    async def check():
        data = await call("tf_features", {"corpus": "gothic"})
        assert "morph_Tense" in data["node_features"]
        # The UD parallel_id is a sentence reference, never a token alignment.
        # Require the future reviewed alignment graph to expose an explicit edge.
        assert "greek_alignment" in data["edge_features"], (
            "No explicit Greek token alignment edge; inspect native PROIEL/Wulfila "
            "and its Greek witness before choosing the final public edge name"
        )
    asyncio.run(check())
