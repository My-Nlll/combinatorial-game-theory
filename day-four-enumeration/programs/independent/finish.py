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
from run import NO_WINDOW


def elapsed_time_tex(hours):
    minutes, seconds = divmod(round(hours * 3600), 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours}~h {minutes}~min {seconds}~s"


def resource_summary(resources, cloud_receipt=None):
    machines = resources["machines"] + resources.get("auxiliary_machines", [])
    events = []
    models = []
    for machine in machines:
        workers = machine["workers"]
        events.extend([(datetime.fromisoformat(machine["start_utc"]), workers),
                       (datetime.fromisoformat(machine["end_utc"]), -workers)])
        model = re.sub(r" \d+-Core Processor$", "", machine["host"]["cpu_model"])
        if model not in models:
            models.append(model)
    events.sort()
    active = peak = 0
    for _, change in events:
        active += change
        peak = max(peak, active)
    wall = (events[-1][0] - events[0][0]).total_seconds() / 3600
    cpu = resources["worker_cpu_hours"]
    prefix = "AMD EPYC " if all(model.startswith("AMD EPYC ") for model in models) else ""
    names = [model.removeprefix(prefix) for model in models]
    if len(names) > 1:
        names[-2:] = [" and ".join(names[-2:])]
    processors = prefix + ", ".join(names)
    main_workers = resources["logical_shards"] * resources["machines"][0]["workers"]
    initial = f"{main_workers} CPU workers"
    if cloud_receipt:
        initial_placements = {}
        for host in cloud_receipt.get("superseded", []) + cloud_receipt["shards"]:
            placement = host.get("placement") or {}
            hardware = placement.get("cpu") or placement.get("gpu") or {}
            initial_placements.setdefault(host["shard"], hardware.get("vcpuCount"))
        sizes = list(initial_placements.values())
        if len(sizes) == resources["logical_shards"] and all(sizes):
            initial = f"{sum(sizes)} vCPUs across {len(sizes)} instances"
            if len(sizes) == 2 and sizes[0] == sizes[1]:
                initial = f"two {sizes[0]}-vCPU instances ({sum(sizes)} vCPUs in total)"
    allocation = f"The full replication started on {initial}"
    if peak > main_workers:
        allocation += f" and peaked at {peak} concurrent CPU workers"
    return (f"{allocation}. Wall-clock time was {elapsed_time_tex(wall)} on {processors} processors.",
            wall, cpu)


def finish(dest):
    root=Path(__file__).resolve().parents[2]
    receipt=read(dest/"comparison.json")
    checked = compare(dest/"results.json.gz")
    if any(receipt.get(key) != value for key, value in checked.items()):
        raise ArithmeticError("final comparison")
    resources=read(dest/"resources.json")
    if resources["logical_shards"] != 2 or resources["outer_leaves"] <= 0 or any(
        m["workers"] != 32 for m in resources["machines"] + resources.get("auxiliary_machines", [])
    ):
        raise ValueError("unexpected production configuration")
    cloud_receipt = dest/"cloud-receipt.json"
    report, wall, cpu = resource_summary(resources, read(cloud_receipt) if cloud_receipt.exists() else None)
    tex=root/"paper/games-by-day-four.tex"
    source=tex.read_text(encoding="utf8")
    firstmark="% BEGIN INDEPENDENT RESOURCE REPORT"
    lastmark="% END INDEPENDENT RESOURCE REPORT"
    a,b=source.split(firstmark)
    _,z=b.split(lastmark)
    tex.write_text(a+firstmark+"\n"+report+"\n"+lastmark+z,encoding="utf8")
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
        duration = elapsed_time_tex(wall).replace("~","").replace(" ","")
        if any(x not in compact for x in (result["g4"],result["a_G3"],duration)) or text.casefold().count("masiyuan niu")!=1:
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
