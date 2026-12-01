"""Use the locally authenticated Runpod MCP connection for the detached collector."""
import json
import subprocess
import shutil
import sys
from pathlib import Path


class Control:
    def __enter__(self):
        self.proc=subprocess.Popen([shutil.which("codex"),"app-server","--listen","stdio://"],
            stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
            text=True,encoding="utf8",creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        self.seq=0
        self.rpc("initialize",{"clientInfo":{"name":"day4-collector","version":"1"},
                               "capabilities":{"experimentalApi":True}})
        self.send({"method":"initialized"})
        self.thread=self.rpc("thread/start",{"ephemeral":True,"cwd":str(Path.cwd())})["thread"]["id"]
        return self

    def __exit__(self,*args):
        self.proc.stdin.close()
        self.proc.terminate()
        self.proc.wait(timeout=10)

    def send(self,msg):
        self.proc.stdin.write(json.dumps(msg)+"\n")
        self.proc.stdin.flush()

    def rpc(self,method,params):
        self.seq+=1
        self.send({"id":self.seq,"method":method,"params":params})
        for line in self.proc.stdout:
            msg=json.loads(line)
            if msg.get("id")==self.seq:
                if "error" in msg:
                    raise RuntimeError(str(msg["error"])[:600])
                return msg["result"]
        raise RuntimeError("local control connection closed")

    def call(self,name,args):
        reply=self.rpc("mcpServer/tool/call",{"threadId":self.thread,"server":"runpod","tool":name,"arguments":args})
        if reply.get("isError"):
            raise RuntimeError(str(reply["content"])[:500])
        if reply.get("structuredContent"): return reply["structuredContent"]
        data=(reply.get("content") or [{}])[0].get("text","")
        try:
            return json.loads(data)
        except ValueError:
            return {"message":data}


if __name__=="__main__":
    with Control() as control:
        print("Runpod connected, number of current pods:",len(control.call("list-pods",{})["pods"]))
