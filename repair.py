"""Recover enclosed gaps using the intact rim as a per-patch CT template."""

import numpy as np
from scipy import sparse as sp
from scipy.ndimage import distance_transform_edt, gaussian_filter, map_coordinates
from scipy.sparse.linalg import splu


def plate(p, mask):
    """Minimize the squared discrete Hessian, with observed nodes fixed."""
    h, w = mask.shape

    def diff(n, k):
        return sp.diags(
            [[1, -2, 1][i] if k == 2 else [-1, 1][i] for i in range(k + 1)],
            range(k + 1),
            shape=(n - k, n),
            dtype=float,
        )

    L = sp.vstack(
        [
            sp.kron(sp.eye(h), diff(w, 2)),
            sp.kron(diff(h, 2), sp.eye(w)),
            2**0.5 * sp.kron(diff(h, 1), diff(w, 1)),
        ],
        format="csr",
    )
    unknown = mask.ravel()
    A = L[:, unknown]
    rhs = -(A.T @ (L[:, ~unknown] @ p[~mask]))
    out = p.astype(float, copy=True)
    out[mask] = splu((A.T @ A).tocsc()).solve(rhs)
    return out


def normal(p):
    r, c = np.gradient(gaussian_filter(p, (1.0, 1.0, 0.0)), axis=(0, 1))
    v = np.cross(r, c)
    return v / np.maximum(1e-8, np.linalg.norm(v, axis=2, keepdims=True))


def align(p, mask, volume, origin, params=(1.6, 0.006, 1.8, 2.0)):
    """Infer offsets along the normal using only the observed annulus and CT."""
    window, temp, prior, smooth = params
    v = normal(p)
    dist = distance_transform_edt(mask)
    ring = (distance_transform_edt(~mask) <= 7) & ~mask
    stations = np.arange(-10, 10.01, 0.5)
    field = np.empty((*mask.shape, len(stations)), np.float32)
    for i, t in enumerate(stations):
        pos = (p + v * t)[..., ::-1] - origin
        field[..., i] = map_coordinates(
            volume, np.moveaxis(pos, -1, 0), order=1, mode="nearest", output=np.float32
        )
    field = gaussian_filter(field, (window, window, 0.8))
    # Learn normal corrections from displaced copies of the intact rim.
    # Symmetric displacements balance the signs. Never train on the hole.
    windows = np.lib.stride_tricks.sliding_window_view(field, 25, axis=2)
    data = windows[ring].astype(float)
    offs = np.arange(-8, 9) * 0.5
    weights = np.exp(-0.5 * (offs / prior) ** 2)
    weights /= weights.sum()
    mean = (data.mean(0) * weights[:, None]).sum(0)
    scale = max(np.std(data), 1.0)
    x = (data - mean) / scale
    x = x.reshape(-1, len(mean))
    y = np.tile(-offs, len(data))
    w = np.tile(weights, len(data))
    coef = np.linalg.solve(
        x.T @ (x * w[:, None]) + np.eye(len(mean)) * temp * len(data), x.T @ (y * w)
    )
    est = ((windows[:, :, 8] - mean) / scale) @ coef
    shift = gaussian_filter(est, smooth)
    out = p.copy()
    shift = (
        np.clip(shift, -4, 4)
        * np.clip((dist - 0.5) / 7, 0, 1)
        * min(1.0, (dist.max() / 20.0) ** 1.3)
    )
    out[mask] += v[mask] * shift[mask, None]
    return out
