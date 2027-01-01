"""Cloud uses the unmodified Agora catalog."""
import asyncio
from contextlib import asynccontextmanager

import research


def test_context_uses_bundled_catalog(tmp_path, monkeypatch):
    async def root():
        return tmp_path

    @asynccontextmanager
    async def client(params):
        assert params.args[params.args.index("--plugin-root") + 1] == str(tmp_path / "context-fabric")
        yield ()

    async def connect():
        async with research.connect("context"):
            pass

    monkeypatch.setattr(research, "plugin_root", root)
    monkeypatch.setattr(research, "stdio_client", client)
    asyncio.run(connect())
    assert "gothic" not in research.SPECS
    for name in ("tf_features", "tf_search"):
        args = {"corpus": "gothic", "template": "word lemma=frijon"}
        assert asyncio.run(research.execute(name, args, None, [])).isError
    assert "gothic" in research.CONTEXT
    assert research.NAMES == {"agora_tools", "agora_call", "tf_features", "tf_search"}


def test_gothic_uses_the_same_context_allowlist(monkeypatch):
    async def provider(service, name, args):
        assert (service, name, args) == ("context", "load_corpus", {"resource_id": "gothic"})
        return research.response({"loaded": True})

    monkeypatch.setattr(research, "provider", provider)
    args = {"service":"context", "tool":"load_corpus", "arguments":{"resource_id":"gothic"}}
    assert not asyncio.run(research.execute("agora_call", args, None, [])).isError
    args["arguments"]["source"] = "/tmp"
    assert asyncio.run(research.execute("agora_call", args, None, [])).isError


def test_edition_selection_never_accepts_arbitrary_paths_or_revisions(monkeypatch):
    async def provider(service, name, args):
        assert (service, name) == ("context", "load_corpus")
        assert args["resource_id"] == "gothic"
        assert args["version"] in ("proiel", "wulfila")
        return research.response({"loaded": True})

    monkeypatch.setattr(research, "provider", provider)
    for resource, version, error in [
        ("gothic", "proiel", False), ("gothic", "wulfila", False),
        ("gothic", "../local", True), ("cuc", "proiel", True), ("gothic", None, True),
    ]:
        args = {"service": "context", "tool": "load_corpus",
                "arguments": {"resource_id": resource, "version": version}}
        assert asyncio.run(research.execute("agora_call", args, None, [])).isError == error


def test_private_projection_kernel():
    import app
    import numpy as np
    matrix = np.eye(150, dtype=np.float32)
    result = app.latent_vectors(matrix, "cpu")
    assert result.shape == (150, 128)
    assert np.isfinite(result).all()
    assert "project_on_device" not in research.NAMES
    assert "similar_passages" not in research.NAMES
