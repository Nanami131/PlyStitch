"""Paired benchmark. Even-numbered cases reverse execution order."""

import csv
import ctypes as ct
import sys
import time
from pathlib import Path

import numpy as np


def gap(shape):
    y, x = np.mgrid[-36:36, -36:36]
    r = np.hypot(x, y)
    a = np.arctan2(y, x)
    return [
        r < 10,
        (x * 0.82 + y * 0.57) ** 2 / 23**2 + (y * 0.82 - x * 0.57) ** 2 / 10**2 < 1,
        r < 19 + 3 * np.sin(4 * a) + 1.5 * np.cos(7 * a),
        r < 25,
    ][shape]


def load(lib, name):
    f = getattr(ct.CDLL(str(Path(lib).resolve())), name)
    f.argtypes = [ct.c_void_p, ct.c_int, ct.c_int]
    f.restype = ct.c_int
    return f


def score(f, p, m):
    out = p.copy(order="C")
    out[m] = -1
    start = time.perf_counter_ns()
    n = f(out.ctypes.data, *out.shape[:2])
    ms = (time.perf_counter_ns() - start) / 1e6
    assert np.array_equal(out[~m], p[~m]) and n in [0, m.sum()]
    if n == 0:
        return [ms, 0, "", "", "", "", "", ""]
    assert np.isfinite(out).all() and (out[m, 0] != -1).all()

    def normal(x):
        a, b = np.gradient(x, axis=(0, 1))
        v = np.cross(a, b)
        return v / np.maximum(1e-10, np.linalg.norm(v, axis=-1, keepdims=True))

    ori = normal(p)[m]
    delta = (out[m] - p[m]).astype(float)
    err = np.linalg.norm(delta, axis=-1)
    return [
        ms,
        n,
        err @ err,
        np.sum((ori * delta).sum(1) ** 2),
        int((err > 2).sum()),
        int((err > 4).sum()),
        err.max(),
        int(((normal(out)[m] * ori).sum(1) < 0).sum()),
    ]


def run(data, start, num, methods):
    d = np.load(data)
    crops = d["crops"]
    ids = d["ids"]
    writer = csv.writer(sys.stdout)
    writer.writerow(
        "id case mask nodes method ms filled sse normal_sse gt2 gt4 peak reversed".split()
    )
    for i in range(start, min(start + num, len(crops))):
        m = gap(i % 4)
        for name, f in methods[:: 1 if i % 2 else -1]:
            writer.writerow([ids[i], i, i % 4, m.sum(), name, *score(f, crops[i], m)])
            sys.stdout.flush()


if __name__ == "__main__":
    run(
        sys.argv[1],
        int(sys.argv[2]),
        int(sys.argv[3]),
        [(s.split(":")[0], load(*s.split(":")[1:])) for s in sys.argv[4:]],
    )
