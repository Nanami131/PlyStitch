"""Read the reviewer's actual TIFF archives and verify full-grid merges in a temporary directory."""

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import numpy as np
from benchmark import ROOT
from grid import dense
from import_check import check
from ply import merge
from surface import read, require


def verify(folder, tmp, official):
    if official:
        sys.path.insert(0, str(official.resolve()))
        from tifxyz import load_tifxyz
    items = json.loads((ROOT / "study/gallery.json").read_text())
    groups = defaultdict(list)
    for i, (s, k, *_) in enumerate(items):
        destination = tmp / str(i)
        with ZipFile(folder / f"{i}.zip") as f:
            require(
                f.testzip() is None
                and set(f.namelist())
                == {
                    "patch.tifxyz/" + a
                    for a in ["meta.json", "x.tif", "y.tif", "z.tif"]
                },
                "Bad archive",
            )
            f.extractall(destination)
        path = destination / "patch.tifxyz"
        if official:
            check(path, load_tifxyz)
        y, step = read(path)
        record = folder / f"{i}.json"
        payload = json.loads(record.read_text())
        require(
            step == 1 and np.array_equal(y, np.asarray(payload["xyz"], dtype="f4")),
            "Archive differs from recipe",
        )
        if isinstance(s, str):
            groups[s].append(record)
            q = np.fromfile(folder / f"{i}.f32", dtype="<f4").reshape(y.shape)
            require(
                np.allclose(q, dense(y[::10, ::10], 10), rtol=0, atol=0.001),
                "Native preview differs from bilinear merge",
            )
    total = 0
    for s, records in groups.items():
        src = ROOT / "examples" / s / "source.tifxyz"
        dst = tmp / (s + ".tifxyz")
        p, _ = read(src)
        merge(src, records, dst)
        if official:
            check(dst, load_tifxyz)
        q, _ = read(dst)
        diff = np.any(q != p, axis=-1)
        require((p[diff] == -1).all(), "Original XYZ changed")
        total += diff.sum()
    require(total == 406, "Expected 406 native knots")
    src = ROOT / "examples" / items[0][0] / "source.tifxyz"
    changed = tmp / "changed.tifxyz"
    merge(src, [folder / "edited.json"], changed)
    if official:
        check(changed, load_tifxyz)
    unedited = tmp / "unedited.tifxyz"
    merge(src, [folder / "0.json"], unedited)
    require(
        not np.array_equal(read(changed)[0], read(unedited)[0]),
        "Correction not applied",
    )
    record = folder / "0.json"
    for j, (base, recipes, dst) in enumerate(
        [
            (src, [record, record], tmp / "copy"),
            (src, [record], changed),
            (
                ROOT / "examples" / items[1][0] / "source.tifxyz",
                [record],
                tmp / "other",
            ),
        ]
    ):
        try:
            merge(base, recipes, dst)
        except ValueError:
            continue
        raise AssertionError(f"Invalid merge accepted in test {j}")
    print(
        "Verified 23 patches, six parent grids, one correction and three invalid merge requests."
    )


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("folder", type=Path)
    a.add_argument("--spiral-fitting", type=Path)
    args = a.parse_args()
    with TemporaryDirectory() as tmp:
        verify(args.folder, Path(tmp), args.spiral_fitting)
