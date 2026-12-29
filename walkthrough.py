"""Render matched level-0 sections from the gallery data. Requires ffmpeg with libx264."""

import argparse
import json
import subprocess
from functools import lru_cache
from pathlib import Path

import numpy as np
from gallery import DATA, SOURCES, hidden, natural
from panels import face_samples, trace
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import distance_transform_edt, map_coordinates

W, H, FPS = 1920, 1080, 12
INK, SUB, PAPER, RULE = "#10171d", "#aec1cb", "#f5f1e8", "#354449"
TEAL, GOLD, PINK = "#79f3cc", "#ffc378", "#ff86b9"
CREDIT = "Level-0 CT & segments  /  Vesuvius Challenge  ·  CC BY-NC 4.0  ·  Cropped and annotated      /      ATLAS-15k geometry  ·  Samir Lerognon"
SCENES = [
    (
        0,
        "Koiter",
        "Follow the fibers across the opening.",
        "Watch the dark oval on the upper surface. Check the same section below.",
    ),
    (
        1,
        "v0.1",
        "Look under the notch.",
        "The green trace skirts the dark band. Check the abrupt turn on the right.",
    ),
    (
        2,
        "v0.1",
        "I would leave this one open.",
        "The shortest edge is just 0.33 voxels. Even strong m7 support can point to the wrong winding.",
    ),
    (
        3,
        "v0.1",
        "A tight bend comes back into view.",
        "The old trace rounds off the turn. Pink dashes show the withheld sheet. The largest miss is still 3.98 voxels.",
    ),
    (
        4,
        "v0.1",
        "Revisit the holdout failure.",
        "All 14 large errors disappear on this disk. Koiter still has lower squared error here.",
    ),
    (
        5,
        "v0.1",
        "A repair that got worse.",
        "Look where the green trace parts from the pink dashes. Twenty more nodes cross the four-voxel threshold.",
    ),
]


@lru_cache(None)
def font(size, weight):
    name = "DejaVuSansMono.ttf" if weight == "Mono" else f"Lato-{weight}.ttf"
    try:
        return ImageFont.truetype(name, size)
    except OSError:
        return ImageFont.truetype("DejaVuSans.ttf", size)


def put(im, x, y, s, n=26, color=PAPER, weight="Regular", limit=None):
    pen = ImageDraw.Draw(im)
    while limit and pen.textlength(s, font=font(n, weight)) > limit:
        n -= 1
    pen.text((x, y), s, font=font(n, weight), fill=color, anchor="lt")


def base(section):
    im = Image.new("RGB", (W, H), INK)
    pen = ImageDraw.Draw(im)
    for y, x in [(32, 58), (44, 58), (56, 58)]:
        pen.line(
            [(x, y), (x + 14, y - 5), (x + 30, y), (x + 44, y - 5)], fill=TEAL, width=4
        )
    put(im, 122, 27, "PlyStitch", 36, PAPER, "Black")
    put(im, 297, 34, "0.2", 24, TEAL, "Mono")
    put(im, 395, 34, section, 22, SUB, "Mono")
    pen.line((58, 83, 1862, 83), fill=RULE, width=2)
    put(im, 58, 1030, CREDIT, 19, SUB)
    return im


def chapter(number):
    index, first, headline, caption = SCENES[number]
    sid, k, _, initial, _ = json.loads((DATA / "gallery.json").read_text())[index]
    actual = isinstance(sid, str)
    if actual:
        grids, (vol, origin), _, _, stats, _ = natural(sid, k)
        roll = SOURCES[sid]["mesh"].split("/")[3]
        source = f"{roll}   /   {sid}   /   GAP {k}"
    else:
        title, grids, (vol, origin), stats = hidden(sid, k)
        source = f"{title.split('-')[0]}   /   HIDDEN XYZ   /   {sid}-{k}"
    m = grids["Input"][..., 0] < 0
    old, new = grids[first], grids["PlyStitch"]
    if actual:
        location = new[m].mean(0)
        mid = initial or int(np.median(new[m, 2]).round())
    else:
        target = old if index != 5 else new
        distances = np.linalg.norm((target - grids["Reference"])[m], axis=-1)
        location = target[m][distances.argmax()]
        mid = int(location[2].round())
    lo, hi = np.percentile(vol[::3, ::3, ::3], [1, 99.5])

    def ct(values):
        return Image.fromarray(
            np.clip(5 + 245 * (values.astype(float) - lo) / (hi - lo), 0, 255).astype(
                "u1"
            )
        ).convert("RGB")

    im = base(f"0{number+1} / 06      {source}")
    put(im, 58, 109, headline, 51, PAPER, "Black")
    put(im, 58, 177, caption, 28, SUB, limit=1760)
    left, side, top, xct, width = 58, 322, 261, 414, 998
    put(im, left, 227, "SURFACE   /   GAP IN DOTS", 19, SUB, "Mono")
    put(im, xct, 227, "XY SECTION   /   SAME WINDOW & SCALE", 19, SUB, "Mono")
    put(im, 1458, 227, "EXISTING GAP" if actual else "WITHHELD PATCH", 19, SUB, "Mono")
    bands = []
    for j, (method, color) in enumerate(((first, GOLD), ("PlyStitch", TEAL))):
        y = top + j * (side + 23)
        q, valid, factor = face_samples(grids[method], side)
        values = map_coordinates(
            vol, (q[..., ::-1] - origin).transpose(2, 0, 1), order=1, output=float
        )
        tile = ct(values)
        tile.paste((5, 9, 12), mask=Image.fromarray(~valid))
        pen = ImageDraw.Draw(tile)
        for b, a in np.argwhere(distance_transform_edt(m) == 1)[::2]:
            u, v = (np.array([a, b]) - (np.array(m.shape[::-1]) - 1) / 2) * factor + (
                side - 1
            ) / 2
            pen.ellipse((u - 1.1, v - 1.1, u + 1.1, v + 1.1), fill=GOLD)
        im.paste(tile, (left, y))
        bands.append((y, q[..., 2], valid, grids[method], color))
        pen = ImageDraw.Draw(im)
        pen.rectangle((1440, y, 1862, y + side - 1), fill="#19242b")
        pen.rectangle((1440, y, 1445, y + side - 1), fill=color)
        name = {
            "v0.1": "PlyStitch 0.1",
            "Koiter": "Koiter #3090",
            "PlyStitch": "PlyStitch 0.2",
        }[method]
        put(im, 1472, y + 30, name, 33, color, "Black")
        a = stats[method]
        if actual:
            big = f"{a['dark']:.2f}%"
            bottom = (
                f"m7 support   {a['m7']:.1f}%"
                if a["m7"] is not None
                else f"{m.sum():,} proposed nodes"
            )
        else:
            big = str(a["gt4"])
            bottom = f"RMSE    {a['rmse']:.3f} vx"
        put(im, 1472, y + 92, big, 75, PAPER, "Black")
        put(
            im, 1473, y + 181, "below rim P10" if actual else "nodes over 4 vx", 28, SUB
        )
        pen.line((1473, y + 237, 1830, y + 237), fill=RULE, width=2)
        put(im, 1473, y + 262, bottom, 24, PAPER, "Bold")
    put(im, 58, 962, "White line   /   current Z", 23, PAPER, "Bold")
    legend = (
        "Dark samples and m7 ≥ 128 measure support. Neither identifies a winding."
        if actual
        else "Pink dashes   /   withheld XYZ. All errors use full 3D distance."
    )
    put(im, 414, 962, legend, 23, SUB if actual else PINK, "Bold", limit=1040)
    put(im, 1532, 962, "Scale bar   /   10 vx", 22, SUB, "Mono")
    zoom = 6 if actual else 8
    yy, xx = np.indices((side, width))
    focus = location[:2].astype(float)
    segments = trace(new, mid)
    if actual and len(segments):
        focus[1] = np.median(segments[..., 1])
    corner = focus - np.array([width, side]) / (2 * zoom)
    for j, size in enumerate([width, side]):
        low = origin[2 - j]
        high = low + vol.shape[2 - j] - 1 - size / zoom
        if high >= low:
            corner[j] = np.clip(corner[j], low, high)
    ij = [yy / zoom + corner[1] - origin[1], xx / zoom + corner[0] - origin[2]]

    def draw(depth):
        frame = im.copy()
        put(frame, 1670, 32, f"Z  {depth:05d}", 25, TEAL, "Mono")
        section = ct(map_coordinates(vol[depth - origin[0]], ij, order=1, output=float))
        for y, zmap, valid, grid, color in bands:
            strip = (np.abs(zmap - depth) < 0.4) & valid
            frame.paste(
                "white", (left, y, left + side, y + side), Image.fromarray(strip)
            )
            tile = section.copy()
            p = ImageDraw.Draw(tile)
            for line in trace(grid, depth):
                xy = tuple(((line - corner) * zoom).ravel())
                p.line(xy, fill="#071314", width=5)
                p.line(xy, fill=color, width=3)
            if not actual:
                for line in trace(grids["Reference"], depth)[::2]:
                    p.line(tuple(((line - corner) * zoom).ravel()), fill=PINK, width=3)
            p.line((26, side - 25, 26 + 10 * zoom, side - 25), fill="white", width=5)
            frame.paste(tile, (xct, y))
        return frame

    for offset in range(-18, 19):
        img = draw(mid + offset)
        yield img, 24 if offset == 0 else 9 if abs(offset) == 18 else 2


def ending():
    im = base("REPLAY    /    PLYSTITCH 0.1  →  0.2")
    put(
        im,
        58,
        130,
        "Check the surface before writing a single knot.",
        60,
        PAPER,
        "Black",
    )
    put(im, 58, 242, "Hidden nodes more than four voxels from the reference", 32, SUB)
    for j, (title, before, after, metric) in enumerate(
        [
            ("200 masks", "315", "221", "0.728 → 0.680"),
            ("40 holdout masks", "22", "9", "0.666 → 0.606"),
            ("12 transferred outlines", "1,871", "350", "1.516 → 1.146"),
        ]
    ):
        x = 58 + 608 * j
        p = ImageDraw.Draw(im)
        p.rectangle((x, 330, x + 585, 659), fill="#19242b")
        put(im, x + 28, 367, title, 32, PAPER, "Bold")
        put(im, x + 28, 444, before + "  →  " + after, 64, TEAL, "Black")
        put(im, x + 28, 570, "RMSE   " + metric + "  vx", 23, SUB, "Mono")
    put(
        im,
        58,
        738,
        "Open QuickLook_v2.html    →    Next hot spot    →    Native knots",
        43,
        PAPER,
        "Bold",
    )
    put(
        im,
        58,
        829,
        "Keep only the repairs you trust. Save the review and apply it to a new tifxyz copy.",
        32,
        SUB,
    )
    put(im, 58, 921, "github.com/Nanami131/PlyStitch", 27, TEAL, "Mono")
    return im


def frames():
    for i in range(len(SCENES)):
        yield from chapter(i)
    yield ending(), FPS * 7


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--stills", action="store_true")
    args = parser.parse_args()
    if args.stills:
        args.output.mkdir(exist_ok=True)
        for i in range(len(SCENES)):
            for j, (image, _) in enumerate(chapter(i)):
                if j in (0, 18, 36):
                    image.save(args.output / f"{i}-{j}.png")
        ending().save(args.output / "end.png")
    else:
        cmd = [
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
            str(FPS),
            "-i",
            "-",
            "-an",
            "-pix_fmt",
            "yuv420p",
            "-c:v",
            "libx264",
            "-threads",
            "4",
            "-crf",
            "16",
            "-preset",
            "veryfast",
            "-movflags",
            "+faststart",
            str(args.output),
        ]
        with subprocess.Popen(cmd, stdin=subprocess.PIPE) as process:
            for image, repeat in frames():
                raw = image.tobytes()
                for _ in range(repeat):
                    process.stdin.write(raw)
            process.stdin.close()
            if process.wait():
                raise RuntimeError("ffmpeg failed")
