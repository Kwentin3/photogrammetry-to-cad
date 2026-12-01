"""Export trusted native NerVE PWL output without fitting or repairing it.

The JSON transform is captured from the exact model input using the author
RawPCDataset.pc_normalize contract: center and scale_half_max_extent, factor=.9.
Coordinates return to the existing scene; topology is preserved verbatim.
"""
import argparse
import json
import pickle
from pathlib import Path

import numpy as np


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pwl", type=Path)
    parser.add_argument("transform", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    transform = json.loads(args.transform.read_text(encoding="utf-8-sig"))
    with args.pwl.open("rb") as stream:
        raw = pickle.load(stream)
    normalized = np.asarray(raw["points"], dtype=float).reshape(-1, 3)
    edges = np.asarray(raw["edges"], dtype=int).reshape(-1, 2)
    center = np.asarray(transform["center"], dtype=float)
    scale = float(transform["scale_half_max_extent"])
    factor = float(transform["native_factor"])
    if center.shape != (3,) or not np.isfinite([scale, factor]).all() or scale <= 0 or factor != 0.9:
        raise ValueError("Invalid recorded native transform")
    if not np.isfinite(normalized).all() or not np.isfinite(center).all():
        raise ValueError("Nonfinite native points/transform")
    if edges.size and (edges.min() < 0 or edges.max() >= len(normalized)):
        raise ValueError("Native edge index outside point table")
    points = normalized * (scale / factor) + center
    degree = np.bincount(edges.ravel(), minlength=len(points))
    record = {
        "source": str(args.pwl),
        "frame": "scene; physical scale unknown",
        "transform": transform,
        "points": points.tolist(),
        "edges": edges.tolist(),
        "statistics": {
            "vertices": len(points),
            "finite_edges": len(edges),
            "isolated_vertices": int((degree == 0).sum()),
            "open_endpoints": int((degree == 1).sum()),
            "junctions_degree_gt_2": int((degree > 2).sum()),
            "self_edges": int((edges[:, 0] == edges[:, 1]).sum()),
        },
        "operations": "Exact inverse similarity and serialization only; no fitting, pruning, closure, snapping, or hidden surfaces",
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.with_suffix(".json").write_text(
        json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    with args.output.with_suffix(".obj").open("w", encoding="utf-8") as stream:
        stream.write("# Native NerVE finite edges, scene frame, scale unknown\n")
        for point in points:
            stream.write("v " + " ".join(format(x, ".17g") for x in point) + "\n")
        for edge in edges:
            stream.write(f"l {edge[0] + 1} {edge[1] + 1}\n")
    print(json.dumps(record["statistics"]))


if __name__ == "__main__":
    main()
