"""Compare the official spiral fitter's load_tifxyz result against the original float grid."""

import sys
from pathlib import Path

import numpy as np
from surface import read


def check(path, loader):
    x, step = read(path)
    patch = loader(str(path))
    assert np.array_equal(x[..., ::-1], patch.zyxs.cpu().numpy())
    assert np.allclose(patch.scale.cpu().numpy(), [0.5 / step] * 2)
    print(
        path.name,
        x.shape,
        int(len(patch.valid_quad_indices)),
        "valid faces",
        flush=True,
    )


if __name__ == "__main__":
    sys.path.insert(0, str(Path(sys.argv[1]).resolve()))
    from tifxyz import load_tifxyz

    for p in sys.argv[2:]:
        check(Path(p), load_tifxyz)
