import json
import gradio as gr
from engine import corpora, describe, passage, concordance, frequency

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

with gr.Blocks() as demo:
    gr.Markdown("# TF-MCP\nRead-only corpus research. Gothic UD data: CC BY-NC-SA 3.0.")
    gr.Interface(list_corpora, [], gr.Textbox(), api_name="list_corpora")
    gr.Interface(describe_features, [gr.Textbox(value="gothic")], gr.Textbox(), api_name="describe_features")
    gr.Interface(get_passage, [gr.Textbox(value="JOHN"), gr.Number(value=16, precision=0), gr.Number(value=27, precision=0), gr.Textbox(value="gothic")], gr.Textbox(), api_name="get_passage")
    gr.Interface(search_lemma, [gr.Textbox(value="frijon"), gr.Textbox(value="gothic"), gr.Number(value=30, precision=0), gr.Number(value=0, precision=0)], gr.Textbox(), api_name="search_lemma")
    gr.Interface(lemma_frequency, [gr.Textbox(value="frijon"), gr.Textbox(value="gothic")], gr.Textbox(), api_name="lemma_frequency")

if __name__ == "__main__":
    demo.queue(default_concurrency_limit=1).launch(mcp_server=True, server_name="0.0.0.0")
