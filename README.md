---
title: TF-MCP
sdk: gradio
sdk_version: 6.12.0
app_file: app.py
python_version: "3.12"
---
# TF-MCP

Read-only hosted Text-Fabric research tools. Initial corpus: Gothic-TF UD Gothic-PROIEL (CC BY-NC-SA 3.0). See https://github.com/alexsosn/Gothic-TF for source attribution and limitations. Noncommercial research use only for this corpus. No Greek word alignment is implied by the UD layer.

The public service uses an explicitly curated corpus registry, not arbitrary remote URLs. Additional corpora require license and resource review. Local Agora Context-Fabric remains available for unrestricted local TF queries.

GitHub Actions deploys to AlexWalhai/TF-MCP using the HF_TOKEN secret. Gradio provides the MCP endpoint; client compatibility must be verified.

Tools: list_corpora, describe_features, get_passage, search_lemma, lemma_frequency. Each research response records the corpus revision. 

## Find parallel verses

Call `similar_passages("MARK", 1, 3, "gothic", 10, "hybrid")`. Results exclude
the query verse and include references, text, shared lemmas, component scores
and corpus revision. The limit is 1–25. Missing references return found=false.
Only surviving UD material can match. Verse boundaries and fragments can affect ranks.

* lexical uses cosine on L2-normalized sublinear TF × smoothed IDF for
  NOUN, PROPN, ADJ, ADV, VERB and NUM lemmas. This mode needs no GPU.
* latent uses cosine after projection onto 128 latent semantic axes inferred
  from that same matrix by randomized SVD (seed 42, q=144, four iterations).
  The first projection uses ZeroGPU when hosted and is cached per process and
  corpus revision. If GPU allocation fails, the same projection is computed on CPU. The projection_device field records cuda, cpu or cpu_fallback.
* hybrid uses 65% lexical and 35% latent score. These are exploratory weights.
  Shared lemmas are sorted by lexical contribution. The latent component can
  retrieve verses without shared lemmas. A high score is not evidence by
  itself of a quotation, translation dependence, or equivalent meaning.

For local CPU testing install a supported CPU torch wheel first, then
`pip install -r requirements.txt pytest` and `python -m pytest -q`.
