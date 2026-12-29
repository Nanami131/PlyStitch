"""Test full-size gap outlines on distinct, intact ATLAS crops."""

import argparse
import csv
from pathlib import Path

import numpy as np
from benchmark import METHODS, ROOT, coordinate_box, metrics, solve_external
from ct import read_box
from repair import align, plate
from stitch import previous, stitch


def test(folder, output, methods, solver=solve_external):
    folder.mkdir(exist_ok=True, parents=True)
    with output.open("x", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow("case id segment hole method n sse gt2 gt4 peak reversed".split())
        for i in range(12):
            key = "outline" + str(i)
            d = np.load(ROOT / "study" / (key + ".npz"))
            x, m = d["x"], d["m"]
            p = x.copy()
            p[m] = -1
            path = folder / ("ct" + key + ".npz")
            if not path.exists():
                v, o = read_box(str(d["scan"]), p[~m])
                np.savez(path, vol=v, origin=o)
            t = coordinate_box(p, m, np.load(path))
            ko = None
            for name in methods:
                if name == "main":
                    y = solver(name, p)
                elif name == "PlyStitch":
                    y = stitch(p, m, *t)
                elif name == "v0.1":
                    y = previous(p, m, *t)
                elif name == "RimFit":
                    y = align(plate(p, m), m, *t)
                else:
                    if ko is None:
                        ko = solver("Koiter", p)
                    y = ko if name == "Koiter" else align(ko.astype(float), m, *t)
                w.writerow(
                    [
                        i,
                        str(d["name"]),
                        str(d["sid"]),
                        int(d["k"]),
                        name,
                        *metrics(x, m, y),
                    ]
                )
                f.flush()


def summary(path):
    rows = list(csv.DictReader(path.open()))
    for name in METHODS:
        d = [r for r in rows if r["method"] == name]
        if not d:
            continue
        n, s, q, a, r = [
            sum(float(t[k]) for t in d) for k in ["n", "sse", "gt2", "gt4", "reversed"]
        ]
        print(name, len(d), int(n), round((s / n) ** 0.5, 6), int(q), int(a), int(r))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cache", type=Path, default=Path("cache"))
    p.add_argument("--output", type=Path)
    p.add_argument("--methods", choices=METHODS, nargs="+", default=["PlyStitch"])
    a = p.parse_args()
    if a.output:
        test(a.cache, a.output, a.methods)
    summary(a.output or ROOT / "study" / "stress.csv")
