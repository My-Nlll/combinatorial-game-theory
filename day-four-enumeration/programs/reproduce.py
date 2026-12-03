"""Replay the published enumeration or check the two native counters."""
import argparse
from pathlib import Path
import sys


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("command", choices=("verify", "audit", "small"))
    args = cli.parse_args()
    if args.command == "small":
        from compute.restart_exact.small_posets import main as check_small_posets
        check_small_posets()
        return

    sys.path.insert(0, str(Path(__file__).resolve().parent / "independent"))
    from compare import PUBLISHED, compare_table
    from merge import merge

    run = PUBLISHED.parent
    table, report = merge([run / "shard-0", run / "shard-1"], regenerate=args.command == "audit")
    result = compare_table(table)
    print(f"Verified {report['outer_leaves']:,} leaf occurrences and both tables "
          f"at {result['matched_vertices']:,} vertices.")
    print(f"g4 = {table['g4']}\na(G3) = {table['a_G3']}")


if __name__ == "__main__":
    main()
