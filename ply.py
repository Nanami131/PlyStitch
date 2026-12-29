"""Scan a standalone segment, preview its enclosed gaps, then merge chosen knots into a copy."""

import argparse
import json
from pathlib import Path

import numpy as np
from review import Book
from surface import (
    apply,
    box,
    digest,
    inspect_shape,
    inventory,
    propose,
    read,
    require,
    write,
)


def scan(src):
    p, step = read(src)
    print("hole  row   col   knots  dense nodes")
    for k, (r, c), q in inventory(p, step):
        print(
            f"{k:4d} {r.start:5d} {c.start:5d} {(q[::step, ::step, 0] < 0).sum():6d} {(q[..., 0] < 0).sum():12d}"
        )


def preview(src, ct, out, holes):
    p, step = read(src)
    all_rois = {k: (roi, q) for k, roi, q in inventory(p, step) if k in holes}
    require(
        len(set(holes)) == len(holes) and set(holes) == set(all_rois),
        "Unavailable or duplicate hole. Check the scan list.",
    )
    out.mkdir(exist_ok=False)
    book = Book(out)
    for k in holes:
        roi, q = all_rois[k]
        v, o = box(ct, q, k)
        surfaces = propose(q, v, o, step)
        info = [r.start for r in roi]
        book.add(
            f"{src.name} / {k}",
            "Existing gap",
            "Inspect continuity on consecutive slices. A missing node can mark a tear or a deliberately untraced region.",
            surfaces,
            v,
            o,
            src.name,
            k,
            step,
            roi=info,
        )
        print("Ready", k, str(out / "review.html"), flush=True)


def merge(src, files, dst):
    require(not dst.exists(), "Destination already exists")
    p, step = read(src)
    records = [json.loads(path.read_text()) for path in files]
    write_merged(src, dst, p, step, records)


def write_merged(src, dst, p, step, records):
    wanted = {a["k"] for a in records}
    patches = {k: (roi, q) for k, roi, q in inventory(p, step) if k in wanted}
    require(len(patches) == len(records) == len(wanted), "Duplicate or missing hole")
    edits = []
    for record in records:
        roi, q = patches[record["k"]]
        require(
            record["source"] == digest(q)
            and record["roi"] == [s.start for s in roi]
            and record["step"] == step,
            "Source mesh changed or mismatched",
        )
        z = np.array(record["xyz"], dtype=np.float32)
        require(
            z.shape == q.shape and np.isfinite(z).all() and (z >= 0).all(),
            "Invalid XYZ",
        )
        m = q[..., 0] < 0
        require(np.array_equal(q[~m], z[~m]), "Modified boundary")
        stats = inspect_shape(z, m)
        require(
            stats["folds"] == 0 and stats["shortest"] > 0.01 and stats["longest"] < 8,
            "Check for collapsed or overstretched faces",
        )
        edits.append((roi, z[::step, ::step]))
    result = apply(p, step, edits)
    write(dst, result, step, json.loads((src / "meta.json").read_text()))
    count = int(np.any(result != p, axis=-1).sum())
    print("Changed", count, "native nodes in", dst.name)
    return count


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="action", required=True)
    for action in ["scan", "preview", "merge"]:
        cmd = sub.add_parser(action)
        cmd.add_argument("src", type=Path)
        if action == "preview":
            cmd.add_argument("ct")
            cmd.add_argument("out", type=Path)
            cmd.add_argument("holes", type=int, nargs="+")
        if action == "merge":
            cmd.add_argument("dst", type=Path)
            cmd.add_argument("files", type=Path, nargs="+")
    kw = vars(ap.parse_args())
    {"scan": scan, "preview": preview, "merge": merge}[kw.pop("action")](**kw)
