"""Read-only delivery of completed evidence pages while a Runpod shard runs."""
from functools import partial
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import hmac
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import threading
import traceback

ROOT=Path.cwd()
OUT=ROOT/"output"
TOKEN=os.environ["EVIDENCE_TOKEN"]
PUBLIC=re.compile(r"(?:start|progress|catalogue|complete|error)\.json|(?:basis|easy|page-\d+)\.json\.gz")


class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass

    def do_GET(self):
        if not hmac.compare_digest(self.headers.get("Authorization",""),"Bearer "+TOKEN):
            self.send_error(403)
            return
        if self.path=="/files":
            files={p.name:p.stat().st_size for p in OUT.glob("*") if PUBLIC.fullmatch(p.name)}
            body=json.dumps(files).encode()
        elif self.path.startswith("/file/") and PUBLIC.fullmatch(self.path[6:]):
            try:
                body=(OUT/self.path[6:]).read_bytes()
            except FileNotFoundError:
                self.send_error(404)
                return
        else:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Length",str(len(body)))
        self.send_header("Cache-Control","no-store")
        self.end_headers()
        self.wfile.write(body)


def compute():
    try:
        subprocess.run([sys.executable,"-m","pip","install","--disable-pip-version-check","--quiet",
                        "igraph==1.0.0","python-flint==0.9.0"],check=True)
        from run import run
        run(OUT,int(os.environ["WORKERS"]),int(os.environ["SHARD"]),int(os.environ["SHARDS"]),"fixed")
    except BaseException:
        OUT.mkdir(exist_ok=True)
        tmp=OUT/"error.tmp"
        tmp.write_text(json.dumps({"traceback":traceback.format_exc()}))
        tmp.replace(OUT/"error.json")
        raise


if __name__=="__main__":
    server=ThreadingHTTPServer(("0.0.0.0",8080),Handler)
    threading.Thread(target=compute,daemon=True).start()
    server.serve_forever()
