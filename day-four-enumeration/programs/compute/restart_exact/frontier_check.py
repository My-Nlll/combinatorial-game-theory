"""Compile the native audit counters and check sampled leaves by frontier DP."""
import os
from pathlib import Path
import re
import subprocess
import time

from independent.order import bits as iter_bits

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def build(source: str, provided: Path | None, folder: Path, flags=()) -> Path:
    if provided is not None:
        return provided.resolve(strict=True)
    binary = folder / (source + (".exe" if os.name == "nt" else ""))
    subprocess.run([os.environ.get("CXX", "g++"), "-O3", "-march=native", "-std=c++17", *flags,
                    str(Path(__file__).with_name(source + ".cpp")), "-o", str(binary)], check=True, creationflags=NO_WINDOW)
    return binary


def positive_decimal(text):
    if not isinstance(text, str) or re.fullmatch(r"[1-9][0-9]*", text) is None:
        raise ValueError(f"invalid positive decimal answer {text!r}")
    return int(text)


def frontier_input(mask, coords, down):
    vertices=sorted(iter_bits(mask), key=lambda v:(coords[v].bit_count(),coords[v]))
    local={v:i for i,v in enumerate(vertices)}
    # Recompute the transitive reduction on the actual residual. A globally
    # adjacent pair is sufficient only when the residual is order-convex.
    lines=[]
    reverse=vertices[::-1]
    for j in vertices:
        lower=(down[j]&mask) ^ (1<<j)
        for i in reverse:
            if lower & (1<<i):
                lines.append(f"{local[i]} {local[j]}\n")
                lower &= ~down[i]
                if not lower:
                    break
    return (f"0 {len(vertices)} {len(lines)}\n" +
            " ".join(str(coords[v]) for v in vertices) + "\n" + "".join(lines))


def exact_sample(mask, program, args, coords, down, up):
    """Use canonical frontier; if its table overflows, condition on one ideal bit."""
    expires = time.monotonic()+args.seconds
    calls = 0
    maximum = 0
    todo = [mask]
    total = 0
    while todo:
        part = todo.pop()
        if part==0:
            total+=1
            continue
        remaining = expires-time.monotonic()
        if remaining<=0 or calls>=args.max_calls:
            return None,calls,maximum
        calls+=1
        try:
            result=subprocess.run([str(program),str(args.states)], input=frontier_input(part,coords,down),
                                  capture_output=True,text=True,timeout=max(0.01,remaining),check=True,creationflags=NO_WINDOW)
        except subprocess.TimeoutExpired:
            return None,calls,maximum
        fields=dict(t.split("=",1) for t in result.stdout.split() if "=" in t)
        if int(fields["n"])!=part.bit_count() or fields["v"]!="0":
            raise ValueError("independent solver returned the wrong instance")
        maximum=max(maximum,int(fields["peak"]))
        if fields["ans"]!="OPEN":
            total+=positive_decimal(fields["ans"])
            continue
        def score(v):
            above=(part&up[v]).bit_count()
            below=(part&down[v]).bit_count()
            return min(above,below), above+below, -v
        pivot=max(iter_bits(part),key=score)
        # Ideals split disjointly on pivot membership. Both residuals count
        # independently even if their masks coincide.
        children=[part&~down[pivot],part&~up[pivot]]
        todo.extend(sorted(children,key=int.bit_count))
    return total,calls,maximum
