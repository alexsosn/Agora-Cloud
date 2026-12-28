"""A second Space trusts its own Site, without any maintainer credentials."""
import base64
import time
import uuid

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

import agora_bridge as bridge


@pytest.fixture
def personal(monkeypatch):
    key = Ed25519PrivateKey.generate()
    monkeypatch.setenv("SPACE_ID", "reader/edition")
    monkeypatch.setenv("SPACE_HOST", "reader-edition.hf.space")
    monkeypatch.setenv("AGORA_SITE_PUBLIC_KEY",
                       base64.b64encode(key.public_key().public_bytes_raw()).decode())
    monkeypatch.delenv("AGORA_ACCESS_TOKEN", raising=False)
    monkeypatch.delenv("CAL_API_KEY", raising=False)
    return key


def signed(key, host="reader-edition.hf.space"):
    prefix = f"agora-v1.{int(time.time())}.{uuid.uuid4()}".encode()
    sig = key.sign(host.encode() + b"/" + prefix)
    return [(b"authorization", b"Bearer " + prefix + b"." + base64.b64encode(sig))]


def test_personal_space(personal, monkeypatch):
    assert not bridge.gateway([])
    assert not bridge.gateway(signed(personal, "another-space.hf.space"))
    assert not bridge.gateway(signed(Ed25519PrivateKey.generate()))
    headers = signed(personal)
    assert bridge.gateway(headers)
    assert not bridge.gateway(headers)
    assert "CAL_API_KEY" not in bridge.upstream_env()
    monkeypatch.setenv("CAL_API_KEY", "example")
    assert bridge.upstream_env()["CAL_API_KEY"] == "example"
    assert "AGORA_SITE_PUBLIC_KEY" not in bridge.upstream_env()


@pytest.mark.parametrize("setting,value", [
    ("AGORA_SITE_PUBLIC_KEY", ""), ("AGORA_SITE_PUBLIC_KEY", "bad!"),
    ("AGORA_SITE_PUBLIC_KEY", "YWJj"), ("SPACE_HOST", ""),
])
def test_unconfigured_copy(personal, monkeypatch, setting, value):
    monkeypatch.setenv(setting, value)
    monkeypatch.setenv("CAL_API_KEY", "example")
    assert not bridge.gateway(signed(personal))
    assert "CAL_API_KEY" not in bridge.upstream_env()


def test_original_space_keeps_its_pinned_key(personal, monkeypatch):
    monkeypatch.setattr(bridge, "REFERENCE_SPACE_ID", "author/research")
    monkeypatch.setenv("SPACE_ID", "author/research")
    monkeypatch.setenv("SPACE_HOST", "author-research.hf.space")
    owner = Ed25519PrivateKey.generate()
    monkeypatch.setattr(bridge, "SITE_PUBLIC_KEY", owner.public_key())
    assert not bridge.gateway(signed(personal, "author-research.hf.space"))
    assert bridge.gateway(signed(owner, "author-research.hf.space"))
