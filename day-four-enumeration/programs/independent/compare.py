"""Compare a fresh enumeration with the published replication in its canonical labelling."""
from pathlib import Path
import sys

from evaluate import read

PUBLISHED = Path(__file__).resolve().parents[2] / "evidence/independent/run/results.json.gz"


def compare_table(table):
    published = read(PUBLISHED)
    if table["coordinates"] != published["coordinates"]:
        raise ValueError("published coordinate order differs")
    for key in ("g4", "a_G3", "D", "join_masses"):
        if table[key] != published[key]:
            raise ArithmeticError(f"{key} differs from the published enumeration")
    return {"global_integers": 2, "matched_vertices": len(published["coordinates"]),
            "pointwise_columns": ["D", "join_masses"]}


def compare(path):
    if path.resolve() == PUBLISHED:
        from merge import merge
        run = PUBLISHED.parent
        table, _ = merge([run / "shard-0", run / "shard-1"], regenerate=False)
    else:
        table = read(path)
    return compare_table(table)


if __name__ == "__main__":
    print(compare(Path(sys.argv[1])))
