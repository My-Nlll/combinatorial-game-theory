#!/usr/bin/env python3
"""Substitute a verified remote batch for an identical native batch of the live worker."""
import json
import os
from pathlib import Path
import sys
import subprocess
import time
from urllib.request import Request,urlopen

BASE=Path("/workspace/day4/assist")


def main():
    native=str(Path(sys.argv[0]).with_name("worker-native"))
    r=Path(sys.argv[1]).stem.removeprefix("r") if len(sys.argv)==3 and sys.argv[2]=="batch-leaves" else ""
    def owner():return json.loads((BASE/"routes.json").read_text()).get(r)
    if not r or not owner():os.execv(native,[native,*sys.argv[1:]])
    raw=sys.stdin.buffer.read()
    pairs=[(int(i),m.decode()) for i,m in (line.split() for line in raw.splitlines())]
    first=pairs[0][0]
    local=BASE/f"{r}-{first}.json"
    while True:
        route=owner()
        if local.exists():
            rows=json.loads(local.read_bytes())
            break
        if route is None:
            sys.exit(subprocess.run([native,*sys.argv[1:]],input=raw).returncode)
        try:
            req=Request(route["url"]+f"/b-{first}.json",headers={"Authorization":"Bearer "+route["token"],
                                                               "User-Agent":"day4-evidence/1"})
            with urlopen(req,timeout=12) as reply:
                if reply.status==200:
                    rows=json.loads(reply.read())
                    break
        except OSError:pass
        time.sleep(2)
    if [(i,m) for i,m,v,w in rows]!=pairs or any(int(v)<=0 or w<0 for i,m,v,w in rows):
        raise ValueError("delegated batch differs from live leaf inputs")
    sys.stdout.write("".join(f"{i} {v} {w}\n" for i,m,v,w in rows))


if __name__=="__main__":main()
