# PlyStitch 0.2

**Follow a papyrus sheet through a gap in the original CT. Keep only the knots you trust.**

PlyStitch runs on a CPU and writes a new tifxyz segment. It works with one mesh or a directory of meshes. Open [review.html](review.html) after extracting the ZIP to try all 23 cases offline. Leave the adjacent `slices/` directory in place.

![PHerc0814 gap 12, the open grid, five repairs and matched sections](figures/fibers.png)

On PHerc0814, compare the dark oval in Koiter with the fibers in the last column. Now switch to **Native knots**. For this opening the new dense repair has 111 fewer dark samples than v0.1, yet the native reconstruction has four more. That's why I put both views in the review.

## Three minutes at the scroll

1. **0:00–1:02** · Watch `Sections_v2.mp4`. The last example is a regression. The first three are openings that were already in the published meshes.
2. **1:02–2:00** · Open `QuickLook_v2.html` locally. Select **Koiter #3090** in the first example. Click **Sweep**, then pause and step through Z. Turn off **Traces** to check the scan. Try **Next hot spot** and **Native knots**. The third example has a 0.33-voxel edge. I'd leave it open.
3. **2:00–3:00** · In case four, enable **Reference** to see a bend the previous repair rounded off. In case six choose **Hidden reference** on the left and click **Largest difference**. The error gets worse there. Return to an existing opening to try **Place correction**, **Undo** and **Keep repair**.

The single-file preview has seven cases. The full review has all twelve existing openings, plus eleven masks with known answers. The video, preview and [measurement report](REPORT.md) accompany the [v0.2.0 release](https://github.com/Nanami131/PlyStitch/releases/tag/v0.2.0).

## Repair a directory

Use Python 3.12. These commands run offline once the packages are installed. Give each command a fresh output path.

```bash
python -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python batch.py review examples desk
```

Open `desk/review.html`. **Top pending gap** picks the highest queue score among the undecided openings. **Next hot spot** moves within the current repair. Coral marks low CT signal or unusual edge length. Gold marks displacement from the geometry seed. A bright line alone cannot identify a winding.

Click **Keep repair** or **Leave open**, then **Next pending**. Edits stay in this tab as you switch cases. A new edit clears the decision for that case. **Save review** downloads the decisions and the kept surfaces together. Use **Resume review** on a fresh copy of the same page to continue. Only kept repairs carry geometry. To write new segment copies, use the actual path of the saved file.

```bash
python batch.py apply examples ~/Downloads/review.json copies
```

Open the new tifxyz directories under `copies/` in your processing pipeline. [The villa reader](https://github.com/ScrollPrize/villa/tree/583a11aa0c5ccdb2b9bc2a772b2a6bb52c100519/spiral-fitting) reads both full grids and dense patches. Check `copies/receipt.json` for the exact segment paths, accepted IDs, changed counts and grid hashes. A segment with no kept repair produces no copy. Source files stay untouched. A failed merge leaves no partial batch.

The bundled collection has registered CT for 12 of 36 eligible components. See `desk/queue.json` for every ready, missing or rejected entry. The review is local. There's no service to start.

## Bring your own geometry

- Pass a single tifxyz directory or a root with `*.tifxyz` subdirectories. Each segment needs a geometry-only `meta.json`, `x.tif`, `y.tif`, `z.tif`. Planes are finite float32. Missing XYZ must be exactly (−1, −1, −1). Supported scales are [0.5, 0.5] and [0.05, 0.05]. Keep masks, winding labels and other sidecars separate.
- For per-segment CT, place a sibling `ct/` directory beside each `source.tifxyz`. Supply `<hole>.npz` files containing a registered uint8 ZYX array named `vol` and its integer ZYX voxel `origin`. A registered level-0 Zarr v2 array can also be used. Pass `--ct /path/to/scan.zarr/0` for a common volume. Use a shared scan only for segments in that frame. Public HTTPS Zarr requires network access. Bounds checks cannot distinguish two different scans in the same frame.
- Run `python ply.py scan segment.tifxyz` to find supported IDs. The scan skips open, clustered, oversized or irregularly spaced components. [Exact limits](surface.py) include a maximum of 6,000 missing dense sites. In a coarse mesh the review subdivides cells tenfold. The merged copy keeps only the original knot spacing.

```bash
s=examples/20250919125302
python batch.py review "$s/source.tifxyz" single --holes 2 7 15
python batch.py apply "$s/source.tifxyz" ~/Downloads/review.json selected
```

For the original single-repair workflow use `python ply.py preview "$s/source.tifxyz" "$s/ct" inspect 2 7 15`. Click **Save merge file** on an existing opening and run `python ply.py merge "$s/source.tifxyz" new.tifxyz ~/Downloads/source.tifxyz-2.json`. **Download patch** instead gives a dense local grid. Extract the ZIP before loading it.

## Recompute and inspect

```bash
python demo.py
python audit.py
python replay.py
```

The demo solves gap 12, writes 31 knots into a parent copy and checks the other 259,045 sites. It also solves two masks with withheld XYZ. The short replay checks 11 gallery masks. Unpack the unchanged `CT-replay.zip` in this directory and add `--all` for 252 cases.

| Fixed set | v0.1 RMSE / >4 | v0.2 RMSE / >4 |
|---|---:|---:|
| 200 development masks | 0.728 / 315 | **0.680 / 221** |
| 40 original holdout masks | 0.666 / 22 | **0.606 / 9** |
| 12 transferred openings | 1.516 / 1,871 | **1.146 / 350** |

On the twelve real openings the fraction below rim P10 fell from 8.65% to 5.38% on dense proposals and from 9.64% to 9.03% after native resampling. On seven openings, dense m7 agreement rose from 47.86% to 54.32%. These are inspection signals. True interior XYZ is unknown.

[Full results and failures](REPORT.md) · [Reproduction and algorithm](REPRODUCE.md) · [Solver](stitch.py) · [Per-scroll scores](study/by_scroll.csv) · [Native diagnostics](study/support.csv)

Code is [MIT licensed](LICENSE), with [RimFit](RIMFIT-LICENSE) and [ATLAS-15k](ATLAS-LICENSE) notices retained. The [Vesuvius Challenge data](https://scrollprize.org/data), segment crops, predictions and derived views retain [CC BY-NC 4.0](CT-LICENSE.txt). ATLAS-15k geometry is by Samir Lerognon (Qualzz20). I cropped, resampled, fitted and annotated these surfaces.
