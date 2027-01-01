import json
import spaces
from functools import lru_cache
from engine import similar, verse_index, latent_vectors
import gradio as gr
from engine import corpora, describe, passage, concordance, frequency, search_tokens, collocations

def list_corpora() -> str:
    """List available corpora and source metadata."""
    return json.dumps(corpora(), ensure_ascii=False)

def describe_features(corpus: str = "gothic") -> str:
    """Inspect available Text-Fabric features and node types."""
    return json.dumps(describe(corpus), ensure_ascii=False)

def get_passage(book: str, chapter: int, verse: int, corpus: str = "gothic") -> str:
    """Retrieve tokens and lemmas at a canonical reference."""
    return json.dumps(passage(corpus, book, chapter, verse), ensure_ascii=False)

def search_lemma(lemma: str, corpus: str = "gothic", limit: int = 30, offset: int = 0) -> str:
    """Exact lemma concordance with references and pagination."""
    return json.dumps(concordance(corpus, lemma, limit, offset), ensure_ascii=False)

def lemma_frequency(lemma: str, corpus: str = "gothic") -> str:
    """Count exact lemma occurrences by book with token denominators."""
    return json.dumps(frequency(corpus, lemma), ensure_ascii=False)

def morphological_search(lemma: str = "", word: str = "", upos: str = "", feature: str = "", value: str = "", corpus: str = "gothic", limit: int = 30, offset: int = 0) -> str:
    """Search tokens by exact lemma, form, POS and optional TF feature."""
    return json.dumps(search_tokens(corpus, lemma, word, upos, feature, value, limit, offset), ensure_ascii=False)

def lemma_collocations(lemma: str, corpus: str = "gothic", window: int = 3, limit: int = 30) -> str:
    """Count neighboring lemmas in a bounded window within each verse."""
    return json.dumps(collocations(corpus, lemma, window, limit), ensure_ascii=False)

@spaces.GPU(duration=20)
def project_on_device(matrix):
    import torch
    device = "cuda" if torch.cuda.is_available() else "cpu"
    return latent_vectors(matrix, device), device


@lru_cache(maxsize=1)
def projection(corpus, revision):
    from spaces.zero import ZeroGPUClientError
    import os
    import tempfile
    from pathlib import Path
    import numpy as np
    matrix = verse_index(corpus)[-1]
    root = os.environ.get("AGORA_DATA_ROOT")
    path = Path(root) / "embeddings" / revision / "gothic-lsa128-v1.npy" if root else None
    if path and path.is_file():
        try:
            cached = np.load(path, allow_pickle=False)
            if cached.shape == (matrix.shape[0], 128) and cached.dtype == np.float32 and np.isfinite(cached).all():
                return cached, "persistent_cache"
        except (OSError, ValueError):
            pass
    try:
        vectors, device = project_on_device(matrix)
    except (ZeroGPUClientError, gr.Error):
        vectors, device = latent_vectors(matrix, "cpu"), "cpu_fallback"
    if path:
        tmp = None
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(dir=path.parent, suffix=".npy", delete=False) as f:
                tmp = Path(f.name)
                np.save(f, vectors, allow_pickle=False)
            os.replace(tmp, path)
        except OSError:
            pass
        finally:
            if tmp:
                tmp.unlink(missing_ok=True)
    return vectors, device


def similar_passages(book: str, chapter: int, verse: int, corpus: str = "gothic",
                     limit: int = 10, mode: str = "hybrid") -> str:
    """Rank other verses by hybrid, lexical or latent similarity. Scores are exploratory, not probabilities."""
    return json.dumps(similar(corpus, book, chapter, verse, limit, mode, projection), ensure_ascii=False)


with gr.Blocks() as demo:
    gr.Markdown("# Agora Cloud\nPrivate research gateway. [Run your own server](https://github.com/alexsosn/Agora-Cloud).")


def create_app():
    from contextlib import asynccontextmanager
    import os
    from fastapi import FastAPI
    import uvicorn
    from agora_bridge import bridge_lifespan, endpoint

    @asynccontextmanager
    async def lifespan(app):
        async with bridge_lifespan():
            yield

    app = FastAPI(lifespan=lifespan)
    @app.get("/agora/version")
    async def version():
        from research import VERSION, REV
        return {"agora_version": VERSION, "agora_revision": REV}

    app.mount("/agora/cal/mcp", endpoint)
    os.environ["GRADIO_MCP_SERVER"] = "false"
    demo.queue(default_concurrency_limit=1)
    app = gr.mount_gradio_app(app, demo, path="/", mcp_server=False)
    return app

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(create_app(), host="0.0.0.0", port=7860)
