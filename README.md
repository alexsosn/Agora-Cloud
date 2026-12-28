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

## Private Agora gateway

The public Streamable HTTP endpoint at /agora/cal/mcp/ exposes only cal_lexicon_lookup.
The owner-only Site authenticates by signing short-lived, single-use credentials with Ed25519.
Only the public key is pinned for the AlexWalhai/TF-MCP Space. The private key stays in Sites secrets.
A separate AGORA_ACCESS_TOKEN environment variable is supported for local deployments.
Keep CAL_API_KEY only in Space secrets. Missing keys disable the three CAL API operations.

* tf_features lists pinned repositories and inspects native features. tf_search executes
  Text-Fabric templates in a bounded subprocess, e.g. corpus=cuc, template="word g_cons=bʿl".
  Results include revision, license, reference, node IDs and a limited text preview.
* agora_tools lists services, tool names, then the native schema for a chosen service/tool.
  agora_call accepts service, tool and arguments. Only the reviewed tools in agora/tools.json
  are eligible. Context-Fabric load_corpus accepts only resource_id from the hosted subset.
  For pending results repeat the exact request, retaining all arguments. Jobs and loaded
  sessions are ephemeral. Warm-up may take several minutes.
* This service is for personal noncommercial research. Observe corpus-specific citation
  and license conditions. No arbitrary server URLs, repository installation or shell tools.

### Example chat requests

* Run tf_search with corpus cuc, template `word g_cons=bʿl`, features ["g_cons"].
  For a total count, use agora_call with service context, tool load_corpus,
  arguments {"resource_id":"cuc"}, then search with {"corpus":"cuc","template":"word g_cons=bʿl","limit":5}.
* Use tf_search for bhsa with `word sp=verb` and features ["lex","vt"].
  Native TF pages are bounded samples in engine order, not a total count.
* Ask agora_tools for the schema of sedra / lookup_word. Then call it with {"query":"ܡܠܟܐ"}.
* Native TF datasets: cuc, bhsa, peshitta, gothic, dss, sp, extrabiblical, targum, syriac.
  TLHdig-TF exceeds the native worker memory budget and is experimental via Context-Fabric.
  See the respective upstream projects for citations and data-specific terms.
