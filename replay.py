"""Verify the reported scores from XYZ and CT. No compiler or network required."""

import argparse
import csv
from collections import defaultdict
from pathlib import Path

import numpy as np
from benchmark import ROOT, align, coordinate_box, metrics, plate
from freeze import tasks
from stitch import geometry, previous, stitch


def index():
    records = {}
    for name in ["paired", "stress"]:
        with (ROOT / "study" / f"{name}.csv").open() as f:
            for r in csv.DictReader(f):
                key = (
                    r["shard"] + "_" + r["case"]
                    if name == "paired"
                    else "outline" + r["case"]
                )
                records[key, r["method"]] = r
    return records


def run(args):
    records = index()
    sums = defaultdict(lambda: np.zeros(4))
    num = 0
    with np.load(args.cpp) as cpp:
        for key, x, m in tasks():
            ct = ROOT / "study" / f"ct{key}.npz"
            if args.all:
                ct = args.cache / ct.name
            elif not ct.exists():
                continue
            if not ct.exists():
                raise FileNotFoundError(f"Extract CT-replay.zip first. Missing {ct}")
            with np.load(ct) as d:
                t = coordinate_box(x, m, d)
            p = x.copy()
            p[m] = -1
            y = {}
            for name in ["main", "Koiter"]:
                y[name] = p.copy()
                y[name][m] = cpp[name + key]
            y["RimFit"] = align(plate(p, m), m, *t)
            y["Koiter+RimFit"] = align(y["Koiter"].astype(float), m, *t)
            y["v0.1"] = previous(p, m, *t)
            y["PlyStitch"] = stitch(p, m, *t, prior=y["v0.1"])
            y["Bend"] = geometry(p, m)
            block = (
                "outlines"
                if key.startswith("outline")
                else "holdout" if key.startswith("13_") else "original"
            )
            for name, q in y.items():
                n, s, a, b, peak, rev = metrics(x, m, q)
                if name != "Bend":
                    row = records[key, name]
                    ref = [
                        float(row[k])
                        for k in ["n", "sse", "gt2", "gt4", "peak", "reversed"]
                    ]
                    if not np.allclose(
                        [n, s, a, b, peak, rev], ref, atol=1e-5, rtol=1e-6
                    ):
                        raise ValueError(
                            f"{key} {name} disagrees with table. Expected {ref}, got {[n, s, a, b, peak, rev]}"
                        )
                sums[block, name] += np.array([n, s, a, b])
            num += 1
            if num % 20 == 0:
                print("Checked", num, flush=True)
    if num != (252 if args.all else 11):
        raise ValueError(f"Unexpected case count {num}")
    print(
        num,
        "cases. All six reported methods matched. Bend is an extra geometry-only ablation.",
    )
    print("set          method          nodes    RMSE   >2    >4")
    for (label, name), (n, s, a, b) in sums.items():
        print(
            f"{label:12} {name:15} {int(n):6} {(s / n) ** 0.5:7.4f} {int(a):5} {int(b):5}"
        )


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--cache", type=Path, default=Path("cache"))
    ap.add_argument("--cpp", type=Path, default=ROOT / "study/cpp.npz")
    run(ap.parse_args())
