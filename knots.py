"""Use the native scan path on four short breaks in the original holdout crops."""

import argparse
import csv
from pathlib import Path

import numpy as np
from benchmark import ROOT
from grid import dense
from stitch import stitch
from surface import inventory, propose, require

SHAPES = [
    [(3, 2), (3, 3), (3, 4), (3, 5)],
    [(2, 3), (3, 3), (4, 3), (4, 4), (4, 5)],
    [(2, 2), (3, 3), (4, 4), (5, 5)],
    [(2, 4), (3, 3), (3, 4), (3, 5), (4, 4), (5, 4)],
]


BLOCKS = [
    [(y, x) for y in range(2, 2 + h) for x in range(2, 2 + w)]
    for h, w in [(3, 3), (4, 3), (3, 4), (4, 4)]
]


def run(path, cache, mode):
    shapes = BLOCKS if mode.startswith("blocks") else SHAPES
    data = np.load(ROOT / "study/test13.npz")
    with path.open("x", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow("case id shape method sample n sse gt2 gt4 peak".split())
        for i, x in enumerate(data["crops"]):
            native = x[::10, ::10].copy()
            for y, col in shapes[i % len(shapes)]:
                native[y, col] = -1
            [(k, roi, q)] = list(inventory(native, 10))
            rows, cols = roi
            ref = x[
                rows.start * 10 : (rows.stop - 1) * 10 + 1,
                cols.start * 10 : (cols.stop - 1) * 10 + 1,
            ]
            mask = q[..., 0] < 0
            with np.load(cache / f"ct13_{i}.npz") as a:
                methods = propose(q, a["vol"], a["origin"], 10)
                if mode.endswith("_unrestricted"):
                    methods["PlyStitch"] = stitch(
                        q, mask, a["vol"], a["origin"], 10, guard=False
                    )
            for name in ("RimFit", "v0.1", "PlyStitch"):
                z = methods[name]
                require(np.array_equal(q[~mask], z[~mask]), "Boundary changed")
                for label, y, step in [
                    ("knots", z, 10),
                    ("merged", dense(z[::10, ::10], 10), 1),
                ]:
                    err = np.linalg.norm(
                        (y - ref)[::step, ::step][mask[::step, ::step]].astype(float),
                        axis=1,
                    )
                    w.writerow(
                        [
                            i,
                            data["ids"][i],
                            i % 4,
                            name,
                            label,
                            len(err),
                            err @ err,
                            (err > 2).sum(),
                            (err > 4).sum(),
                            err.max(),
                        ]
                    )


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "mode", choices=["knots", "knots_unrestricted", "blocks", "blocks_unrestricted"]
    )
    ap.add_argument("--cache", type=Path, default=Path("cache"))
    ap.add_argument("--output", type=Path)
    args = ap.parse_args()
    if args.output:
        run(args.output, args.cache, args.mode)
    with (args.output or ROOT / "study" / (args.mode + ".csv")).open() as f:
        data = list(csv.DictReader(f))
    for grid in ("knots", "merged"):
        for method in ("RimFit", "v0.1", "PlyStitch"):
            rows = [r for r in data if r["sample"] == grid and r["method"] == method]
            require(len(rows) == 40, "Missing crop")
            n, s, a, b = [
                sum(float(r[k]) for r in rows) for k in ("n", "sse", "gt2", "gt4")
            ]
            print(grid, method, int(n), round((s / n) ** 0.5, 5), int(a), int(b))
