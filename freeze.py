"""Save the hidden parts of the C++ outputs so a replay needs no C++ build."""

import argparse
from pathlib import Path

import numpy as np
from benchmark import ARCHIVE, NEW, ROOT, gap, solve_external


def tasks():
    for n in ARCHIVE + NEW:
        with np.load(ROOT / "study" / f"test{n}.npz") as d:
            for i, x in enumerate(d["crops"]):
                yield f"{n}_{i}", x, gap(i % 4)
    for i in range(12):
        with np.load(ROOT / "study" / f"outline{i}.npz") as d:
            yield f"outline{i}", d["x"], d["m"]


def freeze(path, solve):
    result = {}
    for key, x, m in tasks():
        p = x.copy()
        p[m] = -1
        for method in ["main", "Koiter"]:
            q = solve(method, p, key)
            assert q.dtype == np.float32 and np.array_equal(p[~m], q[~m])
            result[method + key] = q[m]
    with path.open("xb") as f:
        np.savez_compressed(f, **result)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("out", type=Path)
    args = ap.parse_args()
    freeze(args.out, lambda method, p, key: solve_external(method, p))
