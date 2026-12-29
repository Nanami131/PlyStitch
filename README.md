# PlyStitch

Repair a gap in a papyrus mesh, follow the proposed sheet through the original CT, then save just the knots you want to keep.

A smooth patch can cross the air gap between two windings. I use the way the surrounding papyrus bends, the normal intensity profiles along the rim and the local slope of the CT layers to decide where the sheet should go. All observed coordinates stay fixed. The output is a new tifxyz mesh. No GPU, pretrained model or server is needed for the included examples.

![PHerc0814, existing gap 12, six surface views and the same XY section](figures/fibers.png)

**Look at the center of PHerc0814 above.** The Koiter patch cuts through a dark oval. The horizontal structure continues into the repair on the right. RimFit has more support from a separate surface predictor here. Scroll through the surrounding CT before deciding which trace to keep.

## Try it in three minutes

The release includes **Sections.mp4**, a 35-second sweep through five cases. Each pass shows 41 successive CT sections at a fixed window. The first three openings already existed. The last two have withheld XYZ.

1. Extract the archive and open [review.html](review.html) locally. Keep the `slices` directory beside it. The first two cases are real openings in published segment grids. Click **Show input** to see exactly what was missing. Select **Koiter #3090** and click **Largest difference** to jump to the patch of greatest disagreement.
2. Step through Z with **− / +**. Uncheck **Traces** for the unmarked CT. Click a point on the surface strip to follow its grid location. Switch to **Preview native merge** to see how much detail survives on the coarser parent grid. The third case is one I would leave open.
3. Return to the first case. With native preview off, choose **Place correction** and click within seven voxels of the green trace inside the gap on the right. Check adjacent sections, try **Undo**, then download the dense patch or save a merge file. Changing cases discards unsaved edits. For a test with known answers, go to cases five and six and check **Reference**. The second of these is a loss. Select **Hidden reference** in the left menu, then **Largest difference** to jump straight to the worst error.

The first six cases also fit in a single offline file, `QuickLook.html`, available with the release. GitHub's file preview will show the HTML source. Download the file to run it. [Still images](figures/) are available without scripting.

## Recompute a real repair

From the project root, using Python 3.12 on Linux, macOS or a compatible shell, run the commands below. I tested Linux x86-64. Use a new output directory on each run.

```bash
python -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python demo.py
```

This solves PHerc0814 gap 12 again from the bundled source and CT, writes a dense patch and a trial full segment, and replays two withheld surfaces on PHerc1203. Open `demo/review.html`. Expect 31 filled native nodes, 259,045 unchanged, then 0 and 14 errors above four voxels on the two hidden disks. The default comparison surfaces for VC main and Koiter in the gallery come from saved C++ runs. [Reproduction instructions](REPRODUCE.md) include rebuilding both.

## Repair another segment

```bash
s=examples/20250919125302
python ply.py scan "$s/source.tifxyz"
python ply.py preview "$s/source.tifxyz" "$s/ct" inspect 2 7 15
```

Open `inspect/review.html`. Choose the proposal for hole 2, inspect and edit it, and click **Save merge file**. Pass the actual downloaded path, for example

```bash
python ply.py merge "$s/source.tifxyz" reviewed.tifxyz ~/Downloads/source.tifxyz-2.json
```

- **Scan** lists supported isolated, enclosed 8-connected components. The numbers are component IDs in the original grid. The example CT directory covers the three IDs above. For your own inputs use a local Zarr v2 level-0 array directory, a public HTTPS URL ending in `.zarr/0` for the same registered scan, or a directory with `<hole>.npz` per hole containing a uint8 ZYX array `vol` and its integer ZYX voxel `origin`. Verify registration yourself. Bounds checks cannot identify the wrong scan.
- **Preview** expects a standalone tifxyz directory with `meta.json` and three float32 TIFF planes. Each absent point is (−1, −1, −1). Supported scales are [0.5, 0.5] and [0.05, 0.05]. Grids with masks, winding labels or other sidecars require separate handling. The dense patch has about two voxels between neighbors. The scanner skips large, open, tightly clustered and irregularly spaced holes. See [surface.py](surface.py) for exact limits.
- **Merge** accepts one or more saved JSON files for that source. It checks each input neighborhood, coordinates, local edge lengths and face orientations. It writes a fresh geometry-only segment with a new UUID and bounding box. Only selected missing native knots are replaced. Review this copy before using it downstream. The ZIP download instead contains a standalone dense patch. Unzip before loading it. No original file is overwritten.

I checked all 21 exported patches and six merged segments with the [villa spiral-fitting reader](https://github.com/ScrollPrize/villa/tree/583a11aa0c5ccdb2b9bc2a772b2a6bb52c100519/spiral-fitting). The review script was exercised in Node with in-memory controls. Interactive browser behavior and the VC3D desktop GUI still need a human trial.

## How far does it move the surface?

I hid parts of intact [ATLAS-15k](https://huggingface.co/datasets/Qualzz20/ATLAS-15k) meshes and kept the real scan visible. Each entry below gives **pooled XYZ RMSE in voxels / count above 4 voxels**. I used the first set for development, then froze the solver before the two new scrolls. The third test reuses those two scrolls with different crops and the exact outlines of the twelve existing gaps. The three tests stay separate.

| Method | 200 masks · 13 scrolls | 40 masks · 2 new scrolls | 12 full-size outlines |
|---|---:|---:|---:|
| Hidden nodes | 206,500 | 41,300 | 55,162 |
| VC main | 1.700 / 8,143 | 1.713 / 2,098 | 2.997 / 9,247 |
| [Koiter #3090](https://github.com/ScrollPrize/villa/pull/3090) | 1.009 / 1,225 | 0.898 / 64 | 2.546 / 7,114 |
| RimFit | 0.938 / 1,620 | 0.859 / 39 | 2.283 / 5,581 |
| Koiter + RimFit | 0.913 / 1,362 | 0.801 / 32 | 2.437 / 6,282 |
| **PlyStitch** | **0.728 / 315** | **0.666 / 22** | **1.516 / 1,871** |

With only the directional bend seed, the three results are 0.958 / 935, 0.887 / 30 and 1.881 / 3,361. The full update improves on the seed in each test.

On the new scrolls PlyStitch has lower squared error than Koiter in 29 of 40 cases and than RimFit in 24. Its worst individual error is **5.004 voxels**, higher than Koiter's 4.913 and RimFit's 4.976. Fourteen of the 22 large errors come from one disk. The comparison on that disk is below. [See a holdout win](figures/holdout.png) and [a difficult bend](figures/bend.png).

![A holdout failure on PHerc1203](figures/miss.png)

**What gets written back?** I repeated the outline test after discarding nine of every ten samples along each grid axis, including around the rim. Among 406 hidden native knots, 23 errors exceeded four voxels for PlyStitch and 70 for RimFit. Reinterpolating the saved knots over the original 55,162 hidden locations gave RMSE 1.632 and 2.366 respectively. This is a simulation of a coarse merge on known geometry.

## Existing gaps in six published meshes

![A second real opening on PHerc0009B](figures/notch.png)

These gaps already existed in the source grids. I selected twelve enclosed openings on PHerc0009B and PHerc0814. They could include intentionally untraced regions or physical breaks. **No true XYZ is available inside them.** All methods received the same lifted rim. The two diagnostics below often disagree.

| Diagnostic | VC main | Koiter | RimFit | Koiter + RimFit | Bend only | PlyStitch |
|---|---:|---:|---:|---:|---:|---:|
| CT below local rim P10 · 12 gaps | 13.01% | 12.56% | 10.08% | 10.82% | 12.29% | 8.65% |
| m7 surface prediction ≥128 · 7 gaps | 36.12% | 45.31% | 54.11% | 46.91% | 52.39% | 47.86% |

The first row counts unusually dark samples. Lower values can indicate less air, but the wrong bright sheet can also look good. The second row counts agreement with a public surface prediction on PHerc0814. RimFit leads there. Neither metric identifies a specific winding. [Inspect the compressed-grid failure](figures/compression.png) where the shortest edge is just 0.27 voxels. Corrections and shape checks cannot guarantee topology. Leave a gap open if the evidence is ambiguous.

## Implementation and evidence

The seed penalizes mixed bending to keep creases running across the hole. At the rim I compare the intensity profile of the sheet with profiles at nearby depths. Inside the gap I estimate local layer slopes and integrate them with the profile evidence while keeping the boundary fixed. Deep gaps also get a second, less directional seed. [Algorithm, sampling, scripts and limitations](REPRODUCE.md) · [solver](stitch.py) · [paired observations](study/paired.csv) · [per scroll](study/by_scroll.csv) · [existing gaps](study/natural.csv) · [outlines](study/stress.csv) · [native merge](study/coarse.csv).

Run `python replay.py` to recalculate nine masks offline or `python replay.py --all` after unpacking CT-replay.zip for all 252. Run `python audit.py` to recount the tables from CSV with the standard library. To use the solver in Python, call `stitch.stitch(xyz, missing, vol, origin)` on a single supported patch. It returns float32 XYZ with the same shape. The CLI screens the mesh and checks CT bounds. The scan must already be registered.

## Licensing

My code is [MIT licensed](LICENSE). The RimFit components retain [their MIT notice](RIMFIT-LICENSE). ATLAS-15k geometry is credited to Samir Lerognon (Qualzz20) under [MIT](ATLAS-LICENSE). The [Vesuvius Challenge open data](https://scrollprize.org/data) CT, segment files, predictions and derived imagery retain [CC BY-NC 4.0](CT-LICENSE.txt). I cropped and resampled these data and added fitted surfaces and annotations. See [data sources and terms](REPRODUCE.md#data-and-attribution) before redistributing examples. This work makes no claim about ink or recovered text.
