"""Sample exported parent grids with villa's own fractional coordinate lookup."""

import argparse
import base64
import csv
import json
import sys
from collections import defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from scipy.ndimage import map_coordinates

from grid import dense
from ply import merge
from surface import require

ROOT = Path(__file__).resolve().parent


def unpack(s, shape):
    for escape, literal in [("_l", "a"), ("_u", "A"), ("_s", "/"), ("_p", "+")]:
        s = s.replace(escape, literal)
    return np.frombuffer(base64.b64decode(s, validate=True), "<f4").reshape(shape)


def sample(path, zyx):
    with np.load(path) as box:
        idx = zyx - box["origin"]
        vol = box["vol"]
        require(
            (idx >= 0).all() and (idx <= np.array(vol.shape) - 1).all(), "Outside scan"
        )
        return map_coordinates(vol, idx.T, order=1, output=float)


def records(tmp, exports):
    groups = defaultdict(list)
    items = json.loads((ROOT / "study/gallery.json").read_text())
    for i, (sid, k, *_) in enumerate(items):
        if not isinstance(sid, str):
            continue
        record = exports / f"{i}.json"
        req = json.loads(record.read_text())
        data = json.loads((ROOT / f"slices/{i}.js").read_text().split(",", 1)[1][:-2])[
            "grids"
        ]
        new = np.asarray(req["xyz"], dtype="f4")
        require(
            req["k"] == k and np.array_equal(new, unpack(data["PlyStitch"], new.shape)),
            "Expected unedited gallery output",
        )
        mask = unpack(data["Input"], new.shape)[..., 0] < 0
        for tag in ("v0.1", "PlyStitch"):
            path = record
            if tag == "v0.1":
                path = tmp / f"old-{i}.json"
                path.write_text(
                    json.dumps(dict(req, xyz=unpack(data[tag], new.shape).tolist()))
                )
            groups[sid, tag].append((k, path, mask, req["roi"], req["step"]))
    require(len(groups) == 12, "Expected six pairs of segments")
    return groups


def check(tmp, exports, reader, output):
    import torch

    sys.path.insert(0, str(reader.resolve()))
    from tifxyz import load_tifxyz

    with (ROOT / "study/natural.csv").open() as f:
        cuts = {
            (r["segment"], int(r["hole"])): float(r["rim_p10"])
            for r in csv.DictReader(f)
        }
    with (ROOT / "study/support.csv").open() as f:
        expected = {
            (r["segment"], int(r["hole"]), r["method"]): r
            for r in csv.DictReader(f)
            if r["grid"] == "native"
        }
    rows = []
    for (sid, tag), entries in sorted(records(tmp, exports).items()):
        folder = ROOT / "examples" / sid
        dst = tmp / f"{sid}-{tag}.tifxyz"
        merge(folder / "source.tifxyz", [e[1] for e in entries], dst)
        parent = load_tifxyz(str(dst))
        for k, _, mask, origin, step in entries:
            ij = np.argwhere(mask) / step + np.array(origin)
            coords, valid = parent.ij_to_zyx(torch.tensor(ij))
            require(bool(valid.all()), "Invalid quad")
            zyx = coords.cpu().numpy()
            r, c = origin
            h, w = mask[::step, ::step].shape
            knots = parent.zyxs.cpu().numpy()[r : r + h, c : c + w]
            ref = dense(knots, step)[mask]
            require(
                np.max(np.abs(zyx - ref)) < 0.005,
                "Reader interpolation differs by over 0.005 voxels on one axis",
            )
            ct = folder / "ct" / f"{k}.npz"
            dark = sample(ct, zyx) < cuts[sid, k]
            dark_ref = sample(ct, ref) < cuts[sid, k]
            d = int(dark.sum())
            dark_changes = int(np.count_nonzero(dark != dark_ref))
            support_changes = 0
            m7 = ROOT / "study/native" / f"m7_{sid}_{k}.npz"
            hits = 0
            if m7.exists():
                a, b = sample(m7, zyx), sample(m7, ref)
                hits = int((a >= 128).sum())
                support_changes = int(np.count_nonzero((a >= 128) != (b >= 128)))
                for j in np.flatnonzero((a >= 128) != (b >= 128)):
                    print(
                        "m7 crossing",
                        sid,
                        k,
                        tag,
                        ij[j],
                        "reader",
                        a[j],
                        "grid",
                        b[j],
                        "distance",
                        np.linalg.norm(zyx[j] - ref[j]),
                    )
            target = expected[sid, k, tag]
            require(len(ij) == int(target["n"]), "Mask size changed")
            rows.append(
                [
                    sid,
                    k,
                    tag,
                    len(ij),
                    d,
                    int(target["dark"]),
                    len(ij) if m7.exists() else 0,
                    hits,
                    int(target["m7_hits"]),
                    dark_changes,
                    support_changes,
                ]
            )
    for tag in ("v0.1", "PlyStitch"):
        a = np.array([r[3:] for r in rows if r[2] == tag])
        require(
            len(a) == 12 and a[:, 0].sum() == 55162 and a[:, 3].sum() == 29207,
            "Coverage mismatch",
        )
        print(
            tag,
            "sites dark reference m7_sites hits reference dark_flips m7_flips",
            *a.sum(0),
        )
    with output.open("x", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            "segment hole method sites reader_dark table_dark m7_sites reader_hits table_hits dark_flips m7_flips".split()
        )
        w.writerows(rows)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("exports", type=Path)
    ap.add_argument("reader", type=Path)
    ap.add_argument("output", type=Path)
    args = ap.parse_args()
    with TemporaryDirectory() as temp:
        check(Path(temp), args.exports, args.reader, args.output)
