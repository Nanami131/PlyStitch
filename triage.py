"""Measure how many large errors fall in the first quarter of a review queue."""

import argparse
import csv
from pathlib import Path

import numpy as np


def priority(q, old, m):
    """Share of changed or distorted grid sites. No reference XYZ required."""
    r, c = np.gradient(q.astype(float), axis=(0, 1))
    distortion = np.maximum.reduce(
        [
            np.abs(np.linalg.norm(r, axis=2) - 2),
            np.abs(np.linalg.norm(c, axis=2) - 2),
            np.abs((r * c).sum(2) / 2),
        ]
    )
    moved = np.linalg.norm(q - old, axis=-1)
    return float(((distortion > 0.25) | (moved > 1))[m].mean())


def measure(case):
    from benchmark import coordinate_box
    from stitch import previous, stitch

    directory, key, ref, m = case
    with np.load(directory / ("ct" + key + ".npz")) as d:
        t = coordinate_box(ref, m, d)
    p = ref.copy()
    p[m] = -1
    old = previous(p, m, *t)
    q = stitch(p, m, *t, prior=old)
    score = priority(q, old, m)
    e = np.linalg.norm((q[m] - ref[m]).astype(float), axis=1)
    block = (
        "outlines"
        if key.startswith("outline")
        else "holdout" if key.startswith("13_") else "original"
    )
    return block, key, score, len(e), int((e > 4).sum())


def build(out, directory, jobs):
    from freeze import tasks
    from multiprocessing import Pool

    with Pool(jobs) as pool, out.open("x", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["partition", "key", "priority", "n", "gt4"])
        w.writerows(pool.imap(measure, ((directory, *task) for task in tasks())))


def report(path):
    with path.open() as f:
        rows = list(csv.DictReader(f))
    for group in ("original", "holdout", "outlines"):
        ranked = sorted(
            [r for r in rows if r["partition"] == group],
            key=lambda r: -float(r["priority"]),
        )
        top = ranked[: len(ranked) // 4]

        def counts(items):
            return [
                len(items),
                sum(int(r["n"]) for r in items),
                sum(int(r["gt4"]) for r in items),
            ]

        print(group, "cases, nodes, >4", counts(top), "of", counts(ranked))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--cache", type=Path, default=Path("cache"))
    ap.add_argument("--jobs", type=int, default=1)
    ap.add_argument("--output", type=Path)
    args = ap.parse_args()
    if args.output:
        build(args.output, args.cache, args.jobs)
    report(args.output or Path(__file__).resolve().parent / "study/triage.csv")
