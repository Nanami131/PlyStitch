"""Lift existing gap masks without resizing, and apply them to separate ATLAS patches."""

from pathlib import Path

import numpy as np
from grid import dense, locate
from surface import read

ROOT = Path(__file__).resolve().parent


def extract(path, dst):
    import pyarrow.parquet as pq

    crops = np.load(ROOT / "study/test13.npz")
    used = list(zip([s.split("-")[0] for s in crops["ids"]], crops["crops"][:, 36, 36]))
    seen = set(crops["ids"])
    todo = list(
        sorted(
            (f.parent.parent.name, int(f.stem))
            for f in (ROOT / "examples").glob("*/ct/*.npz")
        )
    )
    count = len(todo)
    for batch in pq.ParquetFile(path).iter_batches(batch_size=8):
        for i in range(len(batch)):
            name = batch["id"][i].as_py()
            if name in seen or not batch["3DINK_PRIZE_ALLOWED"][i].as_py():
                continue
            if not todo:
                return
            roll = name.split("-")[0]
            if roll != ("PHerc0846B" if len(todo) > count // 2 else "PHerc1203"):
                continue
            sid, k = todo[0]
            mesh, step = read(ROOT / "examples" / sid / "source.tifxyz")
            q = dense(mesh[dict(locate(mesh))[k]], step)
            h, w = q.shape[:2]

            def channel(a):
                t = batch[a][i].values
                return t.flatten().to_numpy().reshape(len(t), -1)

            x = channel("x")
            r = (len(x) - h) // 2
            c = (x.shape[1] - w) // 2
            if r < 0 or c < 0:
                continue
            y = np.stack([channel(a)[r : r + h, c : c + w] for a in "xyz"], axis=-1)
            if not np.isfinite(y).all() or (y < 0).any():
                continue
            center = y[h // 2, w // 2]
            if any(s == roll and np.linalg.norm(v - center) < 250 for s, v in used):
                continue
            used.append((roll, center))
            index = count - len(todo)
            np.savez_compressed(
                dst / f"outline{index}.npz",
                x=y,
                m=q[..., 0] < 0,
                name=name,
                scan=batch["scan"][i].as_py(),
                sid=sid,
                k=k,
                rc=[r, c],
            )
            print(index, sid, k, name, h, w, flush=True)
            todo.pop(0)
    if todo:
        raise ValueError(todo)


if __name__ == "__main__":
    import sys

    extract(sys.argv[1], Path(sys.argv[2]))
