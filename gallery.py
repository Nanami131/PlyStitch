"""Recreate the gallery and natural-gap measurements from bundled inputs."""

import argparse
import csv
import json
from pathlib import Path

import numpy as np
from benchmark import ROOT, gap, metrics, solve_external
from repair import align
from review import Book
from scipy.ndimage import distance_transform_edt, map_coordinates
from surface import box, inspect_shape, inventory, propose, read, require

DATA = ROOT / "study"
SOURCES = json.loads((ROOT / "examples/sources.json").read_text())
NATIVE = DATA / "native"
ALL = ["main", "Koiter", "RimFit", "Koiter+RimFit", "Geometry", "v0.1", "PlyStitch"]


def sample(a, t):
    v, o = t
    return map_coordinates(v, (a[:, ::-1] - o).T, order=1, output=float, mode="nearest")


def methods(key, p, t, recompute=False, step=1):
    m = p[..., 0] < 0
    allp = propose(p, *t, step)
    path = NATIVE / (key + ".npz")
    if recompute:
        main = solve_external("main", p)
        ko = solve_external("Koiter", p)
    else:
        with np.load(path) as d:
            main = d["main"]
            ko = d["koiter"]
    for name, z in [("main", main), ("Koiter", ko)]:
        require(
            z.shape == p.shape
            and np.isfinite(z).all()
            and np.min(z) >= 0
            and np.array_equal(z[~m], p[~m]),
            "Bad baseline " + name,
        )
        allp[name] = z
    allp["Koiter+RimFit"] = align(ko.astype(float), m, *t).astype("f4")
    return allp


def natural(s, k, recompute=False):
    path = ROOT / "examples" / s
    x, step = read(path / "source.tifxyz")
    roi, p = next((roi, q) for j, roi, q in inventory(x, step) if j == k)
    key = f"{s}_{k}"
    t = box(path / "ct", p, k)
    surfaces = methods(key, p, t, recompute, step)
    m = p[..., 0] < 0
    ring = (distance_transform_edt(~m) <= 7) & ~m
    low = np.percentile(sample(p[ring], t), 10)
    m7 = None
    if "m7" in SOURCES[s]:
        mc = np.load(NATIVE / f"m7_{key}.npz")
        m7 = mc["vol"], mc["origin"]
    scores = {}
    for name in ALL:
        z = surfaces[name]
        scores[name] = dict(
            dark=float(np.mean(sample(z[m], t) < low) * 100),
            m7=None if m7 is None else float(np.mean(sample(z[m], m7) >= 128) * 100),
        )
    return surfaces, t, [i.start for i in roi], step, scores, float(low)


def hidden(sh, i, recompute=False):
    d = np.load(DATA / f"test{sh}.npz")
    name = str(d["ids"][i])
    x = d["crops"][i]
    m = gap(i % 4)
    p = x.copy()
    p[m] = -1
    t = box(DATA / f"ct{sh}_{i}.npz", p, i)
    surfaces = methods(f"{sh}_{i}", p, t, recompute)
    surfaces["Reference"] = x
    scores = {}
    for n in ALL:
        count, sse, _, gt4, _, _ = metrics(x, m, surfaces[n])
        scores[n] = dict(rmse=float(np.sqrt(sse / count)), gt4=int(gt4))
    return name, surfaces, t, scores


def table(out, recompute=False):
    with open(out, "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            "segment hole row col knots nodes method rim_p10 below_p10_pct m7_ge128_pct min_edge max_edge opposing_face_pairs".split()
        )
        for s in SOURCES:
            for file in sorted((ROOT / "examples" / s / "ct").glob("*.npz")):
                k = int(file.stem)
                surfaces, t, rc, step, scores, lo = natural(s, k, recompute)
                m = surfaces["Input"][..., 0] < 0
                for method in ALL:
                    z = surfaces[method]
                    e = inspect_shape(z, m)
                    w.writerow(
                        [
                            s,
                            k,
                            *rc,
                            m[::step, ::step].sum(),
                            m.sum(),
                            method,
                            lo,
                            scores[method]["dark"],
                            scores[method]["m7"],
                            e["shortest"],
                            e["longest"],
                            e["folds"],
                        ]
                    )
                f.flush()


def build(directory, recompute=False):
    book = Book(directory)
    for item in json.loads((DATA / "gallery.json").read_text()):
        key, number, first, z, note = item
        if isinstance(key, str):
            roll = SOURCES[key]["mesh"].split("/")[3]
            surfaces, t, rc, step, scores, _ = natural(key, number, recompute)
            title = f"{roll} · {key} / {number}"
            book.add(
                title,
                "Existing gap",
                note,
                surfaces,
                *t,
                key,
                number,
                step,
                first,
                z,
                rc,
                scores,
            )
        else:
            name, surfaces, t, scores = hidden(key, number, recompute)
            title = f"{name.split('-')[0]} · {key}/{number} · hidden XYZ"
            book.add(
                title,
                "Holdout" if key == 13 else "Development",
                note,
                surfaces,
                *t,
                str(key),
                number,
                1,
                first,
                z,
                None,
                scores,
            )
        print(title, flush=True)


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("out", type=Path)
    a.add_argument("--recompute", action="store_true")
    args = a.parse_args()
    args.out.mkdir(exist_ok=False)
    table(args.out / "natural.csv", args.recompute)
    build(args.out, args.recompute)
