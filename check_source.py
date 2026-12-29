"""Compare a bundled segment, CT crop and optional m7 prediction with their public sources."""

import argparse

import numpy as np
from ct import get, read_box
from gallery import NATIVE, ROOT, SOURCES
from surface import inventory, read, require


def check(s, k):
    path = ROOT / "examples" / s
    url = SOURCES[s]
    src = path / "source.tifxyz"
    for filename in ["x.tif", "y.tif", "z.tif", "meta.json"]:
        require(
            get(url["mesh"] + filename).content == (src / filename).read_bytes(),
            filename + " differs",
        )
    print(s, "original tifxyz matched", flush=True)
    x, step = read(src)
    p = next(p for i, _, p in inventory(x, step) if i == k)
    pairs = [("zarr", path / "ct" / f"{k}.npz")]
    if "m7" in url:
        pairs.append(("m7", NATIVE / f"m7_{s}_{k}.npz"))
    for key, file in pairs:
        v, o = read_box(url[key], p[p[..., 0] >= 0], margin=16)
        with np.load(file) as d:
            require(
                np.array_equal(v, d["vol"]) and np.array_equal(o, d["origin"]),
                str(file) + " differs",
            )
        print(key, k, v.shape, "matched", flush=True)


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("sid", nargs="?", default="20250925182632")
    a.add_argument("k", nargs="?", type=int, default=12)
    args = a.parse_args()
    check(args.sid, args.k)
