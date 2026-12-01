"""Windows Task Scheduler entry point with durable status for the experiment."""
from contextlib import redirect_stdout,redirect_stderr
import subprocess
import traceback
from pathlib import Path
import json
import os
import time
from threading import Event,Thread


def report_to_thread(scratch,log,event="completion"):
    thread_file=scratch/"report-thread.txt"
    if not thread_file.exists():
        return
    # Give an already active conversation time to deliver the same report.
    acknowledged=scratch/{"failure":"recovery-callback.json","budget":"budget-callback.json","completion":"reported.json"}[event]
    for _ in range(12):
        if acknowledged.exists(): return
        time.sleep(15)
    prompt=("本项目的独立复算、核验与发布脚本已完成。请读取 .edition/independent/published.json "
            "和 evidence/independent/run 下的新证据，复核远端提交与实例释放记录，检查最终 PDF，"
            "然后用中文向我报告本轮的迹实验、精确值、资源和论文链接。")
    if event=="failure":
        prompt=("本项目的无人值守复算整理脚本连续两次遇到错误。请检查 .edition/independent/collector.log "
                "和实例实际状态，保留已完成的分片，诊断并恢复原先已授权的任务，直至核验和发布。")
    if event=="budget":
        prompt=("Runpod 预付余额已低于当前两小时的租用成本，仍有显著工作量。请检查分片进度、剩余工作"
                "与预算，确保保留新实验已算的页，继续推进已授权的复算和发布。")
    subprocess.run(["codex","exec","resume",thread_file.read_text(encoding="utf-8-sig").strip(),prompt],
                   check=True,cwd=scratch.parents[1],stdout=log,stderr=log,stdin=subprocess.DEVNULL,
                   creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    acknowledged.write_text(json.dumps({"reported_by":"completion_callback"}))


def monitor_credit(scratch,log,stop):
    from cloud import Control,DEST,STATE,instance
    from evaluate import read
    while not stop.wait(1800):
        try:
            state=read(STATE)
            live=[n for n in state["pods"] if not n.get("mirrored")]
            if not live: return
            size=read(DEST.parent/"trace-study.json")["targeted_workload"]["total_leaves"]/state["shards"]
            if all(read(DEST/f"shard-{n['shard']}"/"progress.json")["received"]>0.9*size for n in live):
                continue
            with Control() as c:
                balance=c.call("get-balance",{})["balanceAmount"]
                cost=sum(float((instance(c,n) or {}).get("cost",0)) for n in live)
            if float(balance)<2*cost:
                report_to_thread(scratch,log,"budget")
                return
        except Exception as exc:
            print("Credit check:",type(exc).__name__,file=log)


if __name__=="__main__":
    root=Path(__file__).resolve().parents[2]
    os.chdir(root)
    executables=json.loads((root/".edition/independent/tool-paths.json").read_text(encoding="utf-8-sig"))
    os.environ["PATH"]=os.pathsep.join(dict.fromkeys(str(Path(p).parent) for p in executables.values()))+os.pathsep+os.environ["PATH"]
    with (root/".edition/independent/collector.log").open("a",encoding="utf8",buffering=1) as log:
        with redirect_stdout(log),redirect_stderr(log):
            try:
                if not (root/".edition/independent/published.json").exists():
                    from cloud import DEST,watch
                    stopped=Event()
                    Thread(target=monitor_credit,args=(root/".edition/independent",log,stopped),daemon=True).start()
                    try: watch()
                    finally: stopped.set()
                    from finish import finish
                    finish(DEST)
                report_to_thread(root/".edition/independent",log)
                if os.name=="nt":
                    names=["Day4IndependentEvidence"]
                    if (root/".edition/independent/assists-complete.json").exists(): names.insert(0,"Day4TailAssist")
                    for name in names:
                        subprocess.run(["schtasks","/Delete","/TN",name,"/F"],stdout=log,stderr=log,
                                       creationflags=subprocess.CREATE_NO_WINDOW)
            except BaseException:
                traceback.print_exc(file=log)
                failed=root/".edition/independent/collector-failed.txt"
                if failed.exists():
                    report_to_thread(failed.parent,log,"failure")
                failed.touch()
                raise
