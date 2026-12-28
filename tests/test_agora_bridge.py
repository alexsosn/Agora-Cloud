from types import SimpleNamespace
from agora_bridge import permitted, ALLOW

def test_fail_closed_tool_selection():
    tools = [SimpleNamespace(name=n) for n in ["cal_lexicon_lookup", "install_local_corpus", "cal_token_analysis_api"]]
    assert [t.name for t in permitted(tools)] == ["cal_lexicon_lookup"]
    assert len(ALLOW) == 1
