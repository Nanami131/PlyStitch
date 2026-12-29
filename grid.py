"""Lift coarse faces onto a two-voxel grid, retaining the original knot sites."""

import numpy as np
from scipy.ndimage import find_objects, label, zoom


def dense(p, step):
    if step == 1:
        return p.copy()
    good = p[..., 0] != -1
    h, w = good.shape
    factors = [1 + (step - 1) * (d - 1) / d for d in (h, w)]
    y = zoom(p.astype(float), (*factors, 1), order=1, prefilter=False)
    mask = zoom(good.astype(float), factors, order=1, prefilter=False) < 1 - 1e-7
    y[mask] = -1.0
    y = y.astype(np.float32)
    y[::step, ::step] = p
    return y


def locate(p, margin=2):
    invalid = p[..., 0] == -1
    h, w = invalid.shape
    lab, _ = label(invalid, np.ones((3, 3)))
    for k, (r, c) in enumerate(find_objects(lab), 1):
        if min(r.start, c.start, h - r.stop, w - c.stop) < margin:
            continue
        roi = (
            slice(r.start - margin, r.stop + margin),
            slice(c.start - margin, c.stop + margin),
        )
        if np.any(invalid[roi] & (lab[roi] != k)):
            continue
        yield k, roi
