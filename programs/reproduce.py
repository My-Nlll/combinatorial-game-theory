"""Entry point for the exact enumeration and its electronic supplement."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys

PROGRAMS = Path(__file__).resolve().parent
ROOT = PROGRAMS.parent
MODULES = {
    "verify": "verify_publication",
    "audit": "audit_leaves",
    "recount": "recount_inputs",
    "leaf": "verify_leaf_totals",
    "small": "small_posets",
}


def prepare(destination):
    destination = destination.resolve()
    if destination.exists() and (not destination.is_dir() or any(destination.iterdir())):
        raise ValueError("choose an empty working directory")
    if any(destination.is_relative_to(ROOT / part) for part in ("evidence", "programs", "paper", "trash")):
        raise ValueError("choose a separate working directory")
    ignore = shutil.ignore_patterns("__pycache__", "*.pyc")
    shutil.copytree(PROGRAMS / "compute", destination / "compute", ignore=ignore)
    (destination / "evidence").mkdir()
    for item in (ROOT / "evidence").iterdir():
        if item.name == "independent":
            continue
        if item.name == "data":
            shutil.copytree(item, destination / "data")
        elif item.is_dir():
            shutil.copytree(item, destination / "evidence" / item.name)
        else:
            shutil.copy2(item, destination / "evidence" / item.name)
    shutil.copy2(PROGRAMS / "compute/restart_exact/run.sh", destination / "run.sh")
    print(destination)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("command", choices=[*MODULES, "prepare"])
    action, remainder = cli.parse_known_args()
    if action.command == "prepare":
        sub = argparse.ArgumentParser(prog=f"{cli.prog} prepare")
        sub.add_argument("directory", type=Path)
        prepare(sub.parse_args(remainder).directory)
        return
    env = os.environ.copy()
    env["PYTHONPATH"] = str(PROGRAMS) + os.pathsep + env.get("PYTHONPATH", "")
    # Preserve the caller's current directory for relative inputs and reports.
    cmd = [sys.executable, "-B", "-m", "compute.restart_exact." + MODULES[action.command], *remainder]
    raise SystemExit(subprocess.run(cmd, env=env).returncode)


if __name__ == "__main__":
    main()
