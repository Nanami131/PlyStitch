"""Paired evaluation on withheld XYZ. Fetch real CT only for methods that use it."""

import argparse
import csv
from pathlib import Path

import numpy as np
from bench import gap, load
from repair import align, plate
from stitch import previous, stitch

ROOT = Path(__file__).resolve().parent
ARCHIVE = [0, 4, 10, 15, 7]
NEW = [13]
METHODS = ["main", "Koiter", "RimFit", "Koiter+RimFit", "v0.1", "PlyStitch"]
FIELDS = "shard case id method n sse gt2 gt4 peak reversed".split()


def normal(p):
    a, b = np.gradient(p, axis=(0, 1))
    n = np.cross(a, b)
    return n / np.maximum(1e-10, np.linalg.norm(n, axis=-1, keepdims=True))


def metrics(ref, m, y):
    y = y.astype(np.float32)
    assert np.isfinite(y).all() and (y >= 0).all() and np.array_equal(ref[~m], y[~m])
    e = np.linalg.norm((y[m] - ref[m]).astype(float), axis=1)
    rev = ((normal(ref)[m] * normal(y)[m]).sum(1) < 0).sum()
    return [len(e), e @ e, (e > 2).sum(), (e > 4).sum(), e.max(), rev]


def coordinate_box(p, m, ct):
    assert np.array_equal(ct["origin"], p[~m].min(0)[::-1].astype(int) - 6)
    assert np.array_equal(
        ct["origin"] + ct["vol"].shape, p[~m].max(0)[::-1].astype(int) + 7
    )
    return ct["vol"], ct["origin"]


def solve_external(name, p):
    tag = {"main": "original", "Koiter": "koiter"}[name]
    f = load(ROOT / (tag + ".so"), tag)
    y = p.copy(order="C")
    n = f(y.ctypes.data, *y.shape[:2])
    if n != (p[..., 0] == -1).sum():
        raise ValueError(f"{name} declined the gap")
    return y


def run(args):
    from ct import fetch

    args.cache.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", newline="") as handle:
        w = csv.writer(handle)
        w.writerow(FIELDS)
        for sh in args.shards:
            data = np.load(ROOT / "study" / f"test{sh}.npz")
            for i, x in enumerate(data["crops"]):
                if args.cases and i not in args.cases:
                    continue
                p = x.copy()
                m = gap(i % 4)
                p[m] = -1
                ctfile = args.cache / f"ct{sh}_{i}.npz"
                t = ()
                if any(
                    s in args.methods for s in ("RimFit", "Koiter+RimFit", "v0.1")
                ) or ("PlyStitch" in args.methods):
                    if not ctfile.exists():
                        fetch(data, i, ctfile)
                    with np.load(ctfile) as ct:
                        t = coordinate_box(p, m, ct)
                ko = None
                for name in args.methods:
                    if name == "main":
                        y = solve_external(name, p)
                    elif name == "RimFit":
                        y = align(plate(p, m), m, *t)
                    elif name == "PlyStitch":
                        y = stitch(p, m, *t)
                    elif name == "v0.1":
                        y = previous(p, m, *t)
                    else:
                        if ko is None:
                            ko = solve_external("Koiter", p)
                        y = ko if name == "Koiter" else align(ko.astype(float), m, *t)
                    w.writerow([sh, i, data["ids"][i], name, *metrics(x, m, y)])
                    handle.flush()


def report(rows):
    rows = list(rows)
    for label, shards in [("Original", ARCHIVE), ("Holdout", NEW)]:
        data = {}
        for r in rows:
            if int(r["shard"]) not in shards:
                continue
            key = (int(r["shard"]), int(r["case"]))
            d = data.setdefault(r["method"], {})
            assert key not in d
            d[key] = r
        if not data:
            continue
        ref = data.get("PlyStitch")
        print(label)
        for method in METHODS:
            if method not in data:
                continue
            d = data[method]
            if ref:
                assert ref.keys() == d.keys()
                assert all(
                    d[i]["id"] == ref[i]["id"] and d[i]["n"] == ref[i]["n"] for i in d
                )
            n, s, a, b, r = [
                sum(float(row[k]) for row in d.values())
                for k in ["n", "sse", "gt2", "gt4", "reversed"]
            ]
            wins = (
                sum(float(ref[i]["sse"]) < float(d[i]["sse"]) for i in d)
                if ref and d != ref
                else "-"
            )
            print(
                method,
                len(d),
                int(n),
                round((s / n) ** 0.5, 6),
                int(a),
                int(b),
                round(max(float(row["peak"]) for row in d.values()), 3),
                int(r),
                wins,
            )


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--output", type=Path)
    ap.add_argument("--cache", type=Path, default=Path("cache"))
    ap.add_argument("--cases", type=int, nargs="+")
    ap.add_argument("--shards", type=int, nargs="+", default=ARCHIVE + NEW)
    ap.add_argument("--methods", nargs="+", choices=METHODS, default=["PlyStitch"])
    args = ap.parse_args()
    if args.output:
        run(args)
    with (args.output or ROOT / "study" / "paired.csv").open() as f:
        report(csv.DictReader(f))
