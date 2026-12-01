"""Move a live logical shard after verifying its durable batch prefix and its replacement."""
import base64
from datetime import datetime,timezone
import gzip
import json
from pathlib import Path
import time

from cloud import Control,DEST,STATE,execute,get,instance,mirror,payload,release,save
from checkpoint import checkpoint
from evaluate import read,write


def now():
    return datetime.now(timezone.utc).isoformat()


def stage(control,node):
    item=instance(control,node)
    if item is None: raise RuntimeError("the replacement no longer exists")
    if item["name"]!=node["name"] or "8080/http" not in (item.get("ports") or []):
        keep={p for p in (item.get("ports") or []) if isinstance(p,str)}
        control.call("update-pod",{"id":node["id"],"body":{"name":node["name"],"ports":sorted(keep|{"8080/http"})}})
    root="/workspace/day4"
    if execute(control,node,"from pathlib import Path;print(Path('/workspace/day4/ready').is_file())")=="True":
        return
    data=payload()
    execute(control,node,"from pathlib import Path;Path('/workspace/day4').mkdir(exist_ok=True,parents=True)")
    for i in range(0,len(data),12000):
        execute(control,node,f"import os;from pathlib import Path;Path('{root}/part-{i:08d}').write_text(os.environ['PART'])",
                {"PART":data[i:i+12000]})
    boot=("import os,base64,io,zipfile,subprocess,pathlib;os.chdir('/workspace/day4');"
          "data=''.join(x.read_text() for x in sorted(pathlib.Path('.').glob('part-*')));"
          "zipfile.ZipFile(io.BytesIO(base64.b64decode(data))).extractall();"
          "out=open('boot.log','ab');subprocess.Popen(['python','-B','-u','programs/independent/serve.py'],"
          "stdout=out,stderr=out,stdin=subprocess.DEVNULL,start_new_session=True)")
    execute(control,node,boot,{"EVIDENCE_TOKEN":node["token"],"SHARD":str(node["shard"]),
                               "SHARDS":"2","WORKERS":"32","DAY4_WAIT_FOR_CARRY":"1"})


def freeze(control,node):
    code="""import json,os,pathlib,signal
from datetime import datetime,timezone
for f in pathlib.Path('/proc').glob('[0-9]*/comm'):
 try:
  if f.read_text().strip() in ('worker','planner'): os.kill(int(f.parent.name),signal.SIGSTOP)
 except (FileNotFoundError,ProcessLookupError):pass
cg=pathlib.Path('/sys/fs/cgroup')
cpu=int(dict(line.split() for line in (cg/'cpu.stat').read_text().splitlines())['usage_usec'])/1e6
print(json.dumps({'end_utc':datetime.now(timezone.utc).isoformat(),'cpu_seconds':cpu,
                  'memory_peak_bytes':int((cg/'memory.peak').read_text())}))"""
    return json.loads(execute(control,node,code))


def advance(state,path):
    request=read(path)
    new=request["new"]
    shard=new["shard"]
    folder=DEST/f"shard-{shard}"
    old=request["old"]
    step=request.get("step","stage")
    if state["pods"][shard]["id"]==new["id"]:
        if not release(old): return
        if all(n["id"]!=old["id"] for n in state.setdefault("previous_hosts",[])):
            state["previous_hosts"].append({"id":old["id"],"shard":shard,"placement":old.get("placement"),
                                           "release_confirmed_utc":now()})
            save(state)
        path.replace(path.with_name(f"handover-shard-{shard}.completed"))
        print("Replacement collecting; original instance released.",flush=True)
        return
    with Control() as control:
        if step=="stage":
            stage(control,new)
            request["step"]="ready"
        elif step=="ready":
            if execute(control,new,"from pathlib import Path;print(Path('/workspace/day4/ready').is_file())")!="True": return
            json.loads(get(new,"/files"))
            request["freeze"]=freeze(control,old)
            item=instance(control,old)
            request["freeze"]["placement"]={k:item[k] for k in ("cost","dataCenterId","cpu","gpu") if item.get(k) is not None}
            request["freeze_clock"]=time.time()
            request["step"]="frozen"
        elif step=="frozen":
            if time.time()-request["freeze_clock"]<55: return
            if mirror(old)!="running": raise ValueError("source shard already ended")
            carry=checkpoint(folder,read(Path(request["catalogue"])))
            write(folder/"carry.json.gz",carry)
            mark=read(folder/"start.json")
            mark.update(request["freeze"],pages=carry["pages"],received=carry["received"],
                        cpu_clock="cgroup lifetime, including setup and diagnostic work")
            mark["host"]["memory.peak"]=str(mark["memory_peak_bytes"])
            mark["elapsed_seconds"]=(datetime.fromisoformat(mark["end_utc"])-datetime.fromisoformat(mark["start_utc"])).total_seconds()
            write(folder/"earlier-phases.json",[mark])
            packed=base64.b64encode(gzip.compress(json.dumps(carry).encode())).decode()
            execute(control,new,"import os,base64,gzip;from pathlib import Path;p=Path('/workspace/day4/carry-start.tmp');"
                    "p.write_bytes(gzip.decompress(base64.b64decode(os.environ['CARRY'])));p.replace(p.with_suffix('.json'))",
                    {"CARRY":packed})
            request["step"]="validating"
        elif step=="validating":
            files=json.loads(get(new,"/files"))
            if "error.json" in files:
                raise RuntimeError("replacement failed: "+get(new,"/file/error.json").decode()[-180:])
            carry=read(folder/"carry.json.gz")
            page=f"page-{carry['pages']:05d}.json.gz"
            if page not in files: return
            def remote(name): return json.loads(gzip.decompress(get(new,"/file/"+name)))
            if remote("easy.json.gz")!=read(folder/"easy.json.gz"): raise ValueError("presolved counts changed")
            a,b=remote("basis.json.gz"),read(folder/"basis.json.gz")
            if {k:v for k,v in a.items() if k!="planning_seconds"}!={k:v for k,v in b.items() if k!="planning_seconds"}:
                raise ValueError("replacement basis differs")
            if remote("carry.json.gz")!=carry: raise ValueError("checkpoint identity")
            first=remote(page)
            for r,i,value,_ in first:
                if int(value)<=0 or int(carry["finished_batches"].get(str(r),"0"),16)&(1<<(i//carry["batch"])):
                    raise ValueError("replacement recalculated an owned batch")
            fresh=json.loads(get(new,"/file/start.json"))
            if fresh["carried_values"]!=carry["received"] or not first: raise ValueError("replacement has no new work")
            write(folder/"start.json",fresh)
            state["pods"][shard]=new
            save(state)
            print("Validated replacement; preserving",carry["received"],"earlier leaf records",flush=True)
        else: raise ValueError("unknown handover stage")
    write(path,request)
