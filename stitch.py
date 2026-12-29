"""Reconstruct an enclosed recto gap using directional bending and CT profiles."""

import numpy as np
from repair import align, normal, plate
from scipy import sparse as sp
from scipy.ndimage import (
    distance_transform_cdt,
    distance_transform_edt,
    gaussian_filter,
    map_coordinates,
)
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


def previous(x, m, vol, origin):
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


def phase_slopes(f, width, frequencies):
    """Convert spatial changes in the phase of each normal band to a layer slope."""
    t = np.arange(-12, 13)
    window = np.exp(-0.5 * (t / width) ** 2)
    samples = f - (f @ window / window.sum())[..., None]
    omega = np.asarray(frequencies)
    basis = window[:, None] * np.exp(-1j * t[:, None] * omega)
    bands = (samples.reshape(-1, 25).astype(complex) @ basis).reshape(*f.shape[:2], -1)
    power = np.abs(bands) ** 2
    weight = 1 / (power + 0.1 * power.mean((0, 1)) + 1e-7)

    def local_sum(a):
        return gaussian_filter(a.sum(-1), 1.2)

    support = local_sum(power * weight * omega**2)
    return [
        -local_sum(np.imag(d * bands.conj()) * weight * omega)
        / (support + 0.08 * support.mean() + 1e-6)
        for d in np.gradient(bands, axis=(0, 1))
    ]


def phase_path(g, h, old, m, vol, origin):
    """Fit a smooth normal displacement and sample again around the consensus."""
    depth = distance_transform_edt(m).max()
    scale = min(1.0, depth / 22)
    deep = np.clip((depth - 22) / 10, 0, 1)
    d, lap = gradient(m)
    lu = splu((d.T @ d + 24 * (lap.T @ lap) + 0.0005 * sp.eye(m.sum())).tocsc())

    def follow(q, width, frequencies):
        v = normal(q)
        r, c = phase_slopes(profiles(q, v, vol, origin), width, frequencies)
        edges = np.concatenate(
            [0.5 * (r[1:] + r[:-1]).ravel(), 0.5 * (c[:, 1:] + c[:, :-1]).ravel()]
        )
        shift = lu.solve(2.3 * (d.T @ edges))
        out = q.copy()
        out[m] += scale * np.clip(shift, -8, 8)[:, None] * v[m]
        return out

    a = follow(0.7 * g + 0.3 * h, 5, (0.55, 0.7, 0.85, 1, 1.2, 1.45, 1.65))
    q = 0.5 * (old + a)
    b = follow(q, 3.5 + 3.5 * deep, (0.5, 0.7, 0.9, 1.1, 1.3, 1.5, 1.7, 1.9, 2.1))
    return q + (0.2 + 0.4 * deep) * (b - q)


def shallow(m, step):
    """A full native cell diagonal must fit between the center and the rim."""
    return step == 10 and distance_transform_edt(m).max() <= step * np.sqrt(2)


def stitch(x, m, vol, origin, step=1, *, prior=None, anchor_rim=True, guard=True):
    """Solve one masked patch. Step is the native knot stride in the lifted grid."""
    if step not in (1, 10):
        raise ValueError("Expected unit or ten-node stride")
    old = previous(x, m, vol, origin) if prior is None else prior
    if guard and shallow(m, step):
        return old.copy()
    old = old.astype(float)
    g, h = geometry(x, m), plate(x, m)

    def read(points):
        return map_coordinates(
            vol, (points[:, ::-1] - origin).T, order=1, output=float, mode="nearest"
        )

    rim = read(x[(~m) & (distance_transform_edt(~m) <= 7)])
    mid, spread = np.median(rim), max(10.0, rim.std())

    def deficit(intensity):
        gap = np.maximum((mid - 0.5 * spread - intensity) / spread, 0)
        return np.minimum(gap**2, 4)

    # A lifted coarse rim supplies interpolated profiles between observed knots.
    # Favor a short displacement when that rim spans a broad intensity range.
    coarse = step == 10
    broad = np.clip((spread / max(1, rim.mean()) - 0.25) / 0.05, 0, 1) if coarse else 0
    relief = 0.0
    if broad < 1:
        q = phase_path(g, h, old, m, vol, origin)
        if coarse:
            cost = deficit(read(q[m])).mean()
            earlier = deficit(read(old[m])).mean()
            relief = np.clip(2 * (cost - earlier) / (cost + 1e-4), 0, 1)
            q += relief * (old - q)
    if broad > 0:
        short = align(h, m, vol, origin, params=(0.7, 0.002, 1, 1))
        q = short if broad == 1 else q + broad * (short - q)

    def avoid_air(q, strength, width, scale):
        # A bounded search avoids long jumps to a brighter neighboring sheet.
        v = normal(q)
        loss = deficit(profiles(q, v, vol, origin)[:, :, 8:17])
        penalty = gaussian_filter(loss, (0.7, 0.7, 0.4))
        offsets = np.arange(-4, 5)
        scores = -strength * penalty - 0.5 * (offsets / width) ** 2
        shift = gaussian_filter(softmax(scores, axis=2) @ offsets, 0.8)
        shift *= np.clip((distance_transform_edt(m) - 0.25) / 3, 0, 1)
        return q + (scale * np.clip(shift, -2.5, 2.5))[..., None] * v

    scale = 0.6 + 0.4 * max(broad, relief) if coarse else 0.25
    q = avoid_air(q, 5 - 2 * broad, 1.3 if coarse else 1.4, scale)
    if coarse and anchor_rim:
        loose = q.copy()
        # Use a geometric anchor across the first native cell, then fade it out.
        move = 0.8 * (g - old)
        size = np.maximum(np.linalg.norm(move, axis=-1, keepdims=True), 1e-8)
        anchor = old + move * np.minimum(1.0, 1.75 / size)
        band = np.clip((1.6 * step - distance_transform_cdt(m)) / (0.6 * step), 0, 1)
        q += 0.9 * band[..., None] * (anchor - q)
        q = avoid_air(q, 6, 1.3, 0.5 * band)
        if guard:
            # A narrow interior leaves little room to separate the two rim bands.
            radius = distance_transform_edt(m).max() / step
            weight = max(broad, np.clip(radius - 2, 0, 1))
            fraction = np.clip((radius - np.sqrt(2)) / 2, 0, 1)
            q = weight * q + (1 - weight) * (old + fraction * (loose - old))
    out = x.astype(np.float32, copy=True)
    out[m] = q[m]
    return out
