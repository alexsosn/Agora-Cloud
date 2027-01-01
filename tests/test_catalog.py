"""Cloud-only catalog additions use the ordinary Agora resource resolver."""
import asyncio
import json
import research
from tf_query import source


def test_catalog_is_temporary_and_revision_pinned(tmp_path):
    plugin = tmp_path / "plugin"
    resources = plugin / "resources"
    resources.mkdir(parents=True)
    original = resources / "catalog.yaml"
    contents = "schema_version: 1\nresources:\n- id: cuc\n"
    original.write_text(contents)
    output = tmp_path / "runtime"
    research.cloud_catalog(plugin, output)
    data = (output / "resources/catalog.yaml").read_text()
    assert original.read_text() == contents
    assert data.startswith(contents)
    entry = json.loads(data.splitlines()[-1].removeprefix("- "))
    assert entry["id"] == "gothic"
    assert entry["upstream"]["ref"] == source("gothic")["revision"]
    assert entry["licenses"]["data"] == "CC BY-NC-SA 3.0"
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


def test_private_projection_kernel():
    import app
    import numpy as np
    matrix = np.eye(150, dtype=np.float32)
    result = app.latent_vectors(matrix, "cpu")
    assert result.shape == (150, 128)
    assert np.isfinite(result).all()
    assert "project_on_device" not in research.NAMES
    assert "similar_passages" not in research.NAMES
