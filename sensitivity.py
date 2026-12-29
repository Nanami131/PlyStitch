"""Change the diagnostic thresholds after solving. Keep every surface fixed."""

import argparse
import csv

import numpy as np
from pathlib import Path
from fieldcheck import gaps
from grid import dense
from gallery import NATIVE, ROOT, SOURCES, natural, sample
from scipy.ndimage import distance_transform_edt


def sweep(path):
    with path.open("x", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(
            "segment hole method grid n p05 p10 p15 p20 m7_n m96 m128 m160".split()
        )
        for sid, k, _ in gaps():
            meshes, ct, _, step, _, _ = natural(sid, k)
            p = meshes["Input"]
            m = p[..., 0] < 0
            rim = (~m) & (distance_transform_edt(~m) <= 7)
            limits = np.percentile(sample(p[rim], ct), [5, 10, 15, 20])
            other = None
            if "m7" in SOURCES[sid]:
                with np.load(NATIVE / f"m7_{sid}_{k}.npz") as a:
                    other = a["vol"], a["origin"]
            for name in ("Koiter", "RimFit", "v0.1", "PlyStitch"):
                q = meshes[name]
                for grid, y in (
                    ("dense", q),
                    ("native", dense(q[::step, ::step], step)),
                ):
                    signal = sample(y[m], ct)
                    support = sample(y[m], other) if other else np.empty(0)
                    writer.writerow(
                        [
                            sid,
                            k,
                            name,
                            grid,
                            len(signal),
                            *[(signal < v).sum() for v in limits],
                            len(support),
                            *[(support >= v).sum() for v in (96, 128, 160)],
                        ]
                    )


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--output", type=Path)
    args = ap.parse_args()
    if args.output:
        sweep(args.output)
    with (args.output or ROOT / "study/sensitivity.csv").open() as f:
        data = list(csv.DictReader(f))
    print("Method   grid   below P5/P10/P15/P20 (%)   m7 at least 96/128/160 (%)")
    for method in ("Koiter", "RimFit", "v0.1", "PlyStitch"):
        for grid in ("dense", "native"):
            rows = [r for r in data if r["method"] == method and r["grid"] == grid]

            def total(name):
                return sum(int(row[name]) for row in rows)

            assert total("n") == 55162 and total("m7_n") == 29207
            print(
                method,
                grid,
                *[
                    round(
                        100 * total(k) / total("m7_n" if k.startswith("m") else "n"), 3
                    )
                    for k in ("p05", "p10", "p15", "p20", "m96", "m128", "m160")
                ],
            )
