---
title: TF-MCP
sdk: gradio
sdk_version: 5.49.1
app_file: app.py
python_version: "3.11"
---
# TF-MCP

Read-only hosted Text-Fabric research tools. Initial corpus: Gothic-TF UD Gothic-PROIEL (CC BY-NC-SA 3.0). See https://github.com/alexsosn/Gothic-TF for source attribution and limitations. Noncommercial research use only for this corpus. No Greek word alignment is implied by the UD layer.

The public service uses an explicitly curated corpus registry, not arbitrary remote URLs. Additional corpora require license and resource review. Local Agora Context-Fabric remains available for unrestricted local TF queries.

GitHub Actions deploys to AlexWalhai/TF-MCP using the HF_TOKEN secret. Gradio provides the MCP endpoint; client compatibility must be verified.

Tools: list_corpora, describe_features, get_passage, search_lemma, lemma_frequency. Each research response records the corpus revision. 
