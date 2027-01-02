---
title: Agora Cloud
sdk: gradio
sdk_version: 6.12.0
app_file: app.py
python_version: "3.12"
---
# Agora Cloud

Search Text-Fabric corpora, look up Aramaic words in the Comprehensive Aramaic Lexicon and explore other [Agora providers](https://github.com/alexsosn/Agora) from ChatGPT.

[**Run your own server**](https://github.com/alexsosn/Agora-Cloud/blob/main/docs/agora-cloud.md)

The guide covers free ZeroGPU eligibility, duplicating the Gradio Space or uploading from GitHub, creating an owner-only ChatGPT Site and checking which Space handled a query. Use your own Space for personal research. The public Gradio landing page contains documentation only. All research and dictionary calls require gateway authorization.

The [Sites template](https://github.com/alexsosn/Agora-Cloud/tree/main/sites) uses the signed gateway for all eleven tools. The server pins [Agora 1.3.0](https://github.com/alexsosn/Agora/releases/tag/v1.3.0) at [89f566e](https://github.com/alexsosn/Agora/commit/89f566e7aaeee1fe72eadad4b9870f193e53032b). The desktop catalog lists 22 plugins. UgaritOCR runs locally and is outside the cloud bridge. Use agora_tools to check the revision. Sefaria Texts and five public Sefaria Developers documentation tools are available. Personal keys, local browser setup, arbitrary API requests and URL-based manuscript image downloads are excluded from the cloud bridge.

## Finding services

Call `agora_tools` without arguments for the current directory. The server checks every request against [one tool policy](https://github.com/alexsosn/Agora-Cloud/blob/main/agora/tools.json). The Site forwards service IDs to this fixed gateway. New services do not require a Site update. Remote providers receive the arguments you submit and can impose shared quotas.

For example, ask `phi-greek-inscriptions` for `list_regions`, `cdli` for `get_periods` or `logeionicon` for `lookup` with `{"word":"λόγος"}`. Source-based services build on first use. If the response is pending, repeat the same request after ten seconds. Personal favorites, refresh actions, arbitrary IIIF URLs and local scans stay outside Cloud.

## Gothic in Agora

The bundled Agora Context-Fabric catalog supplies [Gothic-TF](https://github.com/alexsosn/Gothic-TF) with UD Gothic-PROIEL (CC BY-NC-SA 3.0), PROIEL (CC BY-NC-SA 4.0) and Project Wulfila (original noncommercial attribution terms). Use the following calls in place of native `tf_features` and `tf_search` for Gothic. Cite the source and respect the noncommercial and share-alike terms.

Use `agora_call` with service `context` for all three steps.

1. `list_available_corpora` with `{"query":"gothic"}`.
2. `load_corpus` with `{"resource_id":"gothic"}`.
3. `search` with `{"corpus":"gothic","template":"word lemma=frijon","limit":5}`.

For PROIEL add `"version":"proiel"` in step 2 and search with `{"corpus":"gothic@proiel","template":"token","limit":5}`. For Project Wulfila add `"version":"wulfila"` and use `{"corpus":"gothic@wulfila","template":"word","limit":5}`. Check available features with `list_features` before applying edition-specific filters.

For local testing run `pip install -r requirements.txt pytest` and `python -m pytest -q`.

## Private Agora gateway

The Streamable HTTP endpoint at /agora/cal/mcp/ requires authorization for every tool, including cal_lexicon_lookup. Anonymous callers receive no tools and cannot execute research operations. The Gradio MCP server is disabled.
The owner-only Site authenticates by signing short-lived, single-use credentials with Ed25519.
The reference Space pins its own public key. Personal Spaces read `AGORA_SITE_PUBLIC_KEY` and use the default HF hostname to verify signatures. The private key stays in Sites secrets.
A separate AGORA_ACCESS_TOKEN environment variable is supported for local deployments.
Keep CAL_API_KEY only in Space secrets. Without it the six keyed CAL operations are disabled. The bridge launches CAL-MCP 0.10.0 separately from the Agora 1.3.0 catalog. All 46 CAL tools are listed through `agora_tools` with `service="cal"`. The signed gateway also exposes line analysis, Greek Bible readings and passage comparison directly. Use `include_xrefs` for concordance and collocation searches.

* tf_features lists pinned repositories and inspects native features. tf_search executes
  Text-Fabric templates in a bounded subprocess, e.g. corpus=cuc, template="word g_cons=bʿl".
  Results include revision, license, reference, node IDs and a limited text preview.
* agora_tools lists services, tool names, then the native schema for a chosen service/tool.
  agora_call accepts service, tool and arguments. Only the reviewed tools in agora/tools.json
  are eligible. Context-Fabric load_corpus accepts a hosted resource_id and, where allowed, a version.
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
* Native TF datasets: cuc, bhsa, peshitta, dss, sp, extrabiblical, targum, syriac.
  TLHdig-TF exceeds the native worker memory budget and is experimental via Context-Fabric.
  See the respective upstream projects for citations and data-specific terms.
