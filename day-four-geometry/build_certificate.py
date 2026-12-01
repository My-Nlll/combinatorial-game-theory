"""Regenerate the two families of chain partitions with the GNU C++17 matcher."""
import gzip
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from verify import HERE, SHARED, Order, orbit_order


def partitions(binary, down, scopes):
    n = len(down)
    rows = [f"{n} {len(scopes)} 1"]
    rows.extend(format(mask, f"0{n}b") for family in (down, scopes) for mask in family)
    output = subprocess.check_output([str(binary)], input="\n".join(rows)+"\n", text=True)
    result = []
    for row in output.splitlines():
        size, *entries = row.split()
        chains = [list(map(int, entry.split(","))) for entry in entries]
        if len(chains) != int(size):
            raise ValueError("incomplete chain partition")
        result.append(chains)
    return result


if __name__ == "__main__":
    order = Order()
    _, _, orbit_down, scopes = orbit_order(order)
    with TemporaryDirectory() as directory:
        binary = Path(directory) / ("width.exe" if os.name == "nt" else "width")
        subprocess.run([os.environ.get("CXX","g++"), "-O3", "-std=c++17",
                        str(SHARED / "geometry_width.cpp"), "-o", str(binary)], check=True)
        data = dict(principal_ideals=partitions(binary, order.down, order.down),
                    orbit_scopes=partitions(binary, orbit_down, scopes))
    packed = json.dumps(data, separators=(",",":")).encode()
    (HERE / "chain-partitions.json.gz").write_bytes(gzip.compress(packed, compresslevel=6, mtime=0))
