"""Local and whole-grid tifxyz operations shared by the CLI and demo."""

import hashlib
import json
import uuid
from pathlib import Path

import numpy as np
import tifffile
from grid import dense, locate
from repair import align, plate
from stitch import geometry, previous, stitch


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read(src):
    src = Path(src)
    require(
        set(f.name for f in src.iterdir()) == {"meta.json", "x.tif", "y.tif", "z.tif"},
        "Expected standalone geometry. Masks and sidecars need separate handling.",
    )
    meta = json.loads((src / "meta.json").read_text())
    require(
        meta.get("format") == "tifxyz" and meta.get("type") == "seg",
        "Expected tifxyz segment",
    )
    scale = np.asarray(meta["scale"])
    require(
        scale.shape == (2,) and (np.allclose(scale, 0.5) or np.allclose(scale, 0.05)),
        "Supported scales are [0.5,0.5] and [0.05,0.05]",
    )
    p = np.stack([tifffile.imread(src / (a + ".tif")) for a in "xyz"], -1)
    require(
        p.dtype == np.float32 and p.ndim == 3 and np.isfinite(p).all(),
        "Expected finite float32 XYZ",
    )
    m = p[..., 0] == -1
    require(
        (p[m] == -1).all() and (p[~m] >= 0).all() and (~m).any(),
        "Inconsistent sentinel or empty mesh",
    )
    return p, int(round(0.5 / scale[0]))


def write(path, p, step, original=None):
    path = Path(path)
    valid = p[p[..., 0] != -1]
    meta = dict(
        format="tifxyz",
        type="seg",
        uuid=str(uuid.uuid4()),
        scale=[0.5 / step] * 2,
        bbox=[valid.min(0).tolist(), valid.max(0).tolist()],
    )
    if original is not None:
        meta = {**original, **meta, "scale": original["scale"]}
    path.mkdir(exist_ok=False)
    for i, a in enumerate("xyz"):
        tifffile.imwrite(path / (a + ".tif"), p[..., i], metadata=None)
    (path / "meta.json").write_text(json.dumps(meta, indent=2))
    q, s = read(path)
    require(s == step and np.array_equal(p, q), "TIFF round trip failed")


def digest(p):
    return hashlib.sha256(p.astype("<f4", copy=False).tobytes()).hexdigest()


def inventory(p, step):
    for k, roi in locate(p, 2 if step == 10 else 10):
        patch = p[roi]
        if max(patch.shape[:2]) * step > 180:
            continue
        q = dense(patch, step)
        m = q[..., 0] < 0
        if not 0 < m.sum() <= 6000:
            continue
        if min(q.shape[:2]) < 16:
            continue
        for axis in [0, 1]:
            hits = np.take(m, range(m.shape[axis] - 1), axis=axis) | np.take(
                m, range(1, m.shape[axis]), axis=axis
            )
            lengths = np.linalg.norm(np.diff(q, axis=axis), axis=-1)[~hits]
            if not len(lengths) or not 1.4 < np.median(lengths) < 2.7:
                break
        else:
            yield k, roi, q


def box(source, q, k):
    if str(source).startswith("https://") or (Path(source) / ".zarray").is_file():
        from ct import read_box

        return read_box(str(source).rstrip("/"), q[q[..., 0] != -1], margin=16)
    path = Path(source)
    if path.is_dir():
        path = path / f"{k}.npz"
    with np.load(path) as d:
        return d["vol"], d["origin"]


def inside(v, o, z):
    return np.all((z[..., ::-1] >= o) & (z[..., ::-1] <= o + v.shape - 1))


def inspect_shape(y, m):
    """Check only edges and triangles touching a proposed node."""
    peaks = []
    for ax in [0, 1]:
        hits = np.take(m, range(m.shape[ax] - 1), axis=ax) | np.take(
            m, range(1, m.shape[ax]), axis=ax
        )
        sizes = np.linalg.norm(np.diff(y, axis=ax), axis=-1)[hits]
        peaks.extend([sizes.min(), sizes.max()])
    a, b, c, d = y[:-1, :-1], y[:-1, 1:], y[1:, :-1], y[1:, 1:]
    n1 = np.cross(b - a, c - a)
    n2 = np.cross(c - d, b - d)
    affected = m[:-1, :-1] | m[:-1, 1:] | m[1:, :-1] | m[1:, 1:]
    bad = ((n1 * n2).sum(2) <= 0) & affected
    return dict(
        shortest=float(min(peaks)), longest=float(max(peaks)), folds=int(bad.sum())
    )


def propose(q, v, o, step=1):
    m = q[..., 0] < 0
    require(
        v.ndim == 3
        and v.dtype == np.uint8
        and o.shape == (3,)
        and np.isfinite(o).all()
        and np.array_equal(o, np.round(o)),
        "Expected uint8 volume ZYX and an origin vector",
    )
    require(inside(v, o, q[~m]), "Wrong CT or registration")
    g = geometry(q, m).astype(np.float32)
    old = previous(q, m, v, o)
    z = stitch(q, m, v, o, step, prior=old)
    require(
        np.array_equal(z[~m], q[~m]) and inside(v, o, z) and inside(v, o, g),
        "Proposal outside CT or changed observations",
    )
    r = align(plate(q, m), m, v, o).astype(np.float32)
    return {"Input": q, "Geometry": g, "RimFit": r, "v0.1": old, "PlyStitch": z}


def apply(p, step, changes):
    """Apply explicitly accepted native knots to a fresh array, leaving all others intact."""
    y = p.copy()
    used = np.zeros(p.shape[:2], bool)
    for roi, z in changes:
        patch = p[roi]
        m = patch[..., 0] == -1
        require(
            z.shape == patch.shape and np.isfinite(z).all() and (z >= 0).all(),
            "Invalid patch",
        )
        require(
            np.array_equal(z[~m], patch[~m]) and not used[roi][m].any(),
            "Conflicting or duplicate patch",
        )
        stats = inspect_shape(z, m)
        require(
            stats["longest"] < 8 * step
            and stats["shortest"] > 0.01 * step
            and stats["folds"] == 0,
            "Geometry check failed. Review the patch separately.",
        )
        y[roi][m] = z[m]
        used[roi][m] = True
    require(
        used.any() and np.array_equal(y[~used], p[~used]),
        "Nothing accepted or observations changed",
    )
    return y
