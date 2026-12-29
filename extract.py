"""Deterministic 72x72 real crops. Exclude flagged rows. No quality filtering."""

import pathlib
import sys

import numpy as np
import pyarrow.parquet as pq

for path in sys.argv[1:]:
    crops = []
    ids = []
    origins = []
    scans = []
    file = pathlib.Path(path)
    for batch in pq.ParquetFile(file).iter_batches(batch_size=8):
        for row in range(len(batch)):
            if not batch["3DINK_PRIZE_ALLOWED"][row].as_py():
                continue

            def array(key):
                a = batch[key][row].values
                return a.flatten().to_numpy().reshape(len(a), -1)

            x = array("x")
            h, w = x.shape
            taken = False
            for fr, fc in [
                (0.5, 0.5),
                (0.35, 0.5),
                (0.65, 0.5),
                (0.5, 0.35),
                (0.5, 0.65),
            ]:
                i, j = int(h * fr) - 36, int(w * fc) - 36
                if min(i, j) < 0 or i + 72 > h or j + 72 > w:
                    continue
                roi = np.s_[i : i + 72, j : j + 72]
                if not (x[roi] >= 0).all():
                    continue
                xyz = np.stack([x[roi], array("y")[roi], array("z")[roi]], axis=-1)
                if not np.isfinite(xyz).all():
                    continue
                ids.append(batch["id"][row].as_py())
                scans.append(batch["scan"][row].as_py())
                origins.append((i, j))
                crops.append(xyz)
                break
    print(file, len(crops), sorted(set(k.split("-")[0] for k in ids)), flush=True)
    np.savez_compressed(
        file.with_suffix(".npz"), ids=ids, crops=crops, origins=origins, scans=scans
    )
