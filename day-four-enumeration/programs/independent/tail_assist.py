"""Delegate untouched roots, archive the returned batches, and release their hosts."""
import base64
from datetime import datetime,timezone
import gzip
import io
import json
import os
from pathlib import Path
import secrets
import sys
import time
from urllib.error import HTTPError,URLError
from zipfile import ZipFile,ZIP_DEFLATED

from cloud import ROOT,STATE,DEST,IMAGE,Control,payload,execute,get,release,instance,unpack_reply
from evaluate import read,write

TRACK=STATE.parent/"assists.json"
ARCH=DEST/"auxiliary"
HOSTS=[{"gpu":{"id":"NVIDIA GeForce RTX 3090","count":1,"minVcpuCountPerGpu":32,"minRamPerGpu":32}},
       {"gpu":{"id":"NVIDIA RTX PRO 4500 Blackwell","count":1,"minVcpuCountPerGpu":32,"minRamPerGpu":32}},
       {"cpu":{"id":"cpu3c","vcpuCount":32}}]


def provision(r,control,source):
    name=f"day4-assist-r{r}"
    token=secrets.token_urlsafe(32)
    cmd=("import base64,io,os,zipfile;os.makedirs('/workspace/day4',exist_ok=True);os.chdir('/workspace/day4');"
         "zipfile.ZipFile(io.BytesIO(base64.b64decode(os.environ.pop('DAY4_SOURCE')))).extractall();"
         "os.execvp('python',['python','-B','-u','programs/independent/tail_worker.py'])")
    for req in HOSTS:
        params=dict(name=name,cloud="SECURE",image=IMAGE,disk=10,ports=["8080/http"],entrypoint=["python","-c"],
                    cmd=[cmd],env={"DAY4_SOURCE":source,"EVIDENCE_TOKEN":token,"ROOT_ID":str(r)}) | req
        try: item=unpack_reply(control.call("create-pod",{"body":params}))
        except RuntimeError as exc:
            if any(x in str(exc).lower() for x in ("available","stock","capacity","no instances","no machines")):continue
            raise
        return {"root":r,"id":item["id"],"name":name,"token":token,"shard":0,"released":False,"routed":False}
    return None


def launch():
    source=io.BytesIO(base64.b64decode(payload()))
    with ZipFile(source,"a",ZIP_DEFLATED) as z:
        z.write(Path(__file__).with_name("tail_worker.py"),"programs/independent/tail_worker.py")
    packed=base64.b64encode(source.getvalue()).decode()
    record=read(TRACK) if TRACK.exists() else {"nodes":[],"unavailable":[]}
    write(TRACK,record)
    with Control() as c:
        for r in (775,774,773):
            if r in record["unavailable"] or any(n["root"]==r for n in record["nodes"]):continue
            n=provision(r,c,packed)
            if n: record["nodes"].append(n)
            else: record["unavailable"].append(r)
            write(TRACK,record)
            print("Root",r,n["id"] if n else "no placement",flush=True)


def main_worker():
    return read(STATE)["pods"][0]


def set_routes(c,primary,record):
    routes={str(n["root"]):{"url":f"https://{n['id']}-8080.proxy.runpod.net","token":n["token"]}
            for n in record["nodes"] if n["routed"]}
    code="""import os,pathlib,base64
b=pathlib.Path('/workspace/day4/assist');b.mkdir(exist_ok=True)
p=b/'routes.tmp';p.write_text(os.environ['ROUTES']);p.replace(b/'routes.json')
w=next(pathlib.Path('/tmp').glob('day4-fresh-*/worker'))
native=w.with_name('worker-native')
if not native.exists():
 os.link(w,native)
gate=base64.b64decode(os.environ['GATE'])
if w.read_bytes()!=gate:
 q=w.with_name('worker-next');q.write_bytes(gate);q.chmod(0o755);q.replace(w)
print('ready')"""
    if execute(c,primary,code,{"ROUTES":json.dumps(routes),"GATE":base64.b64encode(Path(__file__).with_name("tail_gate.py").read_bytes()).decode()})!="ready":
        raise RuntimeError("live gate installation")


def install_bundle(c,primary,n,bundle):
    setup="""import os,pathlib,gzip,json,urllib.request
r=os.environ['ROOT_ID'];base=pathlib.Path('/workspace/day4/assist')
"""
    unpack="""data=json.loads(gzip.decompress(raw))
for i,rows in data.items():
 p=base/(r+'-'+i+'.json');t=p.with_suffix('.tmp');t.write_text(json.dumps(rows,separators=(',',':')));t.replace(p)
print(sum(map(len,data.values())))"""
    remote="""req=urllib.request.Request(os.environ['BUNDLE'],headers={'Authorization':'Bearer '+os.environ['KEY'],'User-Agent':'day4-evidence/1'})
with urllib.request.urlopen(req,timeout=15) as response: raw=response.read()
"""
    env={"ROOT_ID":str(n["root"]),"BUNDLE":f"https://{n['id']}-8080.proxy.runpod.net/bundle.json.gz","KEY":n["token"]}
    try:return int(execute(c,primary,setup+remote+unpack,env))
    except RuntimeError:
        # The desktop already holds the complete archive if cross-datacenter HTTPS fails.
        for pos in range(0,len(bundle),48000):
            chunk=bundle[pos:pos+48000]
            parts={"D"+str(i//9000):base64.b64encode(chunk[i:i+9000]).decode() for i in range(0,len(chunk),9000)}
            code=(setup+"import base64\nf=base/(r+'.upload');"
                  "p=f.open('wb' if os.environ['OFFSET']=='0' else 'r+b');p.seek(int(os.environ['OFFSET']));"
                  "p.write(b''.join(base64.b64decode(os.environ['D'+str(i)]) for i in range(int(os.environ['COUNT']))));p.close()")
            execute(c,primary,code,{"ROOT_ID":str(n["root"]),"OFFSET":str(pos),"COUNT":str(len(parts)),**parts})
        return int(execute(c,primary,setup+"raw=(base/(r+'.upload')).read_bytes()\n"+unpack,{"ROOT_ID":str(n["root"])}))


def supervise():
    record=read(TRACK)
    primary=main_worker()
    rootdir=DEST/"shard-0"
    basis=read(rootdir/"basis.json.gz")
    census=read(DEST/"shard-1/catalogue.json")
    ARCH.mkdir(exist_ok=True)
    if any(n["routed"] and not n["released"] for n in record["nodes"]):
        with Control() as c:set_routes(c,primary,record)
    while not all(n["released"] for n in record["nodes"]):
        for n in record["nodes"]:
            if n["released"]:continue
            r=n["root"]
            try:
                if not n.get("cached") and not n.get("failed"):
                    err=get(n,"/error.json")
                    if err:
                        n["failed"]=True;n["routed"]=False;write(TRACK,record)
                        with Control() as c:set_routes(c,primary,record)
                        (ARCH/f"r{r}-error.json").write_bytes(err)
                    elif not n["routed"]:
                        raw=get(n,"/ready.json")
                        if not raw:continue
                        info=json.loads(raw)
                        if info["mask"]!=basis["measured"][r][1] or info["root_length"]!=census[r]:
                            raise ArithmeticError("auxiliary geometry differs")
                        n["routed"]=True
                        try:
                            with Control() as c:set_routes(c,primary,record)
                        except BaseException:
                            n["routed"]=False
                            raise
                        write(TRACK,record)
                        print("Routed",r,info["expected"],flush=True)
                    else:
                        raw=get(n,"/complete.json")
                        if not raw:continue
                        info=json.loads(raw);bundle=get(n,"/bundle.json.gz")
                        data=json.loads(gzip.decompress(bundle))
                        ids=[i for block in data.values() for i,mask,v,work in block]
                        expected=[i for i in range(census[r]) if (r+i//12)%2==0]
                        if sorted(ids)!=expected or len(ids)!=info["received"]:raise ArithmeticError("auxiliary coverage")
                        (ARCH/f"r{r}.json.gz").write_bytes(bundle)
                        write(ARCH/f"r{r}-receipt.json",info)
                        with Control() as c:
                            if install_bundle(c,primary,n,bundle)!=len(ids):raise ArithmeticError("primary batch cache incomplete")
                        n["cached"]=True;write(TRACK,record)
                if n.get("cached") or n.get("failed"):
                    if release(n):
                        n["released"]=True;n["release_confirmed_utc"]=datetime.now(timezone.utc).isoformat()
                        write(TRACK,record);print("Released auxiliary",r,flush=True)
            except (HTTPError,URLError,OSError,RuntimeError) as exc:
                print("Retry",r,type(exc).__name__,str(exc)[:140],flush=True)
        if not all(n["released"] for n in record["nodes"]):time.sleep(12)
    summary={"unavailable":record["unavailable"],"nodes":[{k:v for k,v in n.items() if k in
             ("root","released","routed","cached","failed","release_confirmed_utc","placement")} for n in record["nodes"]]}
    write(ARCH/"deployment.json",summary)
    write(STATE.parent/"assists-complete.json",summary)


if __name__=="__main__":
    paths=read(STATE.parent/"tool-paths.json") if os.name!="nt" else json.loads((STATE.parent/"tool-paths.json").read_text(encoding="utf-8-sig"))
    os.environ["PATH"]=os.pathsep.join(str(Path(p).parent) for p in paths.values())+os.pathsep+os.environ["PATH"]
    from contextlib import redirect_stdout,redirect_stderr
    import traceback
    with (STATE.parent/"assists.log").open("a",encoding="utf8",buffering=1) as log,redirect_stdout(log),redirect_stderr(log):
        try: launch();supervise()
        except BaseException:traceback.print_exc();raise
