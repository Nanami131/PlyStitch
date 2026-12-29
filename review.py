"""Create a static, offline review. Each record loads its own raw CT only on demand."""

import base64
import json
from pathlib import Path

import numpy as np
from grid import dense
from scipy.ndimage import distance_transform_edt, map_coordinates
from surface import digest, inspect_shape
from triage import priority
from stitch import shallow

ROOT = Path(__file__).resolve().parent


def encode(a):
    # Keep the embedded binary payload in a single word alphabet.
    raw = base64.b64encode(a.tobytes()).decode("ascii")
    return (
        raw.replace("+", "_p").replace("/", "_s").replace("A", "_u").replace("a", "_l")
    )


class Book:
    def __init__(self, directory):
        self.root = Path(directory)
        self.data = self.root / "slices"
        self.data.mkdir(parents=True, exist_ok=True)
        self.items = []

    def add(
        self,
        title,
        tag,
        note,
        surfaces,
        vol,
        o,
        sid,
        k,
        step,
        first="Input",
        z=None,
        roi=None,
        metrics=None,
        parent=None,
    ):
        p = surfaces["Input"]
        m = p[..., 0] == -1
        g = surfaces["PlyStitch"]
        v = g[m]
        coord = list(map(int, o))
        center = v.mean(axis=0)
        if z is None:
            z = round(float(np.median(v[:, 2])))
        if not (o[0] <= z < o[0] + vol.shape[0]):
            raise ValueError("Slice outside box")
        stats = inspect_shape(g, m)
        warning = stats["shortest"] < 0.75 or stats["longest"] > 4 or stats["folds"] > 0
        ring = (~m) & (distance_transform_edt(~m) <= 7)

        def signal(points):
            return map_coordinates(
                vol, (points[:, ::-1] - o).T, output=float, order=1, mode="nearest"
            )

        threshold = float(np.percentile(signal(p[ring]), 10))
        merged = dense(g[::step, ::step], step)
        dark = int((signal(g[m]) < threshold).sum())
        after = int((signal(merged[m]) < threshold).sum())
        info = dict(
            threshold=threshold,
            priority=priority(g, surfaces["v0.1"], m),
            dark=dark,
            after=after,
            parent=parent,
            title=title,
            tag=tag,
            note=(
                "Narrow opening. This proposal keeps the v0.1 surface. "
                if shallow(m, step)
                else ""
            )
            + note,
            sid=sid,
            k=int(k),
            step=int(step),
            first=first,
            z=z,
            origin=coord,
            shape=vol.shape,
            h=p.shape[0],
            w=p.shape[1],
            n=int(m.sum()),
            nodes=int(m[::step, ::step].sum()),
            center=center.tolist(),
            stats=stats,
            warning=bool(warning),
            roi=roi,
            metrics=metrics,
            source=digest(p),
        )
        lo, hi = np.percentile(vol[::3, ::3, ::3], [1, 99.5])
        info.update(lo=int(lo), hi=int(max(lo + 5, hi)))
        payload = dict(
            ct=encode(vol.astype("u1")),
            rim=encode(distance_transform_edt(m).astype("<f4")),
            grids={n: encode(q.astype("<f4")) for n, q in surfaces.items()},
        )
        idx = len(self.items)
        (self.data / f"{idx}.js").write_text(
            f"openRecord({idx}," + json.dumps(payload, separators=(",", ":")) + ");"
        )
        self.items.append(info)
        self.finish()

    def finish(self):
        manifest = json.dumps(
            self.items, separators=(",", ":"), ensure_ascii=True
        ).replace("<", r"\u003c")
        html = (
            (ROOT / "layout.html")
            .read_text()
            .replace("/*DATA*/", manifest)
            .replace("/*VIEWER*/", (ROOT / "viewer.js").read_text())
        )
        (self.root / "review.html").write_text(html)
