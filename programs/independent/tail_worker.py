"""Reconstruct and count one designated root's batches on an auxiliary CPU host."""
from concurrent.futures import ThreadPoolExecutor,as_completed
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import gzip
import hmac
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import threading
import time
import traceback

OUT=Path("aux-output")
OUT.mkdir(exist_ok=True)
ROOT_ID=int(os.environ["ROOT_ID"])
TOKEN=os.environ["EVIDENCE_TOKEN"]


def save(name,value):
    data=json.dumps(value,separators=(",",":")).encode()
    dst=OUT/name
    tmp=dst.with_suffix(".part")
    tmp.write_bytes(gzip.compress(data) if name.endswith(".gz") else data)
    tmp.replace(dst)


def count():
    try:
        subprocess.run([sys.executable,"-m","pip","install","--quiet","--disable-pip-version-check","igraph==1.0.0","python-flint==0.9.0"],check=True)
        from run import Order,easy_counts,plan,pack,count_batch,compile_binaries,BATCH,stamp,host
        r=ROOT_ID
        workers=32
        start=time.monotonic()
        cpu0=os.times()
        info={"root":r,"shard":0,"shards":2,"workers":workers,"start_utc":stamp(),"host":host()}
        with tempfile.TemporaryDirectory() as temp:
            tmp=Path(temp)
            planner,worker=compile_binaries(tmp)
            p=Order()
            easy=easy_counts(p,worker)
            basis=plan("fixed",[int(m,16) for m in easy])
            h=basis["measured"][r][1]
            path=tmp/f"r{r}.in"
            path.write_text(p.payload(int(h,16)),encoding="ascii")
            leaves=pack(planner,path,int(h,16).bit_count())
            starts=[i for i in range(0,len(leaves),BATCH) if (r+i//BATCH)%2==0]
            info.update(mask=h,root_length=len(leaves),expected=sum(min(BATCH,len(leaves)-i) for i in starts))
            save("ready.json",info)
            def run_batch(i):
                batch=list(enumerate(leaves[i:i+BATCH],i))
                rows=count_batch(worker,path,r,batch)
                payload=[[j,m.decode(),v,w] for (j,m),(_,_,v,w) in zip(batch,rows)]
                save(f"b-{i}.json",payload)
                return i,payload
            bundle={}
            with ThreadPoolExecutor(max_workers=workers) as pool:
                work=[pool.submit(run_batch,i) for i in starts]
                for future in as_completed(work):
                    i,rows=future.result()
                    bundle[i]=rows
                    if len(bundle)%32==0: save("progress.json",{"batches":len(bundle),"total":len(starts)})
            save("bundle.json.gz",bundle)
        info.update(end_utc=stamp(),elapsed_seconds=time.monotonic()-start,cpu_seconds=sum(os.times()[:4])-sum(cpu0[:4]),
                    received=sum(map(len,bundle.values())),host=host())
        if info["received"]!=info["expected"]: raise ValueError("failed to cover the assigned root")
        save("complete.json",info)
    except BaseException:
        save("error.json",{"error":traceback.format_exc()})
        raise


class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def do_GET(self):
        if not hmac.compare_digest(self.headers.get("Authorization",""),"Bearer "+TOKEN):
            self.send_error(403);return
        name=self.path.removeprefix("/")
        if not re.fullmatch(r"ready\.json|complete\.json|progress\.json|error\.json|bundle\.json\.gz|b-\d+\.json",name):
            self.send_error(404);return
        f=OUT/name
        data=f.read_bytes() if f.is_file() else b""
        self.send_response(200 if data else 202)
        self.send_header("Content-Length",str(len(data)));self.send_header("Cache-Control","no-store");self.end_headers()
        self.wfile.write(data)


if __name__=="__main__":
    http=ThreadingHTTPServer(("0.0.0.0",8080),Handler)
    threading.Thread(target=count,daemon=True).start()
    http.serve_forever()
