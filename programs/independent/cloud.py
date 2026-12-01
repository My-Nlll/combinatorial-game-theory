"""Provision source-only shards and collect immutable output using local MCP auth."""
import argparse
import base64
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import gzip
import io
import json
import os
from pathlib import Path
import platform
import secrets
import time
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
from zipfile import ZipFile, ZIP_DEFLATED

from runpod_control import Control

ROOT=Path(__file__).resolve().parents[2]
STATE=ROOT/".edition/independent/cloud.json"
IMAGE="python:3.12-bookworm@sha256:5e965ab0300c6aed2ba5f7446df50334c6895177533418954f4ab5f72cefb9a7"
DEST=ROOT/"evidence/independent/run"


def save(doc):
    tmp=STATE.with_suffix(".tmp")
    tmp.write_text(json.dumps(doc),encoding="utf8")
    tmp.replace(STATE)


def payload():
    allowed=["evidence/independent/input/games.txt","programs/compute/restart_exact/ideal_bag_dp.cpp"]
    allowed+=["programs/independent/"+n for n in
              ("order.py","native.py","trace_native.cpp","traces.py","evaluate.py","run.py","serve.py")]
    data=io.BytesIO()
    with ZipFile(data,"w",ZIP_DEFLATED) as z:
        for name in allowed: z.write(ROOT/name,name)
    return base64.b64encode(data.getvalue()).decode()


def unpack_reply(reply):
    return reply.get("pod",reply)


def launch(count,flavor,dc):
    if STATE.exists():
        raise FileExistsError("this run already has a cloud launch record")
    STATE.parent.mkdir(parents=True,exist_ok=True)
    state={"shards":count,"pods":[],"created":time.time(),"image":IMAGE,"dc":dc,"flavor":flavor}
    bundle=payload()
    code=("import base64,io,os,zipfile;os.makedirs('/workspace/day4',exist_ok=True);"
          "os.chdir('/workspace/day4');zipfile.ZipFile(io.BytesIO(base64.b64decode(os.environ.pop('DAY4_SOURCE')))).extractall();"
          "os.execvp('python',['python','-B','-u','programs/independent/serve.py'])")
    with Control() as control:
        for shard in range(count):
            token=secrets.token_urlsafe(32)
            params={"name":f"day4-independent-{shard+1}","cloud":"SECURE","cpu":{"id":flavor,"vcpuCount":32},
                    "dataCenterIds":[dc],"image":IMAGE,"disk":10,"ports":["8080/http"],
                    "entrypoint":["python","-c"],"cmd":[code],
                    "env":{"DAY4_SOURCE":bundle,"EVIDENCE_TOKEN":token,"SHARD":str(shard),"SHARDS":str(count),"WORKERS":"32"}}
            item=unpack_reply(control.call("create-pod",{"body":params}))
            pid=item["id"]
            state["pods"].append({"id":pid,"shard":shard,"token":token,"released":False})
            save(state)
            read=unpack_reply(control.call("get-pod",{"id":pid}))
            print(shard,pid,read.get("status"),read.get("costPerHr",read.get("price")) ,flush=True)


def get(node,path):
    host=f"https://{node['id']}-8080.proxy.runpod.net"
    req=Request(host+path,headers={"Authorization":"Bearer "+node["token"],"User-Agent":"day4-evidence/1"})
    with urlopen(req,timeout=35) as response:
        return response.read()


def execute(control,node,program,env=None):
    body={"command":["python","-c",program],"timeoutSeconds":20}
    if env: body["env"]=env
    reply=control.call("exec-pod",{"id":node["id"],"body":body})
    if reply.get("exitCode")!=0 or reply.get("timedOut"):
        raise RuntimeError("remote command failed: "+str(reply.get("stderr",""))[-340:])
    return reply.get("stdout","").strip()


def mirror(node):
    directory=DEST/("shard-"+str(node["shard"]))
    directory.mkdir(parents=True,exist_ok=True)
    files=json.loads(get(node,"/files"))
    progress=None
    if files.pop("progress.json",None) is not None:
        progress=json.loads(get(node,"/file/progress.json"))
        for i in range(progress["pages"]):
            name=f"page-{i:05d}.json.gz"
            if not (directory/name).is_file(): files.setdefault(name,None)
    def download(item):
        name,length=item
        dst=directory/name
        if dst.exists() and (length is None or dst.stat().st_size==length): return
        raw=get(node,"/file/"+name)
        if length is not None and len(raw)!=length: raise IOError("incomplete download")
        json.loads(gzip.decompress(raw) if name.endswith(".gz") else raw)
        tmp=dst.with_suffix(".part")
        tmp.write_bytes(raw);tmp.replace(dst)
    with ThreadPoolExecutor(max_workers=6) as pool:
        list(pool.map(download,files.items()))
    if progress is not None:
        tmp=directory/"progress.part"
        tmp.write_text(json.dumps(progress,separators=(",",":")),encoding="utf8");tmp.replace(directory/"progress.json")
    if "error.json" in files: return "error"
    if "complete.json" in files:
        report=json.loads((directory/"complete.json").read_text())
        pages=[directory/f"page-{i:05d}.json.gz" for i in range(report["pages"])]
        if all(f.exists() for f in pages) and (directory/"catalogue.json").exists() and (directory/"basis.json.gz").exists() and (directory/"easy.json.gz").exists():
            total=sum(len(json.loads(gzip.decompress(f.read_bytes()))) for f in pages)
            if total!=report["received"]: raise IOError("incomplete evidence")
            return "complete"
    return "running"

def instance(control,node):
    try:
        return unpack_reply(control.call("get-pod",{"id":node["id"]}))
    except RuntimeError as exc:
        if any(marker in str(exc).lower() for marker in ("404","not found","does not exist")):
            return None
        raise


def release(node):
    with Control() as control:
        item=instance(control,node)
        if item is not None:
            if item.get("id")!=node["id"] or item.get("name")!=node.get("name",f"day4-independent-{node['shard']+1}"):
                raise RuntimeError("unexpected instance identity")
            node["placement"]={k:item[k] for k in ("cost","dataCenterId","cpu","gpu") if item.get(k) is not None}
            control.call("delete-pod",{"id":node["id"]})
        return instance(control,node) is None


def watch():
    state=json.loads(STATE.read_text())
    failed_polls={}
    if len(state["pods"])!=state["shards"]: raise RuntimeError("provisioning incomplete")
    while not all(n["released"] for n in state["pods"]):
        request=STATE.parent/"handover.json"
        if request.exists():
            from handover import advance
            try: advance(state,request)
            except Exception as exc:
                print("Handover retry",type(exc).__name__,str(exc)[:200],flush=True)
        for n in state["pods"]:
            if n["released"]: continue
            try:
                status=n.get("mirrored") or mirror(n)
                failed_polls[n["id"]]=0
            except (HTTPError,URLError,TimeoutError,OSError,ValueError) as e:
                print(n["id"],type(e).__name__,str(e)[:130],flush=True)
                failed_polls[n["id"]]=failed_polls.get(n["id"],0)+1
                if failed_polls[n["id"]]%8==0:
                    with Control() as control:
                        if instance(control,n) is None:
                            raise RuntimeError(f"shard {n['shard']} disappeared before its final receipt")
                continue
            if status in ("complete","error"):
                # Persist successful download before deleting the sole cloud copy.
                n["mirrored"]=status
                save(state)
            if n.get("mirrored"):
                if n["shard"]==0 and (STATE.parent/"assists.json").exists() and not (STATE.parent/"assists-complete.json").exists():
                    continue
                try:
                    if not release(n): continue
                except (RuntimeError,OSError) as exc:
                    print("release retry",n["id"],str(exc)[:180],flush=True)
                    continue
                n["released"]=True
                n["outcome"]=n["mirrored"]
                n["release_confirmed_utc"]=datetime.now(timezone.utc).isoformat()
                save(state)
                print("Released",n["id"],status,flush=True)
        if not all(n["released"] for n in state["pods"]): time.sleep(75)
    if any(n["outcome"]!="complete" for n in state["pods"]):
        raise RuntimeError("a shard reported failure; see its error.json")
    from merge import merge
    from evaluate import write
    from compare import compare
    auxiliary=DEST/"auxiliary/deployment.json"
    write(DEST/"cloud-receipt.json",{"initial_instance_class":state["flavor"],"initial_datacenter":state["dc"],
          "image":state["image"],"shards":[{"shard":n["shard"],"placement":n.get("placement"),"release_confirmed_utc":n["release_confirmed_utc"],
          "outcome":n["outcome"]} for n in state["pods"]],
          "superseded":[{"shard":n["shard"],"placement":n.get("placement"),"release_confirmed_utc":n["release_confirmed_utc"]}
                        for n in state.get("previous_hosts",[])],
          "auxiliary":json.loads(auxiliary.read_bytes())["nodes"] if auxiliary.exists() else []})
    verification_start=time.perf_counter()
    table,report=merge([DEST/f"shard-{s}" for s in range(state["shards"])])
    write(DEST/"results.json.gz",table)
    comparison=compare(DEST/"results.json.gz")
    report["local_verification"]={"elapsed_seconds":time.perf_counter()-verification_start,
                                  "system":platform.platform(),"processor":platform.processor()}
    write(DEST/"resources.json",report)
    write(DEST/"comparison.json",comparison)
    print("Independent results and pointwise comparison validated.",flush=True)


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    sub=cli.add_subparsers(dest="command",required=True)
    create=sub.add_parser("launch")
    create.add_argument("count",type=int)
    create.add_argument("flavor")
    create.add_argument("datacenter")
    sub.add_parser("watch")
    args=cli.parse_args()
    if args.command=="launch": launch(args.count,args.flavor,args.datacenter)
    else: watch()
