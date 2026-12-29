"""Simulate a coarse-grid merge, including the loss of detail between observed knots."""

import csv
import sys
from pathlib import Path

import numpy as np
from benchmark import ROOT, coordinate_box, metrics
from ct import read_box
from grid import dense
from repair import align, plate
from stitch import previous, stitch


def simulate(cache, out):
    cache.mkdir(exist_ok=True, parents=True)
    with out.open("x", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow("case id method sample n sse gt2 gt4 peak reversed".split())
        for i in range(12):
            d = np.load(ROOT / "study" / f"outline{i}.npz")
            x, m = d["x"], d["m"]
            native = x[::10, ::10].copy()
            native[m[::10, ::10]] = -1
            p = dense(native, 10)
            assert np.array_equal(p[..., 0] < 0, m)
            path = cache / f"ctoutline{i}.npz"
            if not path.exists():
                v, o = read_box(str(d["scan"]), x[~m])
                np.savez(path, vol=v, origin=o)
            t = coordinate_box(x, m, np.load(path))
            for method, q in [
                ("v0.1", previous(p, m, *t)),
                ("PlyStitch", stitch(p, m, *t, step=10)),
                ("RimFit", align(plate(p, m), m, *t).astype("f4")),
            ]:
                assert np.array_equal(q[~m], p[~m])
                for label, y, step in [
                    ("knots", q, 10),
                    ("dense", q, 1),
                    ("merged", dense(q[::10, ::10], 10), 1),
                ]:
                    # Observed dense sites on the input are bilinear, not the original dense truth.
                    # Compare only withheld locations. Keep the true context for reference normals.
                    ref = x.copy()
                    ref[~m] = y[~m]
                    sl = np.s_[::step, ::step]
                    w.writerow(
                        [
                            i,
                            str(d["name"]),
                            method,
                            label,
                            *metrics(ref[sl], m[sl], y[sl]),
                        ]
                    )
                f.flush()


def report(path):
    rows = list(csv.DictReader(path.open()))
    for label in ["knots", "dense", "merged"]:
        for method in ["RimFit", "v0.1", "PlyStitch"]:
            d = [r for r in rows if r["sample"] == label and r["method"] == method]
            n, s, a, b = [
                sum(float(t[k]) for t in d) for k in ["n", "sse", "gt2", "gt4"]
            ]
            print(
                label, method, len(d), int(n), round((s / n) ** 0.5, 6), int(a), int(b)
            )


if __name__ == "__main__":
    if len(sys.argv) > 1:
        out = Path(sys.argv[1])
        simulate(Path(sys.argv[2]) if len(sys.argv) > 2 else Path("cache"), out)
    else:
        out = ROOT / "study/coarse.csv"
    report(out)
