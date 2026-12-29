"""Reconstruct an enclosed recto gap using directional bending and CT profiles."""

import numpy as np
from repair import align, normal, plate
from scipy import sparse as sp
from scipy.ndimage import distance_transform_edt, gaussian_filter, map_coordinates
from scipy.sparse.linalg import splu
from scipy.special import softmax


def matrices(mask, ratio, twist):
    h, w = mask.shape

    def d(n, k):
        coeff = [1.0, -2.0, 1.0] if k == 2 else [-1.0, 1.0]
        return sp.diags(coeff, np.arange(k + 1), shape=(n - k, n))

    dx = sp.kron(sp.eye(h), d(w, 2))
    dy = sp.kron(d(h, 2), sp.eye(w))
    xy = sp.kron(d(h, 1), d(w, 1))
    a = (ratio * (dx.T @ dx) + (1 / ratio) * (dy.T @ dy) + twist * (xy.T @ xy)).tocsr()
    u = mask.ravel()
    return a[u, :][:, u].tocsc(), a[u, :][:, ~u]


def geometry(x, mask):
    """Encourage persistent bends along rows or columns, with a higher cost for twist."""
    deep = distance_transform_edt(mask).max() > 18
    a, b = matrices(mask, 0.5 if deep else 0.85, 22.0 if deep else 14.0)
    out = x.astype(float)
    out[mask] = splu(a).solve(-b @ out[~mask])
    return out


def profiles(p, v, vol, origin):
    pts = p[..., None, :] + v[..., None, :] * np.arange(-12, 13)[:, None]
    return map_coordinates(
        vol,
        np.moveaxis(pts[..., ::-1] - origin, -1, 0),
        output=float,
        order=1,
        mode="nearest",
    )


def evidence(f, m):
    """Log density ratio between a centered profile and one from any nearby depth."""
    support = (~m) & (distance_transform_edt(~m) <= 7)
    g = gaussian_filter(f, (1.0, 1.0, 0.65))
    a = g[support]
    z = (g - a.mean()) / max(a.std(), 1.0)
    windows = np.lib.stride_tricks.sliding_window_view(z, 9, axis=-1)
    b = windows[support]

    def log_density(x):
        precision = np.linalg.inv(np.cov(x.T) + np.eye(9) * 0.08)
        d = windows - x.mean(0)
        return -0.5 * ((d @ precision) * d).sum(-1)

    score = log_density(b[:, 8]) - log_density(b.reshape(-1, 9))
    return gaussian_filter(score, (1.0, 1.0, 0.3))[m]


def slopes(f):
    """Estimate dy and dx offsets that keep a CT layer at constant intensity."""
    gr, gc, gz = np.gradient(gaussian_filter(f, (0.8, 0.8, 1.0)))

    def smooth(a):
        return gaussian_filter(a, (1.0, 1.0, 2.8))

    t = smooth(gz * gz)
    return np.stack([-smooth(g * gz) for g in (gr, gc)]) / (t + 0.2 * t.mean() + 1e-6)


def gradient(mask):
    idx = np.arange(mask.size).reshape(mask.shape)
    pairs = [(idx[:-1], idx[1:]), (idx[:, :-1], idx[:, 1:])]
    a, b = [np.concatenate([p[k].ravel() for p in pairs]) for k in range(2)]
    d = sp.csr_matrix(
        (
            np.tile([-1.0, 1], len(a)),
            np.column_stack([a, b]).ravel(),
            np.arange(0, len(a) * 2 + 1, 2),
        ),
        shape=(len(a), mask.size),
    )
    u = d[:, mask.ravel()]
    return u, d.T @ u


def integrate(m, field, prior, d, lap, bend, anchor, gain, weight, sigma):
    """Fit a continuous offset to CT slopes and profile matches with a clamped rim."""
    lu = splu(
        (d.T @ d + bend * (lap.T @ lap) + (anchor + weight) * sp.eye(m.sum())).tocsc()
    )
    rows, cols = np.indices(m.shape)
    y = np.zeros(m.shape)
    offsets = np.arange(-8, 9)
    for _ in range(4):
        g = np.array(
            [
                map_coordinates(t, [rows, cols, y + 12], order=1, mode="nearest")
                for t in field
            ]
        )
        rhs = np.concatenate(
            [
                0.5 * (g[0, 1:] + g[0, :-1]).ravel(),
                0.5 * (g[1, :, 1:] + g[1, :, :-1]).ravel(),
            ]
        )
        prob = softmax(
            1.3 * prior - 0.5 * ((offsets - y[m, None]) / sigma) ** 2, axis=1
        )
        y[m] = np.clip(lu.solve(gain * (d.T @ rhs) + weight * (prob @ offsets)), -8, 8)
    return y


def refine(p, m, vol, origin, weight):
    v = normal(p)
    f = profiles(p, v, vol, origin)
    args = (m, slopes(f), evidence(f, m), *gradient(m))
    near = integrate(*args, 1.0, 0.005, 1.35, 0.05, 1.5)
    wide = integrate(*args, 1.8, 0.004, 1.25, 0.03, 2.3)
    ridge = align(p, m, vol, origin) - p
    change = (0.6 * near + 0.2 * wide)[..., None] * v + 0.2 * ridge
    p[m] += weight * change[m]
    return p


def stitch(x, m, vol, origin):
    """Use only observed XYZ and CT. The caller supplies one isolated gap."""
    depth = distance_transform_edt(m).max()
    weight = min(1.0, depth / 24)
    y = refine(geometry(x, m), m, vol, origin, weight)
    # A weak twist prior gives a second path through deep folds.
    blend = 0.35 * np.clip((depth - 14.0) / 9.0, 0.0, 1.0)
    if blend > 0:
        alt = refine(plate(x, m), m, vol, origin, weight)
        y[m] += blend * (alt[m] - y[m])
    return y.astype(np.float32)
