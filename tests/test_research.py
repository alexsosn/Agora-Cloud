import asyncio
from types import SimpleNamespace
import agora_bridge as b
import research as r


def test_private_boundary(monkeypatch):
    monkeypatch.setenv("AGORA_ACCESS_TOKEN", "test-token")
    monkeypatch.setenv("CAL_API_KEY", "cal-only")
    assert b.gateway([(b"authorization", b"Bearer test-token")])
    assert not b.gateway([(b"authorization", b"Bearer cal-only")])
    assert "CAL_API_KEY" not in r.clean_env()
    assert "AGORA_ACCESS_TOKEN" not in r.clean_env()
    monkeypatch.setattr(b,"_tools",[SimpleNamespace(name=n) for n in b.ALLOW | b.KEYED])
    async def check():
        assert await b.list_tools() == []
        for n in r.NAMES | b.KEYED:
            assert (await b.call_tool(n,{})).isError
        token=b.authorized.set(True)
        try:
            assert set(x.name for x in await b.list_tools())==b.ALLOW | b.KEYED | r.NAMES
            for args in [dict(service="context",tool="install_local_corpus"),
                         dict(service="context",tool="load_corpus",arguments={"resource_id":"cuc","source":"file"}),
                         dict(service="perseus",tool="clear_metadata_cache")]:
                assert (await b.call_tool("agora_call",args)).isError
            assert "cuc" in (await b.call_tool("agora_tools",{})).structuredContent["native_tf"]
        finally:
            b.authorized.reset(token)
    asyncio.run(check())


def test_signature(monkeypatch):
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    import base64, time, uuid
    monkeypatch.setattr(b, "REFERENCE_SPACE_ID", "author/research")
    monkeypatch.setenv("SPACE_ID", "author/research")
    monkeypatch.setenv("SPACE_HOST", "author-research.hf.space")
    key=Ed25519PrivateKey.generate()
    monkeypatch.setattr(b,"SITE_PUBLIC_KEY",key.public_key())
    def sign(stamp):
        prefix=f"agora-v1.{stamp}.{uuid.uuid4()}".encode()
        return prefix+b"."+base64.b64encode(key.sign(b"author-research.hf.space/"+prefix))
    token=sign(int(time.time()))
    assert not b.verify_signature(token[:-2]+b"xx")
    assert b.verify_signature(token)
    assert not b.verify_signature(token)
    assert not b.verify_signature(sign(int(time.time())-120))


def test_release_directory_and_sefaria_boundary():
    async def check():
        info = (await r.execute("agora_tools", {}, None, [])).structuredContent
        assert info["agora_version"] == "1.2.0+gothic.e13059a"
        assert info["agora_revision"] == "e13059a571dde56cb519e80fb321203684a1673b"
        assert set(r.ALLOW["sefaria-developers"]) == {
            "search", "fetch", "list-endpoints", "get-endpoint", "search-endpoints"
        }
        assert "specific_keyword_search" in r.ALLOW["sefaria"]
        assert "text_search" not in r.ALLOW["sefaria"]
        for name in ("execute-request", "agora_auth_setup", "sefaria_read_text"):
            result = await r.execute("agora_call", {"service":"sefaria-developers","tool":name}, None, [])
            assert result.isError
    asyncio.run(check())
