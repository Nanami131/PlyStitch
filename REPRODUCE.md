# Reproducing PlyStitch

All commands run from the project root. I tested Python 3.12 on Linux x86-64. Install the packages in [requirements.txt](requirements.txt) for the CPU solver and plots. Set the following for consistent thread limits.

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 OMP_THREAD_LIMIT=1 MKL_NUM_THREADS=1
python audit.py
python demo.py demo
python replay.py
```

The first command reads the two paired tables and the existing-gap table. The demo performs a full merge and checks the untouched coordinates. The last command solves the nine gallery masks with known XYZ and checks the resulting error totals. The archived C++ grids in [study/cpp.npz](study/cpp.npz) contain only predicted missing coordinates in mask order. The replay reconstructs their context, evaluates them again, recomputes both RimFit variants and runs PlyStitch. It checks counts, SSE, maximum error and opposing normals against the tables. The replay also computes a geometry-only ablation.

## Full offline replay

Extract the optional CT-replay.zip release asset in the project root. It supplies 252 registered level-0 boxes in `cache/` and contains no executable code. Run

```bash
python replay.py --all
python coarse.py new-coarse.csv cache
python audit.py new-by-scroll.csv
```

The first command checks all 1,260 method/case combinations. The second simulates native merge at one knot per ten dense steps along both axes. Run `python coarse.py` alone to summarize the recorded version. The repair runs on a CPU with no C++ build step. The frozen C++ predictions allow direct verification even on a machine with different linear algebra libraries.

Without the cache, use the following to solve from public HTTPS data. These commands download many chunks, reuse existing boxes and produce new tables. Use a fresh cache if you change inputs. The paired script accepts `--shards 13 --cases 31 23` for a smaller run. It creates its output file exclusively.

```bash
python benchmark.py --output rerun.csv --methods RimFit PlyStitch
python stress.py --output rerun-outlines.csv --methods RimFit PlyStitch
```

## Rebuild the two upstream methods

[VC main](https://github.com/ScrollPrize/villa/blob/583a11aa0c5ccdb2b9bc2a772b2a6bb52c100519/volume-cartographer/core/src/InpaintSurface.cpp) and [Koiter](https://github.com/ScrollPrize/villa/blob/2182494f6ac5222f10158f51f6797e8ea2388b5a/volume-cartographer/core/src/InpaintSurface.cpp) are pinned in [build.sh](build.sh). The wrapper calls the public C++ functions with their default parameters, one OpenCV thread, a contiguous float32 grid and XYZ set to −1 at every hidden node. It checks the return count. I compiled the two translation units separately with g++ -O3, Ceres 1.14, Eigen, glog and OpenCV 4.2. Use matching development headers and libraries, or set CXXFLAGS and LDFLAGS for local paths. No upstream binary is distributed.

```bash
git clone --filter=blob:none --no-checkout https://github.com/ScrollPrize/villa.git ../villa
git -C ../villa fetch origin pull/3090/head
bash build.sh ../villa
python benchmark.py --output all.csv --methods main Koiter RimFit Koiter+RimFit PlyStitch
python stress.py --output all-outlines.csv --methods main Koiter RimFit Koiter+RimFit PlyStitch
```

Alternatively, `python freeze.py regenerated.npz` runs only the two C++ methods. `python replay.py --all --cpp regenerated.npz` checks their masked outputs and reruns the other methods. The large Ceres solves can take minutes per case. A checkout needs both pinned commits even if the PR has moved.

**Baseline variation.** The original RimFit comparison reported 1.706 RMSE and 8,267 errors above four voxels for VC main. This build gives 1.700 and 8,143 on the same 200 crops. Main's SSE differs in 41 cases. I repeated three divergent cases (0/27, 7/14, 7/39) and reproduced this build's values. Substituting a different BLAS changed results on those cases. I cannot establish the cause of the historical difference. Koiter and both RimFit variants matched the earlier SSE and counts above four on all 200. The README reports the current run throughout.

## Sampling and scores

- **Development** uses the original 200 72×72 patches from ATLAS shards 0, 4, 10, 15 and 7, with 40 per shard. I used results on this set to choose the solver. **Holdout** uses the same sampling rule on shard 13 after fixing the method, with 19 PHerc0846B and 21 PHerc1203 patches. Neither scroll occurs in development. All cases, including losses, remain in the tables.
- [extract.py](extract.py) keeps allowed rows and takes the first complete crop at the center or one of four nearby offsets. [sample_cases.py](sample_cases.py) takes 40 evenly spaced eligible indices from 25 to the last. [bench.gap](bench.py) cycles by case index through a radius-10 disk, tilted ellipse, wavy opening and radius-25 disk. Shape and size vary together. There is one mask per crop.
- **Outline transfer** uses 12 additional intact shard-13 crops at least 250 voxels in center distance from the preceding selections on the same roll. [outlines.py](outlines.py) places the exact dense missing masks from the six source meshes without resizing. The test supplies intact dense geometry outside the outline. The **coarse** simulation instead keeps only every tenth knot on both axes, then reinterpolates the observed faces before solving. Its `knots`, `dense` and `merged` rows refer to the native output, full proposed patch and bilinear interpolation through the output knots, respectively. These are repeated measurements on the same 12 cases.
- Each prediction is cast to float32. Error is the Euclidean norm of XYZ difference in volume voxels. RMSE is the square root of pooled squared distance divided by hidden node count. Thresholds are strict. A win is lower per-case SSE. Reversed normals count negative dot products between local finite-difference normals of reference and prediction. They do not measure global self-intersection. Errors on nearby nodes are correlated. These are descriptive results on reference meshes, which can themselves be wrong.
- The solver receives masked XYZ, the missing mask and the registered scan. It sees no withheld XYZ or reference normals. The benchmark CT crop covers observed bounds with a six-voxel halo, matching the earlier experiment. Profile sampling clamps at box boundaries. Original segment examples and the standalone preview use a 16-voxel halo.

## Existing openings and plots

```bash
python gallery.py rebuilt
python panels.py plates
python standalone.py QuickLook.html
python check_source.py 20250925182632 12
```

The last command requires network access and compares one whole source segment, its CT and its optional m7 prediction to fresh downloads. The other commands run offline. [gallery.py](gallery.py) recomputes the proposed repairs, diagnostics and the 21-case review using archived VC main and Koiter outputs from `study/native/`. Add `--recompute` to rerun those two C++ solvers as well. [study/gallery.json](study/gallery.json) fixes the selected examples, opening slice and notes. The review includes all twelve existing gaps and nine illustrative masks. Its selected masks are for inspection. The quantitative comparison uses the full tables.

The six published auto-grown segments form a convenience sample with isolated, enclosed missing components. Native spacing is about 20 voxels. I crop with two knots of context and subdivide each cell tenfold along both axes. An interpolated point is available only if all corners carrying nonzero weight are present. Every original knot is restored exactly. The same dense input goes to all methods, including the underlying RimFit plate and alignment functions. This tests the solvers after a shared conversion, independent of any particular front end's size limits.

The local intensity threshold is the 10th percentile of trilinearly sampled CT on the observed seven-node rim. I report the fraction of proposed nodes below it. For PHerc0814 there is also an m7 surface prediction in the same frame. I report the fraction of 29,207 proposals at or above 128 on that array. Both summaries weight each node equally. I inspected these proxies during development. Neither proxy is a correctness label or a solver input. In particular, a model can respond to an adjacent winding.

The gallery intersects the triangulated grid with the selected Z plane. It samples the same level-0 CT on the surface with trilinear interpolation. The display window is shared between methods within each case. In the editable view, every correction moves a local neighborhood in XY with a Gaussian falloff and a taper to zero at the rim. Changing the refinement slider resets manual edits. Save edits before switching cases. Only the original proposals have scores.

## Algorithm

1. For each XYZ component minimize a quadratic on the missing nodes. Along columns, rows and mixed directions the squared second differences have weights `r, 1/r, t`. For maximum mask depth above 18 grid steps, `r=0.5, t=22`. Otherwise `r=0.85, t=14`. This favors persistent bends along grid axes. Rotated or distorted parameterizations may violate that assumption.
2. Sample CT from −12 to +12 voxels along smoothed unit normals. Compare nine-sample profiles on the observed rim to profiles offset by up to eight voxels using a regularized Gaussian log-density ratio up to a constant. Estimate the two components of layer slope from local correlations of spatial derivatives with the profile derivative.
3. Fit a scalar displacement field with fixed boundary, penalizing gradient mismatch, a squared Laplacian, departure from the seed and departure from profile-matched offsets. Repeat four times with near and wide offset priors. Blend these paths with a smaller contribution from the RimFit ridge estimate. Attenuate the update for shallow masks. In deep openings, blend in up to 35% of a separately refined isotropic thin plate. All constants are in [stitch.py](stitch.py).
4. Missing nodes are the only unknowns. No global winding test or collision resolver is included. The shape checks look for collapsed or elongated edges and opposed triangle pairs. They can miss a smooth jump to a neighboring sheet.

## Continuous sections

Run `python walkthrough.py Sections.mp4` with ffmpeg and libx264 installed. The movie uses five cases from the gallery and plots each triangle intersection directly against the CT. Each pass spans the opening slice minus 20 through plus 20. The first, middle and final sections pause briefly. The 350 frames run at 10 fps. No interpolated time steps or reference-dependent adjustments are used.

## Export checks

Use Node 22 for the scripted test. It exercises the review logic with in-memory canvas and control stubs, captures ZIP and JSON exports, checks native interpolation and tests a manual edit and undo. The second command reads the TIFFs with tifffile, performs the six merges and checks invalid requests.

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
python import_check.py reader demo/patch.tifxyz demo/proposal.tifxyz
```

The import check compares the full ZYX tensor and scale. It does not launch VC3D or establish downstream adoption.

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
