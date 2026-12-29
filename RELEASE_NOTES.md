# PlyStitch v0.2.0 · Inspect the knots you keep

A dense repair can look clean and still cut across a dark band once you save it at the parent spacing. Open **QuickLook_v2.html**, choose the first gap and switch on **Native knots**. The new dense surface has 111 fewer dark samples than v0.1. The saved geometry has four more.

## What changed

- Review a directory of tifxyz segments together. Jump to a high-priority gap, sweep through CT and inspect the hot spots. Corrections stay in the tab when you change cases.
- Mark each repair **Keep** or **Leave open**. Save one review, resume it later, then write fresh parent grids with a per-segment receipt. Only accepted missing knots change.
- Track the phase of CT layers along the surface normals. A short, bounded correction steers away from low signal. A rim anchor limits motion at coarse knots. Very narrow gaps keep the previous estimate.

## Results

| Same masks and scans | v0.1 RMSE / >4 vx | v0.2 RMSE / >4 vx |
|---|---:|---:|
| 200 development masks | 0.728 / 315 | 0.680 / 221 |
| 40 original holdout masks | 0.666 / 22 | 0.606 / 9 |
| 12 transferred outlines | 1.516 / 1,871 | 1.146 / 350 |

On twelve existing gaps, dense samples below rim P10 fell from 8.65% to 5.38%. After native resampling the change was 9.64% to 9.03%. On seven gaps with m7, dense support rose from 47.86% to 54.32%, just above RimFit at 54.11%. Neither check identifies a winding.

The old 14 large errors on 13/23 are gone. On 10/3 they rose from 44 to 64. Both examples are in the preview. I would still leave the compressed third gap open.

## Try it

Watch **Sections_v2.mp4** for a 62-second comparison, or download **QuickLook_v2.html** and open it locally. For the full 23-case review, extract **PlyStitch_v0.2.zip** and open **review.html**. The package includes the CPU solver, examples and **REPORT.md**. Install the requirements and run `python batch.py review examples desk` to build your own queue. The unchanged **CT-replay.zip** is optional for full benchmark replay.

I checked the exported patches and merged grids with the villa spiral-fitting reader. Code is MIT licensed. CT, segments, predictions and derived imagery retain the Vesuvius Challenge CC BY-NC 4.0 terms.
