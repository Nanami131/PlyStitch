"""Native resampling and withheld edges on real openings, without downloading data."""

import argparse
import csv
from pathlib import Path

import numpy as np
from gallery import NATIVE, ROOT, SOURCES, natural, sample
from grid import dense
from repair import align, plate
from scipy.ndimage import binary_dilation, label
from stitch import previous, stitch
from surface import box, inventory, read, require


def gaps():
    for sid in SOURCES:
        folder = ROOT / "examples" / sid
        for path in sorted((folder / "ct").glob("*.npz")):
            yield sid, int(path.stem), folder


def support(writer):
    writer.writerow(
        "segment hole method grid n dark deep_dark largest_dark m7_n m7_hits".split()
    )
    for sid, k, _ in gaps():
        meshes, ct, _, step, scores, threshold = natural(sid, k)
        m = meshes["Input"][..., 0] < 0
        pred = None
        if "m7" in SOURCES[sid]:
            with np.load(NATIVE / f"m7_{sid}_{k}.npz") as a:
                pred = a["vol"], a["origin"]
        for name in scores:
            q = meshes[name]
            for grid, z in (("dense", q), ("native", dense(q[::step, ::step], step))):
                signal = sample(z[m], ct)
                weak = np.zeros_like(m)
                weak[m] = signal < threshold
                blobs, _ = label(weak, np.ones((3, 3)))
                size = np.bincount(blobs.ravel())[1:].max(initial=0)
                n = m.sum() if pred else 0
                hits = (sample(z[m], pred) >= 128).sum() if pred else 0
                if grid == "dense":
                    require(
                        np.isclose(100 * weak.sum() / m.sum(), scores[name]["dark"]),
                        "CT mismatch",
                    )
                    if n:
                        require(
                            np.isclose(100 * hits / n, scores[name]["m7"]),
                            "m7 mismatch",
                        )
                writer.writerow(
                    [
                        sid,
                        k,
                        name,
                        grid,
                        m.sum(),
                        weak.sum(),
                        (signal < 0.65 * threshold).sum(),
                        size,
                        n,
                        hits,
                    ]
                )


def edges(writer, anchored=True):
    writer.writerow("segment hole sector method n sse gt2 gt4 peak".split())
    for sid, k, folder in gaps():
        x, step = read(folder / "source.tifxyz")
        roi, lifted = next((r, p) for i, r, p in inventory(x, step) if i == k)
        ct = box(folder / "ct", lifted, k)
        ref = x[roi]
        absent = ref[..., 0] < 0
        ring = binary_dilation(absent, np.ones((3, 3))) & ~absent
        rows, cols = np.indices(ring.shape) - np.argwhere(absent).mean(0)[:, None, None]
        sector = np.argmax(np.stack([-rows, cols, rows, -cols]), axis=0)
        for i, side in enumerate(("top", "right", "bottom", "left")):
            hidden = ring & (sector == i)
            if not hidden.any():
                continue
            p = ref.copy()
            p[hidden] = -1
            q = dense(p, step)
            m = q[..., 0] < 0
            old = previous(q, m, *ct)
            new = stitch(q, m, *ct, step, prior=old, anchor_rim=anchored)
            ridge = align(plate(q, m), m, *ct).astype("f4")
            for name, z in [("RimFit", ridge), ("v0.1", old), ("PlyStitch", new)]:
                require(np.array_equal(z[~m], q[~m]), "Changed boundary")
                diff = z[::step, ::step][hidden] - ref[hidden]
                err = np.linalg.norm(diff.astype(float), axis=1)
                writer.writerow(
                    [
                        sid,
                        k,
                        side,
                        name,
                        len(err),
                        err @ err,
                        (err > 2).sum(),
                        (err > 4).sum(),
                        err.max(),
                    ]
                )


def summary(path, mode):
    with path.open() as f:
        rows = list(csv.DictReader(f))
    for name in dict.fromkeys(r["method"] for r in rows):
        for grid in ["dense", "native"] if mode == "support" else ["edge"]:
            group = [
                r for r in rows if r["method"] == name and r.get("grid", "edge") == grid
            ]

            def total(key):
                return sum(float(r[key]) for r in group)

            n = total("n")
            if mode == "support":
                print(
                    name,
                    grid,
                    int(n),
                    "dark",
                    int(total("dark")),
                    round(100 * total("dark") / n, 3),
                    "deep",
                    int(total("deep_dark")),
                    "largest sum",
                    int(total("largest_dark")),
                    "m7",
                    int(total("m7_hits")),
                    round(100 * total("m7_hits") / total("m7_n"), 3),
                )
            else:
                print(
                    name,
                    len(group),
                    int(n),
                    "RMSE",
                    round((total("sse") / n) ** 0.5, 5),
                    ">2",
                    int(total("gt2")),
                    ">4",
                    int(total("gt4")),
                    "peak",
                    round(max(float(r["peak"]) for r in group), 4),
                )


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("mode", choices=["edges", "edges_unanchored", "support"])
    ap.add_argument("--output", type=Path)
    args = ap.parse_args()
    if args.output:
        with args.output.open("x", newline="") as f:
            {
                "edges": edges,
                "edges_unanchored": lambda w: edges(w, False),
                "support": support,
            }[args.mode](csv.writer(f, lineterminator="\n"))
    summary(args.output or ROOT / "study" / (args.mode + ".csv"), args.mode)
