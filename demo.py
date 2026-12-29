"""Solve an existing gap and replay one held-out success and one loss, offline."""

import argparse
import json
import time
from pathlib import Path

import numpy as np
from gallery import ROOT, hidden, natural
from ply import merge
from review import Book
from surface import digest, read, require, write


def demo(out):
    start = time.perf_counter()
    out.mkdir(exist_ok=False)
    book = Book(out)
    s = "20250925182632"
    k = 12
    src = ROOT / "examples" / s / "source.tifxyz"
    p, step = read(src)
    surfaces, t, roi, step, scores, _ = natural(s, k)
    book.add(
        "PHerc0814 · gap 12",
        "Existing gap",
        "Follow the fibers through the center. RimFit has more m7 support here. Inspect the native merge too.",
        surfaces,
        *t,
        s,
        k,
        step,
        "Koiter",
        None,
        roi,
        scores,
    )
    q = surfaces["Input"]
    y = surfaces["PlyStitch"]
    write(out / "patch.tifxyz", y, 1)
    record = out / "proposal.json"
    record.write_text(
        json.dumps(dict(k=k, source=digest(q), roi=roi, step=step, xyz=y.tolist()))
    )
    dst = out / "proposal.tifxyz"
    merge(src, [record], dst)
    a, _ = read(dst)
    diff = np.any(a != p, axis=-1)
    require(diff.sum() == 31 and (p[diff] == -1).all(), "Unexpected native changes")
    require(np.array_equal(read(src)[0], p), "Source changed")
    print(f"Existing gap   {diff.sum()} new knots   {(~diff).sum()} unchanged")
    for i, gt4 in [(31, 0), (23, 14)]:
        name, surfaces, t, scores = hidden(13, i)
        q = scores["PlyStitch"]
        require(q["gt4"] == gt4, "Reproduction differs. Check versions and inputs.")
        print(
            f"{name}   RMSE {q['rmse']:.4f}   >4 {gt4}   Koiter >4 {scores['Koiter']['gt4']}"
        )
        book.add(
            f"PHerc1203 · 13/{i}",
            "Holdout",
            "Enable Reference and inspect adjacent depths.",
            surfaces,
            *t,
            "13",
            i,
            1,
            "Koiter",
            metrics=scores,
        )
    print(
        f"Finished in {time.perf_counter() - start:.2f} s. Open {(out / 'review.html').resolve()}"
    )


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("out", type=Path, nargs="?", default=Path("demo"))
    demo(a.parse_args().out)
