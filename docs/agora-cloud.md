# Run Agora Cloud with your own Hugging Face Space and ChatGPT Site

[Source code](https://github.com/alexsosn/Agora-Cloud) · [Sites template](../sites/)

You can run corpus searches in ChatGPT using your own Hugging Face account. You need a browser, a Hugging Face account and permission to publish a private ChatGPT Site with a plugin. No local Python installation, GitHub fork or CAL key is needed for the first search.

Your ChatGPT plugin calls your private Site. The Site signs requests to the MCP bridge on **your Space** for Gothic, Text-Fabric, CAL and the other Agora services. Your copy has its own queue and caches. Queries may reach external providers, which still enforce their own limits and terms.

## 1. Check eligibility before creating anything

* **Free personal account.** Hugging Face documents up to two Gradio Spaces on **ZeroGPU** for accounts in good standing with a verified email and an account age over 30 days. Choose ZeroGPU explicitly. If it is unavailable, check your account and the [current hosting rules](https://huggingface.co/docs/hub/spaces-zerogpu) before proceeding.
* **CPU Basic** has no hourly hardware charge. Creating or duplicating a regular compute Space can still require PRO, Team or Enterprise. A static Space cannot run this Python server. See [Spaces overview](https://huggingface.co/docs/hub/spaces-overview). No paid GPU, persistent storage or inference credits are required by this guide.
* In ChatGPT, check that you can [create a Site](https://help.openai.com/en/articles/20001339-creating-and-using-chatgpt-sites) and [host a plugin](https://help.openai.com/en/articles/20001547-hosting-a-plugin-with-chatgpt-sites). Managed workspaces may restrict either operation.

**Access model.** Use a **public HF Space** and an **owner-only ChatGPT Site**. The Space publishes its landing page and Agora version. All research and dictionary calls require a signed request from the Site. A private HF Space would also require separate HF authentication, which this template does not implement.

## 2. Create the Space

Choose one route. Use a short name such as `my-agora`.

**Fast path.** Open [the author’s Spaces](https://huggingface.co/AlexWalhai#spaces), select **Agora Cloud** and choose **⋯ → Duplicate this Space**. Select your account, a new name, Public, Gradio and the hardware from step 1. Check the hardware before confirming. Skip storage and copied variables. In your copy, open `agora_bridge.py` and look for `AGORA_SITE_PUBLIC_KEY`. If it is absent or the duplicate dialog offers no eligible hardware, use the GitHub route below. The reference link is only a source for copying.

**From the public GitHub repository.** [Create a Space](https://huggingface.co/new-space) under your account, choose Gradio, a blank template, Public and your eligible hardware. Download [Agora Cloud](https://github.com/alexsosn/Agora-Cloud) with **Code → Download ZIP** and extract it. In your Space, open **Files → Add file → Upload files**. Upload these eight files at the paths shown, replacing the starter files. Preserve the `agora/` directory and the YAML header in `README.md`. Commit the upload.

```text
README.md
app.py
requirements.txt
agora_bridge.py
research.py
tf_query.py
agora/tools.json
agora/cal-constraints.txt
```

The [MIT license](../LICENSE) covers the code. Retain the copyright and license notice with copies. Corpus and provider terms apply separately. For a manual upload, include `LICENSE` alongside the eight runtime files. Keep `sites/` for the next step. The upstream GitHub Actions deployment targets the maintainer's Space and skips forks. You do not need an HF write token in GitHub or ChatGPT.

Wait for **Running**. Open the running app in a separate tab and copy the default **hostname**. For example, from `https://reader-my-agora.hf.space/` copy only `reader-my-agora.hf.space`. Use the actual host shown by HF. The Hub page under `huggingface.co/spaces/…` is a different address.

Open `https://YOUR-HOST/agora/version` and check agora_version and agora_revision. You will test signed tools in step 5.

## 3. Create a private ChatGPT Site

In a new ChatGPT chat with Sites available, paste the request below. Replace `YOUR-HOST` once. If ChatGPT cannot read GitHub, attach the four files under [sites/](../sites/) from the ZIP, preserving the paths. These files extend a fresh Sites project. The Site has its own ID and a server-side route.

```text
Create a new owner-only ChatGPT Site named My Agora and host its MCP plugin.
Use the Vinext / Cloudflare Workers starter. Keep the platform's authentication.
Use https://github.com/alexsosn/Agora-Cloud and copy these files from sites/
into the same relative paths at the Site root, removing the sites/ prefix:
  app/mcp/route.ts
  lib/tools.ts
  lib/upstream.ts
  gateway.test.mjs
Keep this Site's own project ID. Add "mcp" to capabilities in
.openai/hosting.json. Use zod 3.25.76 with zod/v4 and enable
allowImportingTsExtensions in tsconfig.json. Keep POST /mcp server-side.
Add a simple home page identifying the Space and explaining how to test it.
Set AGORA_SPACE_HOST to YOUR-HOST in the Site runtime environment.
Generate a fresh Ed25519 key pair in memory. Store the private key as
standard base64 of PKCS#8 DER in the Site secret AGORA_SIGNING_KEY.
Never print, log, commit or send the private key to the browser or HF.
Give me only the PUBLIC key as standard base64 of the raw 32 bytes
for AGORA_SITE_PUBLIC_KEY. No PEM headers or SPKI wrapper.
Run node gateway.test.mjs with Node 24, type-check and build. Publish
privately for me only. Confirm the hostname and eleven tools. Do not use any
other Space, shared gateway, external MCP connection or placeholder results.
If private publishing or secret storage is unavailable, stop and tell me.
```

Save the public key returned by ChatGPT. It should be a 44-character base64 string ending in `=`. The Site can publish its tool list before the Space trusts it. Discovery alone does not verify connectivity.

## 4. Pair the two services

In **your Space → Settings → Variables and secrets → New secret**, set `AGORA_SITE_PUBLIC_KEY` to that public key on one line. Use a secret so future duplicates do not inherit the trust setting. Wait for the Space to restart. Do not override HF's built-in `SPACE_HOST` or `SPACE_ID`.

| Setting | Where it belongs | Value |
| --- | --- | --- |
| `AGORA_SPACE_HOST` | Site runtime | Your bare lowercase `*.hf.space` hostname |
| `AGORA_SIGNING_KEY` | Site secret only | Private key generated in step 3 |
| `AGORA_SITE_PUBLIC_KEY` | HF Space secret | Matching public key |
| `CAL_API_KEY` | Optional HF Space secret only | Your personal [CAL API key](https://cal.huc.edu/cal-api-guide.html) |

Leave `AGORA_ACCESS_TOKEN` unset. You do not need the maintainer's credentials. Never paste a private key or CAL key into a conversation. For key rotation, generate a fresh pair, replace both settings, republish the Site and repeat the checks below.

## 5. Connect and prove which server answered

As the owner, install the plugin from the card after publishing. If needed, use **Plugins → Personal → Created by you → My Agora → Install / Connect**. Start a new chat, select your plugin and ask each question separately.

| Try this in chat | What to check |
| --- | --- |
| Use My Agora to call `agora_tools` with no arguments. Show `space_host` and `services` verbatim. | **Your exact hostname** and the services enabled by your Space. This exercises signed MCP. Stop if the host differs. |
| Call `agora_call` for service `context`, tool `load_corpus` with `{"resource_id":"gothic"}`, then `search` with `{"corpus":"gothic","template":"word lemma=frijon","limit":2}`. | Verify that Context-Fabric returns Gothic matches. |
| Call `tf_search` with corpus `cuc`, template `word g_cons=bʿl`, features `["g_cons"]`, limit 1. | The pinned CUC revision gives `bʿl` at KTU 1.4 VIII 33. A page of hits is not a total count. |
| Call `cal_lexicon_lookup` with query `br` and lemma_key `br N`. | Look for “son” and cite the Comprehensive Aramaic Lexicon. No personal API key is needed. |

With CAL-MCP 0.10.0, ask “Compare Genesis 22:1–3 in Neofiti and Onqelos.” The signed Site can call `cal_compare_api` with `{"witness1":"540011","witness2":"51001","passages":"2201-2203"}`. Check the readings before interpreting a proposed match. One comparison costs one API unit. Use `agora_tools` with `service="cal"` for the full list of 46 tools, including `cal_jla` and `cal_bibliography_tags`. For concordances and collocations, replace the old `include_variants` option with `include_xrefs` for lexicon cross-references.

The template advertises eleven tools, including two for exploring and calling the [Agora](https://github.com/alexsosn/Agora) catalog. A catalog entry does not guarantee that its provider is online. Only `cal_token_analysis_api`, `cal_kwic_api`, `cal_colloc_api`, `cal_compare_api`, `cal_line_analysis_api` and `cal_greek_text_api` require your CAL key. The public bridge at `/agora/cal/mcp/` lists no tools without authentication. ChatGPT uses the **Site's** `/mcp` route.

## Troubleshooting and updates

* **The signed check fails.** Compare the Site hostname to the default app hostname. Check the public key format and that the Space code contains `AGORA_SITE_PUBLIC_KEY`. Republish after changing Site settings.
* **Missing plugin or old tools.** Publish as owner with the MCP capability, connect the plugin and open a fresh chat. If the Site runtime cannot import `cloudflare:workers`, use the indicated starter or adapt the server-side secret binding for that runtime.
* **Sleeping, timeout or pending.** Open the HF app to wake it and check build/runtime logs. For `pending`, wait ten seconds and repeat the identical call with all arguments unchanged. Restarts clear in-memory jobs. For provider errors, check availability before retrying. Avoid polling failed CAL calls.
* **Resource limits.** Large corpora can exceed memory. TLHdig is experimental through Context-Fabric. Keep queries small and respect each provider's terms. Pause your public Space when you do not want it available.
* **Updates.** A duplicate is a snapshot. Replace the runtime files from a reviewed revision in your own Space. If the Site template changed, update the four files in your existing Site, keep its identity and secrets, rerun checks and republish privately. Repeat step 5.
