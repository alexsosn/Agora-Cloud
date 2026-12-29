import asyncio
from types import SimpleNamespace

import research as r


def test_catalog_preserves_upstream_and_exposes_host_policy(monkeypatch):
    payload = {"result": [{"id": "lxx"}, {"id": "bhsa"}]}

    async def provider(service, name, args):
        assert service == "context"
        assert name == "list_available_corpora"
        return SimpleNamespace(structuredContent=payload, isError=False)

    monkeypatch.setattr(r, "provider", provider)
    result = asyncio.run(r.execute("agora_call", {
        "service": "context", "tool": "list_available_corpora",
        "arguments": {"query": "greek"},
    }, None, []))
    assert not result.isError
    assert result.structuredContent["result"] == payload
    assert result.structuredContent["cloud_loadable_resource_ids"] == sorted(r.CONTEXT)
    assert "bhsa" in result.structuredContent["cloud_loadable_resource_ids"]

    # Every resource not approved by the host must remain blocked.
    result = asyncio.run(r.execute("agora_call", {
        "service": "context", "tool": "load_corpus",
        "arguments": {"resource_id": "unreviewed-resource"},
    }, None, []))
    assert result.isError
