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
from mcp.client.sse import sse_client
from mcp.types import CallToolResult, TextContent, Tool
from tf_query import SPECS, source

ROOT = Path(__file__).resolve().parent
REV = "90d358bed517b761231889bab856dafe0232bebb"
ALLOW = json.loads((ROOT / "agora/tools.json").read_text())
CONTEXT = {"bhsa","cuc","peshitta","dss","targum","sp","extrabiblical","syriac",
           "TLHdig-TF","pseudepigrapha","aleppo","quran","nena_tf","Nestle1904GBI","tischendorf_tf"}
SERVICE = {"type":"string","enum":list(ALLOW)}
STRING = {"type":"string"}
CORPUS = {"type":"string","enum":list(SPECS)}
def tool(name, desc, fields, required=()):
    return Tool(name=name,description=desc,inputSchema=dict(type="object",properties=fields,
                required=list(required),additionalProperties=False))

PRIVATE = [
    tool("similar_passages","Rank Gothic verses by lexical, latent or hybrid similarity.",
         {"book":STRING,"chapter":{"type":"integer","minimum":1},"verse":{"type":"integer","minimum":1},
          "corpus":{"type":"string","enum":["gothic"]},"limit":{"type":"integer","minimum":1,"maximum":25},
          "mode":{"type":"string","enum":["hybrid","lexical","latent"]}},["book","chapter","verse"]),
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

@asynccontextmanager
async def connect(service):
    if service=="sefaria":
        async with sse_client("https://mcp.sefaria.org/sse",timeout=30) as streams:
            yield streams
        return
    root = await plugin_root()
    if service in ("context","sedra"):
        path = str(root/("context-fabric" if service=="context" else "sedra"))
        args = ["run","--locked","--project",path]
        if service=="context":
            args += ["--python","3.13","agora-context-fabric-mcp","--plugin-root",path]
            if os.environ.get("AGORA_DATA_ROOT"):
                args += ["--cache-dir", str(Path(os.environ["AGORA_DATA_ROOT"]) / "context-fabric")]
        else:
            args += ["agora-sedra-mcp"]
        cmd = "uv"
    else:
        cmd = "uvx"
        spec = {"ontotf":["ontotf[mcp]==0.2.0rc2","ontotf-mcp"],
                "perseus":["perseus-mcp==1.1.0","perseus-mcp"],
                "simtho":["simtho-mcp==0.5.0","simtho-mcp","--live"]}[service]
        args = ["--constraint",str(root/service/"runtime-constraints.txt"),"--from",*spec]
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
    if name == "similar_passages":
        from app import similar_passages
        async with locks.setdefault("similarity", asyncio.Lock()):
            return response(json.loads(await asyncio.to_thread(similar_passages, **a)))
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
        return response({"services":{k:len(v) for k,v in ALLOW.items()},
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
            data["inputSchema"]={"type":"object","properties":{"resource_id":{"type":"string","enum":sorted(CONTEXT)}},
                                 "required":["resource_id"],"additionalProperties":False}
        return response({"service":service,"tool":data})
    if not target or not isinstance(args,dict) or args.get("export_tsv") or args.get("max_override"):
        return response({"error":"Only read-only queries are allowed"},True)
    if target=="load_corpus" and (set(args)!={"resource_id"} or args["resource_id"] not in CONTEXT):
        return response({"error":"Supply only an approved resource_id","allowed":sorted(CONTEXT)},True)
    if service=="cal":
        return await cal(target,args)
    result = await provider(service,target,args)
    envelope = {"service":service,"tool":target,"agora_revision":REV,
                "result":result.structuredContent if result.structuredContent is not None else
                [c.text for c in result.content if c.type=="text"]}
    if service == "context" and target in ("list_available_corpora", "describe_available_corpus",
                                           "list_collection_members"):
        # The upstream catalog is broader than the reviewed hosted subset.
        # Preserve its payload; expose the actual gateway policy separately.
        envelope["cloud_loadable_resource_ids"] = sorted(CONTEXT)
    return response(envelope,result.isError)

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
