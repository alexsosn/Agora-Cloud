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
    matrix = verse_index(corpus)[-1]
    try:
        return project_on_device(matrix)
    except (ZeroGPUClientError, gr.Error):
        # No GPU retry. This corpus fits in CPU memory.
        return latent_vectors(matrix, "cpu"), "cpu_fallback"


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
    app.mount("/agora/cal/mcp", endpoint)
    os.environ["GRADIO_MCP_SERVER"] = "false"
    demo.queue(default_concurrency_limit=1)
    app = gr.mount_gradio_app(app, demo, path="/", mcp_server=False)
    return app

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(create_app(), host="0.0.0.0", port=7860)
