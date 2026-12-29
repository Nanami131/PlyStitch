"""Render a matched CT fly-through with ffmpeg from the six numerical plate datasets."""

import argparse
import json
import subprocess
from pathlib import Path

import numpy as np
from gallery import DATA, SOURCES, hidden, natural
from panels import face_samples, font, trace
from PIL import Image, ImageDraw
from scipy.ndimage import distance_transform_edt, map_coordinates

W, H = 1600, 916
bg = "#0a1117"
primary = "#e6eeee"
muted = "#a6becb"
mint = "#79ffce"
gold = "#ffc476"
pink = "#ff90bf"
side = 300
gap = 14
left = 22


def label(img, x, y, s, n=22, c=primary, bold=False):
    ImageDraw.Draw(img).text((x, y), s, fill=c, font=font(n, bold))


def sequence(item, number, caption):
    sid, k, _, z, _ = item
    actual = isinstance(sid, str)
    if actual:
        grids, (vol, o), _, _, stats, _ = natural(sid, k)
        title = f"{SOURCES[sid]['mesh'].split('/')[3]}    /    {sid}    /    gap {k}"
    else:
        name, grids, (vol, o), stats = hidden(sid, k)
        title = f"{name.split('-')[0]}    /    hidden XYZ    /    {sid}-{k}"
    m = grids["Input"][..., 0] < 0
    mid = grids["PlyStitch"][m].mean(0)
    if z is None:
        z = round(float(np.median(grids["PlyStitch"][m, 2])))
    lo, hi = np.percentile(vol[::3, ::3, ::3], [1, 99.5])

    def display(v):
        return Image.fromarray(
            np.clip((v.astype(float) - lo) * 245 / (hi - lo) + 5, 0, 255).astype(
                np.uint8
            )
        ).convert("RGB")

    methods = [
        "Input" if actual else "Reference",
        "main",
        "Koiter",
        "RimFit",
        "PlyStitch",
    ]
    base = Image.new("RGB", (W, H), bg)
    label(base, left, 18, "PlyStitch", 33, mint, True)
    label(base, 225, 18, title, 31, primary, True)
    label(base, 1450, 24, f"0{number}  /  05", 23, muted)
    label(base, left, 76, caption, 24)
    label(
        base,
        left,
        120,
        "SURFACE    /    Dots mark the opening. The thin white line follows the current section.",
        19,
        muted,
    )
    tags = [
        "Open gap" if actual else "Withheld surface",
        "VC main",
        "Koiter #3090",
        "RimFit",
        "PlyStitch",
    ]
    bands = []
    for j, method in enumerate(methods):
        x = left + j * (side + gap)
        col = mint if j == 4 else pink if method == "Reference" else gold
        label(base, x, 160, tags[j], 24, col, True)
        q, good, f = face_samples(grids[method], side)
        v = map_coordinates(
            vol, (q[..., ::-1] - o).transpose(2, 0, 1), order=1, output=float
        )
        tile = display(v)
        tile.paste((3, 7, 10), mask=Image.fromarray(~good))
        draw = ImageDraw.Draw(tile)
        for a, b in np.argwhere(distance_transform_edt(m) == 1)[::2]:
            u, v = (np.array([b, a]) - (np.array(m.shape[::-1]) - 1) / 2) * f + (
                side - 1
            ) / 2
            draw.ellipse((u - 1, v - 1, u + 1, v + 1), fill=gold)
        base.paste(tile, (x, 202))
        bands.append((x, method, col, q[..., 2], good))
        if method in stats:
            a = stats[method]
            if actual:
                tag = f"Dim   {a['dark']:.1f}%"
                if a["m7"] is not None:
                    tag += f"     m7   {a['m7']:.1f}%"
            else:
                tag = f"RMSE   {a['rmse']:.2f}     >4   {a['gt4']}"
        else:
            tag = "Observed knots only" if actual else "Reference only"
        label(base, x, 775, tag, 20, muted)
    legend = (
        "Dim = below rim P10.   m7 = prediction ≥128.   Neither proxy identifies the winding."
        if actual
        else "Magenta dashes show withheld XYZ.   >4 counts nodes missing the reference by more than four voxels."
    )
    label(base, left, 819, legend, 20)
    label(
        base,
        left,
        865,
        "CT and segments   /   Vesuvius Challenge   ·   CC BY-NC 4.0   ·   Cropped and annotated   /   ATLAS-15k geometry by Samir Lerognon",
        17,
        muted,
    )
    height = 207
    zoom = 2.6
    Y, X = np.indices((height, side))
    center = mid[:2].copy()
    pts = trace(grids["PlyStitch"], z)
    if len(pts):
        center[1] = np.median(pts[..., 1])
    top = center - [side / zoom / 2, height / zoom / 2]
    for n, d in enumerate(
        [-20] * 8 + list(range(-20, 0)) + [0] * 14 + list(range(1, 21)) + [20] * 8
    ):
        img = base.copy()
        depth = z + d
        label(
            img,
            left,
            518,
            f"XY    /    Z {depth}      •      Same scan and field of view      /      White bar   10 voxels",
            20,
            muted,
        )
        section = map_coordinates(
            vol[depth - o[0]],
            [Y / zoom + top[1] - o[1], X / zoom + top[0] - o[2]],
            order=0,
        )
        view = display(section)
        for x, method, col, zmap, good in bands:
            mask = (np.abs(zmap - depth) < 0.37) & good
            img.paste(
                (247, 250, 255), (x, 202, x + side, 202 + side), Image.fromarray(mask)
            )
            tile = view.copy()
            draw = ImageDraw.Draw(tile)
            for seg in trace(grids[method], depth):
                draw.line(tuple(((seg - top) * zoom).ravel()), fill=col, width=2)
            if not actual and method != "Reference":
                for seg in trace(grids["Reference"], depth)[::3]:
                    draw.line(tuple(((seg - top) * zoom).ravel()), fill=pink, width=2)
            draw.line(
                (14, height - 14, 14 + zoom * 10, height - 14), fill="white", width=3
            )
            img.paste(tile, (x, 557))
        ImageDraw.Draw(img).line(
            (0, H - 3, int(W * ((number - 1) * 70 + n + 1) / 350), H - 3),
            width=5,
            fill=mint,
        )
        yield img


def frames():
    examples = json.loads((DATA / "gallery.json").read_text())
    scenes = [
        (
            1,
            "Follow the horizontal fibers into Koiter’s dark oval. RimFit has more m7 support here.",
        ),
        (
            0,
            "Watch the notch beneath the sheet. Follow each trace across the air pocket.",
        ),
        (
            2,
            "Leave this one open. A compressed grid and a dark streak make the repair hard to trust.",
        ),
        (
            4,
            "New scroll. The reference was hidden from every solver. Koiter has 50 large errors here.",
        ),
        (
            5,
            "A loss on the same scroll. PlyStitch has 14 large errors here. Koiter and RimFit have none.",
        ),
    ]
    for i, (j, caption) in enumerate(scenes, 1):
        yield from sequence(examples[j], i, caption)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("output", type=Path)
    args = p.parse_args()
    command = [
        "ffmpeg",
        "-loglevel",
        "error",
        "-n",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-s",
        f"{W}x{H}",
        "-r",
        "10",
        "-i",
        "-",
        "-an",
        "-pix_fmt",
        "yuv420p",
        "-c:v",
        "libx264",
        "-threads",
        "3",
        "-crf",
        "16",
        "-preset",
        "veryfast",
        "-movflags",
        "+faststart",
        str(args.output),
    ]
    with subprocess.Popen(command, stdin=subprocess.PIPE) as process:
        for image in frames():
            process.stdin.write(image.tobytes())
        process.stdin.close()
        if process.wait():
            raise RuntimeError("ffmpeg failed")
