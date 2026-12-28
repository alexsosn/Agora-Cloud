# Agora Cloud migration

The existing Gothic Gradio endpoint remains unchanged during migration.

Pilot: reuse the exact CAL release in Agora registry/plugins.yaml (cal-mcp 0.7.1), with its runtime constraints. The experimental bridge exposes only cal_lexicon_lookup, forwards native MCP schemas and results, and starts an isolated stdio subprocess per operation. It is not publicly mounted yet. This stateless design is suitable only for stateless tools.

Next: test the actual upstream tool discovery, then a single bounded lexicon lookup under service terms; verify Streamable HTTP initialization and calls; add request rate/size limits and prevent secret inheritance before publishing. Do not expose keyed CAL tools.

Context-Fabric needs a different lifecycle: its Agora launcher uses uv run --locked and Python 3.13, with corpus loading and result state across calls. Preserve the canonical launch and resource registry, isolate sessions, bound memory and cache, restrict acquisition to reviewed resources, and avoid arbitrary local imports. Do not emulate this with a new search engine.

Sefaria already offers hosted MCP; no proxy is required. Other Agora plugins should be admitted individually after upstream terms, resource cost, and tool safety review.
