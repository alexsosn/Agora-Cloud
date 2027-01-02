from types import SimpleNamespace
from agora_bridge import permitted, ALLOW

def test_fail_closed_tool_selection():
    tools = [SimpleNamespace(name=n) for n in ["cal_lexicon_lookup", "install_local_corpus", "cal_token_analysis_api"]]
    assert [t.name for t in permitted(tools)] == ["cal_lexicon_lookup"]
    assert len(ALLOW) == 1

def test_key_requires_independent_gateway_token(monkeypatch):
    from agora_bridge import upstream_env, is_authorized, permitted
    monkeypatch.setenv("CAL_API_KEY", "fake-cal-key")
    monkeypatch.delenv("AGORA_ACCESS_TOKEN", raising=False)
    assert "CAL_API_KEY" not in upstream_env()
    assert not is_authorized([(b"authorization", b"Bearer fake-cal-key")])
    monkeypatch.setenv("AGORA_ACCESS_TOKEN", "fake-gateway-token")
    assert upstream_env()["CAL_API_KEY"] == "fake-cal-key"
    assert "AGORA_ACCESS_TOKEN" not in upstream_env()
    assert not is_authorized([])
    assert is_authorized([(b"authorization", b"Bearer fake-gateway-token")])
    tools = [SimpleNamespace(name=n) for n in ["cal_lexicon_lookup", "cal_kwic_api"]]
    assert len(permitted(tools)) == 1
    assert len(permitted(tools, True)) == 2


def test_cal_release_and_key_boundary(monkeypatch):
    import asyncio
    import agora_bridge as bridge
    from research import ALLOW as catalog
    assert bridge.ARGS[-2] == (bridge.ROOT / "agora/cal-constraints.txt").read_text().strip()
    assert len(set(catalog["cal"])) == 46
    assert {"cal_jla", "cal_bibliography_tags"} <= set(catalog["cal"])
    assert {"cal_compare_api", "cal_greek_text_api", "cal_line_analysis_api"} <= bridge.KEYED
    assert bridge.KEYED == {n for n in catalog["cal"] if n.endswith("_api")}
    monkeypatch.delenv("CAL_API_KEY", raising=False)
    for name in bridge.KEYED:
        result = asyncio.run(bridge.cal_call(name, {}))
        assert result.isError and "CAL_API_KEY missing" in result.content[0].text
