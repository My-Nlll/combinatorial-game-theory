"""Complete the paper and publish only after the fresh comparison has passed."""
from datetime import datetime
from pathlib import Path
import json
import re
import shutil
import subprocess
import tempfile

from compare import compare
from evaluate import read
from benchmark import targeted_workload
from run import NO_WINDOW


def finish(dest):
    root=Path(__file__).resolve().parents[2]
    receipt=read(dest/"comparison.json")
    if compare(dest/"results.json.gz")!=receipt:
        raise ArithmeticError("final comparison")
    base=dest/"shard-0"
    if targeted_workload(base/"basis.json.gz",base/"catalogue.json")!=read(dest.parent/"trace-study.json")["targeted_workload"]:
        raise ArithmeticError("trace pilot workload differs from the independent run")
    resources=read(dest/"resources.json")
    machines=resources["machines"]
    assistants=resources.get("auxiliary_machines",[])
    first=min(datetime.fromisoformat(m["start_utc"]) for m in machines+assistants)
    last=max(datetime.fromisoformat(m["end_utc"]) for m in machines+assistants)
    wall=(last-first).total_seconds()/3600
    started=first.strftime("%d %B %Y").lstrip("0")
    cpu=resources["worker_cpu_hours"]
    replay=resources["local_verification"]["elapsed_seconds"]
    leaf=resources["outer_leaves"]
    if resources["logical_shards"]!=2 or any(m["workers"]!=32 for m in machines+assistants) or leaf<=0:
        raise ValueError("unexpected production configuration")
    audited=sum(x["count"] is not None for x in resources.get("frontier_sample",[]))
    memory=[int(m["host"]["memory.peak"])/2**30 for m in machines]
    models={m["host"]["cpu_model"] for m in machines}
    platform=" AMD EPYC 7713" if models=={"AMD EPYC 7713 64-Core Processor"} else ""
    if len(machines)==2:
        hardware=(f"two Runpod{platform} CPU instances, each with 32 virtual CPUs and 64 GB of RAM. "
                  f"The container memory peaks were {memory[0]:.2f} and {memory[1]:.2f} GiB. ")
        scope=("The times include compilation, order construction, presolving, basis selection and leaf counting. "
               "Provisioning, package installation and local verification are excluded.")
    else:
        transfers=[m["carried_values"] for m in machines if m.get("carried_values")]
        peaks=", ".join(f"{v:.2f}" for v in memory)
        moved=(f"One shard moved to a third host after {transfers[0]:,} completed leaf positions. "
               if len(transfers)==1 else
               "The two shards moved to new hosts after "+ " and ".join(f"{n:,}" for n in transfers)+
               " completed positions, respectively. ")
        hardware=("two logical shards with 32 CPU workers each. The initial instances provided 32 virtual CPUs "
                  "and 64 GB of RAM each. "+moved+
                  f"The container memory peaks were {peaks} GiB in the order listed in the supplement. "
                  "All enumeration used host CPUs. ")
        scope=("Completed phases report process and child CPU time from compilation through counting. At each "
               "transfer the outgoing phase reports the container CPU counter at suspension, including setup "
               "and timing tests. The subsequent local replay is excluded.")
    if assistants:
        total_assisted=sum(x["received"] for x in assistants)
        hardware+=(f"A further {len(assistants)} hosts with 32 CPU workers each evaluated {total_assisted:,} "
                   f"leaf positions from the final roots, bringing peak concurrency to {32*(len(assistants)+1)} CPU workers. "
                   "Their input masks and outputs were checked individually. ")
    lines=[
        r"\paragraph{Resources and outcome.}",
        (f"The second computation began on {started} and used "+hardware+
         f"The elapsed time from the start of the first shard to completion of the last was {wall:.3f} hours. "
         f"The recorded total was {cpu:.3f} CPU hours. "+scope+
         f" The local partition audit, frontier sample, exact reconstruction and pointwise comparison took {replay:.1f} seconds."),
        (f"The checked C++ counter evaluated {leaf:,} outer leaf occurrences. "
         "Reconstruction from these records gave both integers in Theorem~" + r"\ref{thm:main}" +
         r" and reproduced all 1,474 entries of both \(\nu\) and \(D\) under an explicitly checked order "
         "isomorphism. The two computations share the separator recurrence and its C++ implementation. "
         "The input labelling, equations and numerical counts of the second computation were generated anew."
         + (f" Independent frontier counts also agreed at one leaf in each of {audited} large roots of the second computation." if audited else ""))]
    tex=root/"paper/games-by-day-four.tex"
    source=tex.read_text(encoding="utf8")
    source=source.replace("A second counter checks selected summands of every decomposed instance.",
                          "A separate computation starting from a published table of canonical forms reproduces the two totals and all pointwise counts. A frontier algorithm checks selected summands.")
    firstmark="% BEGIN INDEPENDENT RESOURCE REPORT"
    lastmark="% END INDEPENDENT RESOURCE REPORT"
    a,b=source.split(firstmark)
    _,z=b.split(lastmark)
    tex.write_text(a+firstmark+"\n"+"\n".join(lines)+"\n"+lastmark+z,encoding="utf8")
    result=read(dest/"results.json.gz")
    for progress in dest.glob("shard-*/progress.json"):
        progress.replace(root/".edition/independent"/(progress.parent.name+"-progress.json"))
    with tempfile.TemporaryDirectory(prefix="day4-paper-") as scratch:
        tmp=Path(scratch)
        for _ in range(2):
            subprocess.run(["pdflatex","-halt-on-error","-interaction=nonstopmode",f"-output-directory={tmp}",str(tex)],
                           cwd=root,check=True,stdout=subprocess.DEVNULL,creationflags=NO_WINDOW)
        log=(tmp/"games-by-day-four.log").read_text(encoding="latin1")
        if "undefined references" in log or re.search(r"Overfull \\[hv]box",log):
            raise RuntimeError("paper layout or references require review")
        pdf=tmp/"games-by-day-four.pdf"
        text=subprocess.check_output(["pdftotext","-layout",str(pdf),"-"],creationflags=NO_WINDOW).decode("utf8")
        compact="".join(text.split())
        if any(x not in compact for x in (result["g4"],result["a_G3"],f"{cpu:.3f}",f"{wall:.3f}")) or text.count("Masiyuan Niu")!=1:
            raise ValueError("final PDF content")
        shutil.copyfile(pdf,root/"paper/games-by-day-four.pdf")
    # These paths constitute this release. Process-specific credentials and build
    # scratch are outside every staged directory.
    files=["README.md","paper/games-by-day-four.tex","paper/games-by-day-four.pdf",
           "evidence/README.md","evidence/independent","programs/README.md","programs/independent",
           "programs/reproduce.py","programs/compute/restart_exact/export_ideal_bag_input.py",
           "programs/compute/restart_exact/ideal_bag_dp.cpp"]
    def git(*args,**kwargs):
        return subprocess.run(["git",*args],cwd=root,check=True,creationflags=NO_WINDOW,**kwargs)
    git("add","--",*files)
    git("diff","--cached","--check")
    if subprocess.run(["git","diff","--cached","--quiet"],cwd=root,creationflags=NO_WINDOW).returncode==1:
        git("commit","--only","-m","Reproduce the day-four enumeration from published canonical forms","--",*files)
    git("push","origin","HEAD:main")
    local=git("rev-parse","HEAD",capture_output=True,text=True).stdout.strip()
    remote=git("ls-remote","origin","refs/heads/main",capture_output=True,text=True).stdout.split()[0]
    if local!=remote: raise RuntimeError("remote head mismatch")
    (root/".edition/independent/published.json").write_text(json.dumps({"commit":local,"wall_hours":wall,"cpu_hours":cpu}))
    print("Published",local,flush=True)
