"""Download only level-0 chunks needed for the sample panels. No training."""

import concurrent.futures
import itertools
import json
import pathlib
import time

import numpy as np
import requests
from numcodecs import get_codec


def get(url):
    for i in range(4):
        try:
            r = requests.get(url, timeout=30)
            r.raise_for_status()
            return r
        except Exception:
            if i == 3:
                raise
            time.sleep(2**i)


def fetch(d, index, path):
    url = d["scans"][index]
    from bench import gap

    xyz = d["crops"][index][~gap(index % 4)]
    volume, a = read_box(url, xyz)
    np.savez(path, vol=volume, origin=a)
    print(d["ids"][index], volume.shape, volume.mean(), flush=True)


def read_box(url, xyz, margin=6):
    """Read a local or HTTPS Zarr v2 array in scan coordinates."""
    url = str(url).rstrip("/")

    def read(name):
        if url.startswith("https://"):
            return get(url + "/" + name).content
        return (pathlib.Path(url) / name).read_bytes()

    z = json.loads(read(".zarray"))
    if (
        len(z["shape"]) != 3
        or z.get("filters")
        or z["zarr_format"] != 2
        or np.dtype(z["dtype"]).kind not in "uif"
    ):
        raise ValueError("need a ZYX numeric level-0 Zarr v2 array without filters")
    dims = np.array(z["chunks"])
    a = xyz.min(0)[::-1].astype(int) - margin
    b = xyz.max(0)[::-1].astype(int) + margin + 1
    if not np.all(a >= 0) or not np.all(b < np.array(z["shape"])):
        raise ValueError("outside CT")
    if np.prod((b - a).astype(float)) > 64000000:
        raise ValueError("CT bounds too large for local repair")
    volume = np.zeros(b - a, dtype=z["dtype"])

    def load(key):
        suffix = z.get("dimension_separator", ".").join(map(str, key))
        raw = read(suffix)
        if z["compressor"]:
            raw = get_codec(z["compressor"]).decode(raw)
        arr = np.frombuffer(raw, z["dtype"]).reshape(dims, order=z["order"])
        low = key * dims
        left = np.maximum(a, low)
        right = np.minimum(b, low + dims)

        def roi(o):
            return tuple(map(slice, left - o, right - o))

        volume[roi(a)] = arr[roi(low)]

    keys = list(
        itertools.product(
            *(range(x, y + 1) for x, y in zip(a // dims, (b - 1) // dims))
        )
    )
    with concurrent.futures.ThreadPoolExecutor(5) as pool:
        list(pool.map(load, keys))
    return volume, a
