import sys

import numpy as np

d = np.load(sys.argv[1])
sel = np.linspace(25, len(d["ids"]) - 1, 40, dtype=int)
np.savez_compressed(sys.argv[2], **{k: d[k][sel] for k in d.files}, index=sel)
