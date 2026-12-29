"""Draw matched sections directly from the CT samples and fitted XYZ surfaces."""

import argparse
import json
from pathlib import Path

import numpy as np
from gallery import DATA, SOURCES, hidden, natural
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import distance_transform_edt, map_coordinates


def face_samples(p, side):
    h, w = p.shape[:2]
    factor = (side - 5) / (max(h, w) - 1)
    y, x = np.indices((side, side))
    i, j = (
        (y - (side - 1) / 2) / factor + (h - 1) / 2,
        (x - (side - 1) / 2) / factor + (w - 1) / 2,
    )
    a, b = i.astype(int).clip(0, h - 2), j.astype(int).clip(0, w - 2)
    valid = (i >= 0) & (j >= 0) & (i < h - 1) & (j < w - 1)
    r, c = i - a, j - b
    back = r + c > 1
    d = np.where(back, -1, 1)
    u, v = np.where(back, 1 - r, r), np.where(back, 1 - c, c)
    a, b = a + back, b + back
    A, B, C = p[a, b], p[a + d, b], p[a, b + d]
    good = valid & (A[..., 0] >= 0) & (B[..., 0] >= 0) & (C[..., 0] >= 0)
    return A + (B - A) * u[..., None] + (C - A) * v[..., None], good, factor


def trace(p, z):
    tl, tr, bl, br = p[:-1, :-1], p[:-1, 1:], p[1:, :-1], p[1:, 1:]
    t = np.concatenate(
        [np.stack([tl, tr, bl], axis=2), np.stack([br, bl, tr], axis=2)]
    ).reshape(-1, 3, 3)
    t = t[(t[:, :, 0] >= 0).all(1) & (t[:, :, 2].min(1) <= z) & (t[:, :, 2].max(1) > z)]
    q = np.roll(t, 1, axis=1)
    a = (t[..., 2] <= z) != (q[..., 2] <= z)
    v = t[a]
    w = q[a]
    k = (z - v[:, 2]) / (w[:, 2] - v[:, 2])
    return (v[:, :2] + (w[:, :2] - v[:, :2]) * k[:, None]).reshape(-1, 2, 2)


def font(n, bold=False):
    try:
        return ImageFont.truetype("DejaVuSans" + ("-Bold" if bold else "") + ".ttf", n)
    except OSError:
        return ImageFont.load_default(size=n)


def panel(item, path):
    key, k, _, z, note = item
    real = isinstance(key, str)
    if real:
        grids, (vol, o), _, _, stats, _ = natural(key, k)
        title = f"{SOURCES[key]['mesh'].split('/')[3]}    /    {key}    /    gap {k}"
    else:
        name, grids, (vol, o), stats = hidden(key, k)
        title = f"{name.split('-')[0]}    /    withheld XYZ    /    {key}-{k}"
    p = grids["Input"]
    m = p[..., 0] < 0
    mid = grids["PlyStitch"][m].mean(0)
    if z is None:
        z = round(float(np.median(grids["PlyStitch"][m, 2])))
    lo, hi = np.percentile(vol[::3, ::3, ::3], [1, 99.5])

    def render(v):
        return Image.fromarray(
            np.clip((v.astype(float) - lo) * 245 / (hi - lo) + 5, 0, 255).astype("u1")
        ).convert("RGB")

    keys = ["Input", "main", "Koiter", "RimFit", "v0.1", "PlyStitch"]
    if not real:
        keys[0] = "Reference"
    side = 296
    pitch = 308
    x0 = 34
    base = "#0b1116"
    text = "#f0f4f4"
    sub = "#adc1cb"
    mint = "#76ffce"
    amber = "#ffc273"
    out = Image.new("RGB", (2 * x0 + 6 * pitch - 12, 806), base)
    pen = ImageDraw.Draw(out)

    def label(x, y, s, n, col=text, strong=False):
        pen.text((x, y), s, fill=col, font=font(n, strong))

    label(x0, 20, title, 30, text, True)
    label(
        x0,
        66,
        "PlyStitch   /   LEVEL 0      •      Top   CT on each surface      /      Dots   gap boundary      /      Bottom   matched XY at Z = "
        + str(z)
        + "      /      White bar   10 voxels",
        20,
        sub,
    )
    # Local section centered on the proposed sheet. Keep the field fixed across methods.
    height = 206
    zoom = 2.5
    y, x = np.indices((height, side))
    center = mid[:2].copy()
    pts = trace(grids["PlyStitch"], z)
    if len(pts):
        center[1] = np.median(pts[..., 1])
    top = center - [side / zoom / 2, height / zoom / 2]
    section = map_coordinates(
        vol[z - o[0]], [y / zoom + top[1] - o[1], x / zoom + top[0] - o[2]], order=0
    )
    for n, method in enumerate(keys):
        col = mint if n == 5 else "#ff8dc0" if method == "Reference" else amber
        x = x0 + n * pitch
        grid = grids[method]
        label(
            x,
            119,
            {
                "main": "VC main",
                "Koiter": "Koiter #3090",
                "Reference": "Withheld surface",
                "Input": "Open gap",
                "v0.1": "PlyStitch 0.1",
                "PlyStitch": "PlyStitch 0.2",
            }.get(method, method),
            23,
            col,
            True,
        )
        q, valid, factor = face_samples(grid, side)
        vals = map_coordinates(
            vol, (q[..., ::-1] - o).transpose(2, 0, 1), order=1, output=float
        )
        flat = render(vals)
        flat.paste((4, 8, 12), mask=Image.fromarray(~valid))
        fdraw = ImageDraw.Draw(flat)
        for j, i in np.argwhere(distance_transform_edt(m) == 1)[::2]:
            a, b = (np.array([i, j]) - (np.array(m.shape[::-1]) - 1) / 2) * factor + (
                side - 1
            ) / 2
            fdraw.ellipse((a - 1, b - 1, a + 1, b + 1), fill=amber)
        out.paste(flat, (x, 162))
        view = render(section)
        draw = ImageDraw.Draw(view)
        for seg in trace(grid, z):
            draw.line(tuple(((seg - top) * zoom).ravel()), fill=col, width=2)
        draw.line((12, height - 14, 12 + 10 * zoom, height - 14), fill="white", width=3)
        out.paste(view, (x, 470))
        if method in stats:
            a = stats[method]
            if real:
                s = f"Dim   {a['dark']:.1f}%"
                if a["m7"] is not None:
                    s += f"     m7   {a['m7']:.1f}%"
            else:
                s = f"RMSE   {a['rmse']:.2f}     >4   {a['gt4']}"
        else:
            s = "Original segmentation" if real else "Held out of all solvers"
        label(x, 688, s, 19, sub)
    label(
        x0,
        738,
        (
            "Dim = below rim P10.   m7 = prediction ≥ 128.   Both are proxies. No ground truth is available for this gap."
            if real
            else "Distances in voxels across all hidden nodes.   >4 counts nodes with a Euclidean error greater than four voxels."
        ),
        19,
        text,
    )
    label(
        x0,
        769,
        "CT and segments © Vesuvius Challenge   /   CC BY-NC 4.0   /   Cropped, resampled and annotated"
        + ("" if real else "   /   ATLAS-15k geometry by Samir Lerognon"),
        16,
        sub,
    )
    out.save(path)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("out", type=Path)
    a = ap.parse_args()
    a.out.mkdir(exist_ok=True)
    for name, item in zip(
        ["fibers", "notch", "compression", "bend", "holdout", "miss"],
        json.loads((DATA / "gallery.json").read_text()),
    ):
        panel(item, a.out / (name + ".png"))
