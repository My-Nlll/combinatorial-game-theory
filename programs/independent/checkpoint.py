"""Describe completed native batches using their indices, without sending their values."""
import argparse
from collections import defaultdict
from pathlib import Path
from evaluate import read,write


def checkpoint(folder,catalogue,status=None):
    start=read(folder/"start.json")
    if status is None: status=read(folder/"progress.json")
    batch=start["batch"]
    finished=defaultdict(int)
    groups=defaultdict(int)
    received=0
    for number in range(status["pages"]):
        for r,i,value,work in read(folder/f"page-{number:05d}.json.gz"):
            if not(0<=r<len(catalogue) and 0<=i<catalogue[r] and int(value)>0 and work>=0):
                raise ValueError("invalid checkpoint record")
            k,j=divmod(i,batch)
            if (r+k)%start["shards"]!=start["shard"] or groups[r,k]&(1<<j):
                raise ValueError("duplicate or incorrectly owned leaf")
            groups[r,k]|=1<<j
            received+=1
    for (r,k),mask in groups.items():
        if mask!=(1<<min(batch,catalogue[r]-batch*k))-1:
            raise ValueError("partial native batch")
        finished[r]|=1<<k
    if received!=status["received"]:
        raise ValueError("progress total differs from its pages")
    return {key:start[key] for key in ("shard","shards","cutoff","batch")} | {
        "pages":status["pages"],"received":received,"finished_batches":{str(r):hex(v) for r,v in finished.items()}}


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("folder",type=Path)
    cli.add_argument("catalogue",type=Path)
    cli.add_argument("output",type=Path)
    args=cli.parse_args()
    write(args.output,checkpoint(args.folder,read(args.catalogue)))
