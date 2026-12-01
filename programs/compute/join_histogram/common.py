"""Read the 44-bit ideal coordinates in the production vertex order."""
import csv
from pathlib import Path
from compute.common import N, STORAGE, read_json

ORDER = STORAGE / "inputs/g3_order.bin"
COORDINATES = STORAGE / "inputs/g3_rank_coordinates.csv"
COORDINATE_ISOMORPHISM = STORAGE / "coordinate-permutation.json"


def load_source_coordinates(path: Path = COORDINATES) -> tuple[list[int], list[int]]:
    ranks: list[int] = []
    masks: list[int] = []
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        for expected, row in enumerate(csv.DictReader(stream)):
            if int(row["index"]) != expected:
                raise ValueError("rank-coordinate indices are not canonical")
            ranks.append(int(row["ambient_rank"]))
            masks.append(int(row["ideal_mask_hex"], 16))
    if len(ranks) != N or len(set(masks)) != N:
        raise ValueError("rank-coordinate row count mismatch")
    if any(rank != mask.bit_count() for rank, mask in zip(ranks, masks)):
        raise ValueError("rank-coordinate bit counts disagree")
    return ranks, masks


def source_to_target() -> list[int]:
    diagnostic = read_json(COORDINATE_ISOMORPHISM)
    if diagnostic.get("status") != "PASS_STRUCTURAL_DIAGNOSTIC":
        raise ValueError("coordinate/order isomorphism is not passing")
    mapping = [int(value) for value in diagnostic["source_to_target"]]
    if len(mapping) != N or sorted(mapping) != list(range(N)):
        raise ValueError("coordinate/order isomorphism is not a permutation")
    return mapping


def target_order_values(source_values: list[int]) -> list[int]:
    if len(source_values) != N:
        raise ValueError("source-coordinate vector length mismatch")
    result = [-1] * N
    for source, target in enumerate(source_to_target()):
        result[target] = int(source_values[source])
    return result


def load_ideal_masks(path: Path = COORDINATES) -> list[int]:
    _, masks = load_source_coordinates(path)
    return target_order_values(masks)
