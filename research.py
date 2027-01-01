"""Private read-only access to pinned Agora providers and native TF."""
import asyncio
import hashlib
import json
import os
from pathlib import Path
import signal
import sys
import time
from contextlib import asynccontextmanager

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.client.streamable_http import streamablehttp_client
from mcp.types import CallToolResult, TextContent, Tool
from tf_query import SPECS, source

ROOT = Path(__file__).resolve().parent
VERSION = "1.3.0"
REV = "89f566e7aaeee1fe72eadad4b9870f193e53032b"
ALLOW = json.loads((ROOT / "agora/tools.json").read_text())
CONTEXT = {"gothic","bhsa","cuc","peshitta","dss","targum","sp","extrabiblical","syriac",
           "TLHdig-TF","pseudepigrapha","aleppo","quran","nena_tf","Nestle1904GBI","tischendorf_tf"}
EDITION_OPTIONS = {"gothic": ("proiel", "wulfila")}
SERVICE = {"type":"string","enum":list(ALLOW)}
STRING = {"type":"string"}
CORPUS = {"type":"string","enum":list(SPECS)}
def tool(name, desc, fields, required=()):
    return Tool(name=name,description=desc,inputSchema=dict(type="object",properties=fields,
                required=list(required),additionalProperties=False))

PRIVATE = [
    tool("agora_tools","List services or supply service and optional tool to get its native schema.",
         {"service":SERVICE,"tool":STRING}),
    tool("agora_call","Run an allowed native Agora tool using its original arguments.",
         {"service":SERVICE,"tool":STRING,"arguments":{"type":"object"}},["service","tool"]),
    tool("tf_features","List TF corpora or inspect node types, sections, features and formats.",
         {"corpus":CORPUS}),
    tool("tf_search","Execute a Text-Fabric search template with optional output node features.",
         {"corpus":CORPUS,"template":STRING,"features":{"type":"array","items":STRING},
          "limit":{"type":"integer","minimum":1,"maximum":50},"offset":{"type":"integer","minimum":0,"maximum":5000}},
         ["corpus","template"]),
]
NAMES = {t.name for t in PRIVATE}
jobs = {}
locks = {}
workers = {}

def response(data, failed=False):
    text = json.dumps(data, ensure_ascii=False)
    if len(text.encode()) > 400000:
        return response({"error":"Response too large. Narrow the query or lower the limit."}, True)
    return CallToolResult(content=[TextContent(type="text",text=text)], structuredContent=data,isError=failed)

def clean_env():
    return {k:os.environ[k] for k in ("PATH","HOME","LANG","SSL_CERT_FILE","SSL_CERT_DIR") if k in os.environ}

async def run(cmd, payload=None, cwd=None, timeout=220):
    p = await asyncio.create_subprocess_exec(*cmd, cwd=cwd, env={**clean_env(), **({"AGORA_DATA_ROOT": os.environ["AGORA_DATA_ROOT"]} if os.environ.get("AGORA_DATA_ROOT") else {})}, start_new_session=True,
        stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL)
    try:
        async with asyncio.timeout(timeout):
            out, _ = await p.communicate(payload)
            if p.returncode:
                raise RuntimeError("Subprocess failed")
            return out
    finally:
        if p.returncode is None:
            try:
                os.killpg(p.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            await p.wait()

async def plugin_root():
    root = Path.home()/".cache"/("agora-tools-"+REV)
    async with locks.setdefault("repo", asyncio.Lock()):
        if not (root/".ready").exists():
            root.mkdir(parents=True,exist_ok=True)
            await run(["git","init","-q"],cwd=root)
            await run(["git","fetch","--depth","1","https://github.com/alexsosn/Agora.git",REV],cwd=root)
            await run(["git","checkout","--detach",REV],cwd=root)
            (root/".ready").touch()
    return root/"plugins"

PACKAGES = {"ontotf":["ontotf[mcp]==0.2.0rc2","ontotf-mcp"],
            "perseus":["perseus-mcp==1.1.0","perseus-mcp"],
            "simtho":["simtho-mcp==0.5.0","simtho-mcp","--live"]}
SOURCES = {
    "cdli": ("macayu17/cdli-mcp-server", "fb78bae5f734420bf5c5d4566d331e6d92267a74"),
    "logeionicon": ("Corykidios/logeionicon_mcp", "26148efd6746c0834e3556514cec18be8471715c"),
}
NODE = ["--from", "nodejs-wheel==22.14.0"]


async def source_params(service):
    repo, rev = SOURCES[service]
    root = Path.home()/".cache"/("agora-"+service+"-"+rev)
    async with locks.setdefault(service, asyncio.Lock()):
        if not (root/".ready").exists():
            root.mkdir(parents=True, exist_ok=True)
            await run(["git","init","-q"], cwd=root)
            await run(["git","fetch","--depth","1",f"https://github.com/{repo}.git",rev], cwd=root)
            await run(["git","checkout","--detach",rev], cwd=root)
            if service == "cdli":
                npm = ["uvx", *NODE, "npm"]
                await run([*npm,"ci","--ignore-scripts","--no-audit","--no-fund"], cwd=root)
                await run([*npm,"run","build"], cwd=root)
            (root/".ready").touch()
    if service == "cdli":
        args = [*NODE, "node", str(root/"dist/index.js")]
    else:
        args = ["--python","3.13","--from","mcp>=1.21,<2","--with","beautifulsoup4>=4.12,<5",
                "--with","lxml>=5,<7","python","-E","-s",str(root/"logeionicon.py")]
    return StdioServerParameters(command="uvx",args=args,env=clean_env())


@asynccontextmanager
async def connect(service):
    if service not in ALLOW:
        raise ValueError("Unknown provider")
    if service in SOURCES:
        async with stdio_client(await source_params(service)) as streams:
            yield streams
        return
    if service in ("sefaria", "sefaria-developers"):
        url = ("https://chat.sefaria.org/mcp" if service == "sefaria"
               else "https://developers.sefaria.org/mcp")
        async with streamablehttp_client(url, timeout=30) as (read, write, _):
            yield read, write
        return
    root = await plugin_root()
    if service == "context":
        plugin = root / "context-fabric"
        args = ["run", "--locked", "--project", str(plugin), "--python", "3.13",
                "agora-context-fabric-mcp", "--plugin-root", str(plugin)]
        if os.environ.get("AGORA_DATA_ROOT"):
            args += ["--cache-dir", str(Path(os.environ["AGORA_DATA_ROOT"]) / "context-fabric")]
        params = StdioServerParameters(command="uv", args=args, env=clean_env())
        async with stdio_client(params) as streams:
            yield streams
        return
    if service == "sedra":
        args = ["run", "--locked", "--project", str(root / "sedra"), "agora-sedra-mcp"]
        cmd = "uv"
    elif service in PACKAGES:
        cmd = "uvx"

        args = ["--constraint",str(root/service/"runtime-constraints.txt"),"--from",*PACKAGES[service]]
    else:
        plugin = root / service
        manifest = json.loads((plugin/".claude-plugin/mcp.json").read_text())
        config, = manifest.values()
        if config.get("type") == "http" and config["url"].startswith("https://"):
            async with streamablehttp_client(config["url"], timeout=30) as (read, write, _):
                yield read, write
        elif config.get("command") == "uvx":
            args = [a.replace("${CLAUDE_PLUGIN_ROOT}", str(plugin)) for a in config["args"]]
            params = StdioServerParameters(command="uvx", args=args, cwd=plugin, env=clean_env())
            async with stdio_client(params) as streams:
                yield streams
        else:
            raise ValueError("Unsupported transport")
        return
    async with stdio_client(StdioServerParameters(command=cmd,args=args,env=clean_env())) as streams:
        yield streams

async def serve(service, queue):
    # The same task must own the stdio transport for its entire lifetime.
    current = None
    try:
        current = await queue.get()
        async with connect(service) as streams, ClientSession(*streams) as session:
            await session.initialize()
            while True:
                name, args, future = current
                async with asyncio.timeout(420):
                    if name:
                        result = await session.call_tool(name,args)
                    else:
                        result = (await session.list_tools()).tools
                if not future.done():
                    future.set_result(result)
                current = None
                current = await asyncio.wait_for(queue.get(), 1200)
    except Exception:
        pass
    finally:
        workers.pop(service,None)
        for item in [current]+[queue.get_nowait() for _ in range(queue.qsize())]:
            if item and not item[2].done():
                item[2].set_exception(RuntimeError("Provider unavailable"))

async def provider(service, name, args):
    if service not in workers:
        queue = asyncio.Queue(4)
        workers[service] = queue, asyncio.create_task(serve(service,queue))
    future = asyncio.get_running_loop().create_future()
    workers[service][0].put_nowait((name,args,future))
    return await future

async def execute(name, a, cal, cal_tools):
    if name.startswith("tf_"):
        if name=="tf_features" and "corpus" not in a:
            return response({"corpora":[source(k) for k in SPECS]})
        if a.get("corpus") not in SPECS or (name=="tf_search" and not a.get("template","").strip()):
            return response({"error":"Unknown corpus or missing template"}, True)
        async with locks.setdefault("tf-large" if a["corpus"] in {"dss","bhsa"} else "tf",asyncio.Lock()):
            raw = await run([sys.executable,str(ROOT/"tf_query.py")],json.dumps(a).encode(),timeout=360)
        data = json.loads(raw)
        return response(data, "error" in data)
    service, target, args = a.get("service"),a.get("tool"),a.get("arguments",{})
    if name=="agora_tools" and not service:
        return response({"agora_version": VERSION, "agora_revision": REV, "services":{k:len(v) for k,v in ALLOW.items()},
                         "context_loadable":sorted(CONTEXT),"native_tf":list(SPECS),
                         "notes":"Context-Fabric load allowlist, not a guarantee of available RAM. TLHdig-TF is experimental. Use tf_search for BHSA."})
    if service not in ALLOW or (target and target not in ALLOW[service]):
        return response({"error":"Unknown or disallowed service/tool"},True)
    if name=="agora_tools":
        if not target:
            return response({"service":service,"tools":ALLOW[service]})
        tools = cal_tools if service=="cal" else await provider(service,None,{})
        found = next((t for t in tools if t.name==target),None)
        if not found:
            return response({"error":"Tool not currently available"},True)
        data = found.model_dump(exclude_none=True)
        if target=="load_corpus":
            choices = [{"properties": {"resource_id": {"enum": sorted(CONTEXT)}}}]
            choices.extend({"properties": {"resource_id": {"const": key}, "version": {"enum": list(values)}}}
                           for key, values in EDITION_OPTIONS.items())
            data["inputSchema"] = {"type": "object", "required": ["resource_id"], "oneOf": [
                {**choice, "additionalProperties": False,
                 "required": list(choice["properties"])} for choice in choices
            ]}
        return response({"service":service,"tool":data})
    if not target or not isinstance(args,dict) or args.get("export_tsv") or args.get("max_override"):
        return response({"error":"Only read-only queries are allowed"},True)
    if target == "load_corpus":
        key = args.get("resource_id")
        if (not isinstance(key, str) or key not in CONTEXT
                or set(args) - {"resource_id", "version"}
                or ("version" in args and args["version"] not in EDITION_OPTIONS.get(key, ()))):
            return response({"error": "Unsupported resource or edition", "allowed": sorted(CONTEXT)}, True)
    if service=="cal":
        return await cal(target,args)
    result = await provider(service,target,args)
    return response({"service":service,"tool":target,"agora_revision":REV,
                     "result":result.structuredContent if result.structuredContent is not None else
                     [c.text for c in result.content if c.type=="text"]},result.isError)

async def dispatch(name,a,cal,cal_tools):
    key=hashlib.sha256(json.dumps([name,a],sort_keys=True).encode()).digest()
    now=time.monotonic()
    for k,(stamp,task) in list(jobs.items()):
        if task.done() and now-stamp>600:
            jobs.pop(k,None)
    if key not in jobs:
        if len(jobs)>=8:
            return response({"error":"Queue full; retry shortly"},True)
        async def guarded():
            try:
                async with asyncio.timeout(540):
                    return await execute(name,a,cal,cal_tools)
            except Exception:
                return response({"error":"Provider unavailable or request failed. Check the native schema and retry."},True)
        jobs[key]=(now,asyncio.create_task(guarded()))
    task=jobs[key][1]
    try:
        result=await asyncio.wait_for(asyncio.shield(task),16)
    except TimeoutError:
        return response({"status":"pending","next":"Repeat the identical call after 10 seconds to collect the result."})
    jobs.pop(key,None)
    return result
