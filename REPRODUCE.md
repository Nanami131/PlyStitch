# Reproducing PlyStitch 0.2

Run from the extracted project root. I tested Linux x86-64 and Python 3.12 with the versions in [requirements.txt](requirements.txt). The comparisons are CPU-only. Node 22 runs the review checks. The numerical commands also work without Node.

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 OMP_THREAD_LIMIT=1 MKL_NUM_THREADS=1
python audit.py
python demo.py demo
python replay.py
python fieldcheck.py support
python fieldcheck.py edges
python triage.py
```

The audit uses the standard library. The demo rebuilds a real repair and replays two hidden disks. The short replay solves all eleven masks bundled in the gallery. The last three commands summarize recorded data.

## Full offline replay

Extract the optional CT-replay.zip into the project root, creating `cache/` with 252 registered level-0 CT boxes. This asset is unchanged from v0.1. Its SHA-256 is `057e73b75e8a09a3b191565911ab660d5660ce9f52e43bf8c7c3d4af1c39e354`.

```bash
python replay.py --all
python verify_release.py --all --quicklook ../QuickLook_v2.html
```

The first command checks 1,512 method/case rows plus the bend-only diagnostic. It reads only the saved C++ predictions for VC main and Koiter in [study/cpp.npz](study/cpp.npz), and reconstructs each grid around the mask. It reruns RimFit, Koiter + RimFit, v0.1 and v0.2. It compares counts, squared error, peak error and opposing normals with the recorded rows at absolute tolerance 1e−5 and relative tolerance 1e−6.

The second command includes the first. It also builds the demo, runs the review logic, verifies selective merges, reruns the native simulations, queue rankings and field tests, and compares regenerated CSVs. Skip `--quicklook` if the standalone file is elsewhere. Without `--all`, the suite exercises the bundled cases without the optional archive. Add `--reader reader` for independent tifxyz import checks. See below.

To rebuild individual tables, choose fresh output paths.

```bash
python coarse.py coarse-new.csv cache
python triage.py --output priority-new.csv --jobs 2
python knots.py knots --output knots-new.csv
python knots.py blocks --output blocks-new.csv
python fieldcheck.py support --output support-new.csv
python sensitivity.py --output sensitivity-new.csv
python fieldcheck.py edges --output edges-new.csv
python audit.py by-scroll-new.csv
```

`edges_unanchored` repeats the edge test without the native anchor. `knots_unrestricted` and `blocks_unrestricted` repeat the short and rectangular tests without the depth guard. All three use the same command form as the corresponding checks above. The recorded results live in `study/` under the matching names.

For fresh HTTP retrieval, `python benchmark.py --output rerun.csv --methods RimFit v0.1 PlyStitch` and `python stress.py --output outlines-new.csv --methods RimFit v0.1 PlyStitch` fetch missing crops. Both reuse existing boxes. Use a clean cache when changing inputs.

## Rebuild the two upstream methods

[VC main](https://github.com/ScrollPrize/villa/blob/583a11aa0c5ccdb2b9bc2a772b2a6bb52c100519/volume-cartographer/core/src/InpaintSurface.cpp) and [Koiter](https://github.com/ScrollPrize/villa/blob/2182494f6ac5222f10158f51f6797e8ea2388b5a/volume-cartographer/core/src/InpaintSurface.cpp) are pinned in [build.sh](build.sh). The wrapper calls the public C++ functions with their default parameters, one OpenCV thread, a contiguous float32 grid and XYZ set to −1 at every hidden node. It checks the return count. I compiled the two translation units separately with g++ -O3, Ceres 1.14, Eigen, glog and OpenCV 4.2. Use matching development headers and libraries, or set CXXFLAGS and LDFLAGS for local paths. No upstream binary is distributed.

```bash
git clone --filter=blob:none --no-checkout https://github.com/ScrollPrize/villa.git ../villa
git -C ../villa fetch origin pull/3090/head
bash build.sh ../villa
python benchmark.py --output all.csv --methods main Koiter RimFit Koiter+RimFit v0.1 PlyStitch
python stress.py --output all-outlines.csv --methods main Koiter RimFit Koiter+RimFit v0.1 PlyStitch
```

Alternatively, `python freeze.py regenerated.npz` runs only the two C++ methods. `python replay.py --all --cpp regenerated.npz` checks their masked outputs and reruns the four remaining methods. The large Ceres solves can take minutes per case. A checkout needs both pinned commits even if the PR has moved.

**Baseline variation.** The original RimFit comparison reported 1.706 RMSE and 8,267 errors above four voxels for VC main. This build gives 1.700 and 8,143 on the same 200 crops. Main's SSE differs in 41 cases. I repeated three divergent cases (0/27, 7/14, 7/39) and reproduced this build's values. Substituting a different BLAS changed results on those cases. I cannot establish the cause of the historical difference. Koiter and both RimFit variants matched the earlier SSE and counts above four on all 200. The README reports the current run throughout.

## Sampling and scores

- **Development** uses the original 200 72×72 patches from ATLAS shards 0, 4, 10, 15 and 7, with 40 per shard. I used results on this set to choose the solver. **Holdout** uses the same sampling rule on shard 13 after fixing v0.1, with 19 PHerc0846B and 21 PHerc1203 patches. Neither scroll occurs in development. This is a repeat of the published split. Its v0.1 scores were known when I started v0.2. I used development masks, outline results, gap diagnostics and additional native-grid controls to refine the new method. The two scrolls are not a fresh blind sample.
- [extract.py](extract.py) keeps allowed rows and takes the first complete crop at the center or one of four nearby offsets. [sample_cases.py](sample_cases.py) takes 40 evenly spaced eligible indices from 25 to the last. [bench.gap](bench.py) cycles by case index through a radius-10 disk, tilted ellipse, wavy opening and radius-25 disk. Shape and size vary together. There is one mask per crop.
- **Outline transfer** uses 12 additional intact shard-13 crops at least 250 voxels in center distance from the preceding selections on the same roll. [outlines.py](outlines.py) places the exact dense missing masks from the six source meshes without resizing. The test supplies intact dense geometry outside the outline. The **coarse** simulation instead keeps only every tenth knot on both axes, then reinterpolates the observed faces before solving. Its `knots`, `dense` and `merged` rows refer to the native output, full proposed patch and bilinear interpolation through the output knots, respectively. These are repeated measurements on the same 12 cases.
- Each prediction is cast to float32. Error is the Euclidean norm of XYZ difference in volume voxels. RMSE is the square root of pooled squared distance divided by hidden node count. Thresholds are strict. A win is lower per-case SSE. Reversed normals count negative dot products between local finite-difference normals of reference and prediction. They do not measure global self-intersection. Errors on nearby nodes are correlated. These are descriptive results on reference meshes, which can themselves be wrong.
- The solver receives masked XYZ, the missing mask and the registered scan. It sees no withheld XYZ or reference normals. The benchmark CT crop covers observed bounds with a six-voxel halo, matching the earlier experiment. Profile sampling clamps at box boundaries. Original segment examples and the standalone preview use a 16-voxel halo.

## Existing gaps and the review

```bash
python gallery.py rebuilt
python panels.py plates
python standalone.py QuickLook_v2.html
python walkthrough.py Sections_v2.mp4
```

The gallery command recalculates the diagnostic table and builds a review in a new directory. Archived C++ grids for the 23 selected cases are in `study/native/`. Add `--recompute` to run the two upstream solvers. The standalone packer takes the first seven cases from the project-root review. The movie needs ffmpeg with libx264 and the Lato and DejaVu fonts for the original typography. The first six cases each sweep 37 consecutive sections around one center. For hidden examples the center is the largest old error, except in the regression where it is the largest new error. These locations affect display only. Sections pause at the endpoints and center. There are 744 frames at 12 fps with a seven-second summary.

The six published auto-grown segments form a convenience sample with isolated, enclosed missing components. Native spacing is about 20 voxels. I crop with two knots of context and subdivide each cell tenfold along both axes. An interpolated point is available only if all corners carrying nonzero weight are present. Every original knot is restored exactly. The same dense input goes to all methods, including the underlying RimFit plate and alignment functions. This tests the solvers after a shared conversion, independent of any particular front end's size limits.

The intensity cutoff is the 10th percentile of trilinearly sampled CT on the observed seven-site rim. The diagnostic counts samples strictly below it. For PHerc0814 the second metric counts samples at or above 128 on the separately registered m7 volume. No m7 array enters the solver. An adjacent winding can produce both strong CT and high m7 support. The support check also counts values below 65% of the cutoff and the largest 8-connected low-signal component in each patch. Native figures use bilinear interpolation through retained knots and the same mask. The reported sum of largest components adds one count per hole.

The edge control splits the observed one-knot, 8-connected surround of each real opening into four sectors. A site belongs to the nearest cardinal direction from the center of the missing native sites, with ties ordered top, right, bottom, left. Each run removes one sector before lifting the remaining knots. It scores only the additionally withheld knots. The short and rectangular controls use every tenth knot from each original holdout crop, with shapes listed in [knots.py](knots.py). These extra controls overlap the original inputs and informed the coarse-grid guards.

The queue score is the fraction of proposed sites moving by over one voxel from v0.1 or showing a spacing/skew discrepancy over 0.25. The discrepancy is the maximum of the two absolute deviations from two-voxel spacing and half the absolute dot product of row and column derivatives. Ties keep input order. The overlay is a different, local check. It uses low CT, incident edges outside 0.75–4 voxels, and shifts over two voxels from the bend seed. The viewer updates it for edits and native previews. Queue scores refer to the unedited proposals.

The gallery intersects each triangulated grid with the selected Z plane. A correction moves a local XY neighborhood at fixed Z with Gaussian falloff and a taper to zero at the rim. Edited cases keep their changes in memory while navigating. Save a review before closing. Reported scores always refer to untouched proposals. Run `python check_source.py 20250925182632 12` only for an optional online comparison with public source files.

## Algorithm

### v0.1 path

1. For each XYZ component minimize a quadratic on the missing nodes. Along columns, rows and mixed directions the squared second differences have weights `r, 1/r, t`. For maximum mask depth above 18 grid steps, `r=0.5, t=22`. Otherwise `r=0.85, t=14`. This favors persistent bends along grid axes. Rotated or distorted parameterizations may violate that assumption.
2. Sample CT from −12 to +12 voxels along smoothed unit normals. Compare nine-sample profiles on the observed rim to profiles offset by up to eight voxels using a regularized Gaussian log-density ratio up to a constant. Estimate the two components of layer slope from local correlations of spatial derivatives with the profile derivative.
3. Fit a scalar displacement field with fixed boundary, penalizing gradient mismatch, a squared Laplacian, departure from the seed and departure from profile-matched offsets. Repeat four times with near and wide offset priors. Blend these paths with a smaller contribution from the RimFit ridge estimate. Attenuate the update for shallow masks. In deep openings, blend in up to 35% of a separately refined isotropic thin plate. All constants are in [stitch.py](stitch.py).
### v0.2 update

1. Use the same masked input as v0.1. For the phase estimate blend the directional and isotropic seeds 70/30. Sample 25 CT values over ±12 voxels along each local normal. Subtract the windowed mean and project onto complex frequency bands. The imaginary part of each spatial derivative times the conjugate band value estimates change in phase. Divide by local frequency-weighted power with a noise floor.
2. Fit the two resulting slopes to a scalar displacement with a fixed boundary, a squared Laplacian penalty of 24 and a zero-offset penalty of 0.0005. Clip shifts at eight voxels. Average with v0.1 and resample the normals and bands once. A deeper opening gets a wider window and more weight on this second fit.
3. For a lifted coarse rim, measure intensity variation relative to its mean. Between 0.25 and 0.30, move from the phase path toward a short normal correction from the isotropic plate. Where the phase path incurs a higher intensity deficit, blend back toward v0.1. Deficit is a clipped squared shortfall below the rim median minus half its standard deviation. The check is distinct from the evaluation cutoff.
4. Search ±4 voxels along the current normal. Smooth the deficit and take a soft, zero-centered weighted offset limited to 2.5 voxels. Dense inputs use a quarter of the correction. Coarse inputs also use a bounded anchor between the bend seed and v0.1 in the first native cell, fading out by 1.6 cells, followed by another local deficit correction.
5. If the maximum missing depth is at most one native cell diagonal on a coarse input, keep v0.1. For wider openings, interpolate between damped and anchored corrections across two to three native steps, retaining more of the anchor on broad intensity distributions. See [stitch.py](stitch.py) for the complete functions. Call `stitch(xyz, missing, vol, origin, step=10)` on a lifted coarse input or omit `step` on the native dense grid.
6. Only missing coordinates are written. Local edge-length and opposing-face tests cannot rule out a global winding switch or collision. The batch merge checks the input neighborhood, origin in the grid and knot spacing. Reviews built by the batch command also carry a full parent hash. New copies retain original metadata except for a fresh UUID and recomputed bounds.

## Export checks

Node runs the actual review script with in-memory controls and canvas stubs, including the heat overlay, native preview, correction, undo, case switching and saved decisions. The Python verifier compares downloaded patches and merge records. I did not test desktop VC3D or interactive rendering in a browser.

```bash
node check_viewer.cjs . check
python verify_exports.py check
```

For the independent reader, put the pinned villa `spiral-fitting/tifxyz.py` and `surface_orientation.py` together in a folder. Install PyTorch and einops (tested with 2.7.1 CPU and 0.8.2), then run

```bash
mkdir -p reader
for f in tifxyz.py surface_orientation.py; do
  git -C ../villa show "583a11aa0c5ccdb2b9bc2a772b2a6bb52c100519:spiral-fitting/$f" > "reader/$f"
done
python verify_exports.py check --spiral-fitting reader
python reader_check.py check reader reader-new.csv
python import_check.py reader demo/patch.tifxyz demo/proposal.tifxyz
```

The import check compares the full ZYX tensor and scale. [reader_check.py](reader_check.py) writes six parent segments per version in a temporary directory. It uses the exported v0.2 repairs and the v0.1 grids in the same review. It calls the reader's `ij_to_zyx` on fractional parent indices. It samples the scans and m7 at these points with the same rim thresholds as the study. In [reader_samples.csv](study/reader_samples.csv), the two final columns count individual threshold crossings relative to the local interpolation, even when opposite changes cancel. The combined suite repeats this check when passed `--reader`. It does not launch VC3D or establish downstream adoption.

## Data and attribution

- [ATLAS-15k](https://huggingface.co/datasets/Qualzz20/ATLAS-15k), Samir Lerognon (Qualzz20), MIT. The `test*.npz` files include source IDs, scan URLs, row/column origins, selection indices and XYZ. The `outline*.npz` files also identify the source gap. Recreate the geometry as follows, with PyArrow 27.0.0 and sufficient storage for six Parquet shards.

```bash
mkdir -p data
for n in 0 4 10 15 7 13; do
  curl -fL "https://huggingface.co/datasets/Qualzz20/ATLAS-15k/resolve/main/data/train-$(printf %05d "$n")-of-00018.parquet" -o "data/$n.parquet"
done
sha256sum -c parquet.sha256
python extract.py data/*.parquet
for n in 0 4 10 15 7 13; do python sample_cases.py "data/$n.npz" "data/test$n.npz"; done
python outlines.py data/13.parquet data
```

- [Vesuvius Challenge / Scroll Prize open data](https://scrollprize.org/data), [bucket license](https://vesuvius-challenge-open-data.s3.us-east-1.amazonaws.com/LICENSE.txt), [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/). Exact segment, CT and prediction URLs are in [examples/sources.json](examples/sources.json) and the scan fields above. I extracted registered subvolumes, derived outlines and geometry, resampled surfaces, added overlays and packed offline examples. These data terms also apply to the optional CT-replay.zip and the bundled review imagery.
- RimFit contributors, MIT. I reused the plate and CT ridge solver, masks, sample extraction, chunk reader and C++ bridge, with adaptations to run the comparisons. The source for the two VC inpainting functions and the independent reader remains in [villa](https://github.com/ScrollPrize/villa).
