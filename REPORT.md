# PlyStitch 0.2.0 · What survived the merge?

On 200 masks, large XYZ errors fell from **315 to 221**. On 12 existing openings, **all twelve dense repairs had fewer dark samples** than v0.1. That held for nine after exporting at the parent spacing. The first example in the review is one of the three exceptions.

The tests below answer different questions. XYZ error requires a known surface. For openings already present in published meshes, I can measure CT support and inspect continuity, but I don't know the missing coordinates.

## 1 · Hide the surface, keep the scan

I replayed every original case. Each cell gives pooled **XYZ RMSE in voxels / nodes over 4 voxels**. The cutoff is strict. Each hidden node contributes once within its set. No case was dropped.

| Method | 200 masks · 206,500 sites | 40 original holdout masks · 41,300 sites | 12 transferred outlines · 55,162 sites |
|---|---:|---:|---:|
| VC main | 1.700 / 8,143 | 1.713 / 2,098 | 2.997 / 9,247 |
| Koiter #3090 | 1.009 / 1,225 | 0.898 / 64 | 2.546 / 7,114 |
| RimFit | 0.938 / 1,620 | 0.859 / 39 | 2.283 / 5,581 |
| Koiter + RimFit | 0.913 / 1,362 | 0.801 / 32 | 2.437 / 6,282 |
| PlyStitch 0.1 | 0.728 / 315 | 0.666 / 22 | 1.516 / 1,871 |
| **PlyStitch 0.2** | **0.680 / 221** | **0.606 / 9** | **1.146 / 350** |

| v0.2 vs v0.1 | Lower SSE | >2 before → after | >4 reduction | Worst error before → after | Opposed normals before → after |
|---|---:|---:|---:|---:|---:|
| Development | 119 / 200 | 4,877 → 3,827 | 29.8% | 8.310 → 8.502 | 8 → 8 |
| Original holdout | 24 / 40 | 917 → 489 | 59.1% | 5.004 → 4.815 | 0 → 0 |
| Outline transfer | 10 / 12 | 7,894 → 4,876 | 81.3% | 8.965 → 8.126 | 7 → 6 |

The 200-mask run covers 13 scrolls. RMSE fell on 12 of them. PHerc0800 accounts for 87 of the net 94 fewer large errors. PHerc0814 went the other way, from 112 to 117. The 40-mask run uses PHerc0846B and PHerc1203, absent from the first set. Both improved in RMSE. These follow the v0.1 split. The earlier results were public and the additional native-grid controls reuse those crops. Treat this as a repeated benchmark. The outline transfer uses different crops of the same two scrolls.

**Where to look.** On 7/35, large errors fell from 73 to zero. The peak is still 3.98 voxels. On 13/23 the old 14 errors disappeared, though Koiter still has lower squared error. All nine remaining holdout errors occur on 13/7, up from eight. On 10/3, v0.2 lost to v0.1 by 64 to 44. On outline 1 there are still 218 large errors.

[Paired rows](study/paired.csv) · [By scroll](study/by_scroll.csv) · [Outlines](study/stress.csv) · [Regression image](figures/miss.png)

## 2 · Follow real openings into the parent grid

Six published segments on PHerc0009B and PHerc0814 supply twelve enclosed gaps. I measured the fraction of proposed samples below the tenth percentile of CT intensity on the observed seven-node rim. I also sampled the separate m7 prediction on the seven PHerc0814 gaps. All methods used the same lifted geometry. The m7 array was only opened for evaluation. Both diagnostic results informed development.

| Method | Below P10, dense ↓ | Below P10, native ↓ | m7 ≥ 128, dense ↑ | m7 ≥ 128, native ↑ |
|---|---:|---:|---:|---:|
| VC main | 13.009% | 13.047% | 36.115% | 39.898% |
| Koiter | 12.556% | 12.753% | 45.314% | 44.554% |
| RimFit | 10.081% | 10.973% | 54.107% | 54.418% |
| Koiter + RimFit | 10.823% | 11.410% | 46.910% | 46.088% |
| Bend only | 12.286% | 12.454% | 52.388% | 53.069% |
| PlyStitch 0.1 | 8.653% | 9.643% | 47.858% | 49.344% |
| **PlyStitch 0.2** | **5.375%** | **9.028%** | **54.319%** | **55.226%** |

Native means the bilinear surface through the retained parent knots, sampled at the same 55,162 missing sites. Dense dark samples fell from 4,773 to 2,965, down 37.9%. Native dark samples fell from 5,319 to 4,980, down 6.4%. The largest 8-connected dark region shrank in every dense patch. Summing one such region per opening gives 1,718 → 797 sites, or 1,781 → 1,593 on the native surfaces. Extremely low samples below 0.65 times rim P10 fell from 952 to 435 dense and from 1,154 to 1,070 native.

Dense m7 support rose from 13,978 to 15,865 of 29,207 sites. RimFit had 15,803, a difference of just **62 sites**. Six of seven openings improved over v0.1, while gap 19 on segment 20250925204843 lost two supported sites. Native support rose from 14,412 to 16,130. These are correlated samples from one scroll. I wouldn't infer a general lead over RimFit from the small margin.

### What does the reader actually sample?

I wrote both versions to separate parent copies, loaded them with the pinned villa spiral-fitting reader and queried every missing position with its `ij_to_zyx` function. All 55,162 positions returned valid coordinates in both runs. The dark counts were **5,319 → 4,980** again. Two old classifications switched in opposite directions. No new dark classification changed.

For m7 the reader gave **14,412 → 16,129**. The local table has one more hit for v0.2. At parent row 72.2 and column 347.1 in gap 9 of 20250925182632, the two interpolations differ by 0.000244 voxels. The value at the reader coordinate is 127.9654 against 128.0001 locally. Two sites in v0.1 crossed in opposite directions. [Per-gap comparison](study/reader_samples.csv) · [Reader test](reader_check.py)

### Does the cutoff drive the result?

I kept the repairs fixed and moved the thresholds. Percentages are node-weighted. Lower is better for the first four columns, higher for the final three.

| Dense grid | P5 | P10 | P15 | P20 | m7 ≥96 | ≥128 | ≥160 |
|---|---:|---:|---:|---:|---:|---:|---:|
| RimFit | 5.33 | 10.08 | 14.78 | 19.32 | 56.13 | 54.11 | 51.82 |
| v0.1 | 4.45 | 8.65 | 12.78 | 17.06 | 49.93 | 47.86 | 45.49 |
| v0.2 | 2.41 | 5.38 | 8.56 | 12.42 | 56.34 | 54.32 | 51.96 |

The ordering also holds on the native surfaces at these cutoffs. A real break or a bright adjacent winding can still fool either diagnostic. The solver directly penalizes low intensity, so the darkness check measures the intended behavior and provides no independent proof of sheet identity.

### Inspect the exceptions

- **20250925182632 / 12.** Dense dark samples drop from 287 to 176, yet after native resampling they rise from 313 to 317. The other two native regressions are 20250919125302 / 7 (432 → 440) and 20250925161630 / 2 (224 → 259).
- **20250925161630 / 20.** m7 support rises from 70.58% to 92.50%, but the shortest edge is only 0.326 voxels. I would leave it open. An edge that short can hide a bad parameterization even when adjacent triangles agree.
- **20250925212701 / 2.** Dense m7 support is still only 30.70%. Trace both ends in neighboring slices before saving a repair.

[Per-gap diagnostics](study/natural.csv) · [Dense and native counts](study/support.csv) · [Threshold sweep](study/sensitivity.csv) · [Compressed grid](figures/compression.png)

## 3 · What the native knots tell us

In the transfer test I repeated the solve using only every tenth knot in each direction, including on the rim, then interpolated through the output knots.

| Measurement | Sites | RimFit | v0.1 | v0.2 |
|---|---:|---:|---:|---:|
| Retained knots | 406 | 2.773 / 70 | 1.839 / 23 | 1.625 / 15 |
| Dense proposal from coarse input | 55,162 | 2.404 / 6,441 | 1.607 / 2,160 | 1.366 / 1,108 |
| Reconstructed through retained knots | 55,162 | 2.366 / 6,230 | 1.632 / 2,133 | 1.447 / 1,254 |

I also hid one sector at a time from the ring of observed knots around each real opening. In each of 48 runs the original opening stayed masked and I removed the extra coordinates before interpolation. I scored just the 350 newly hidden knots. The **first attempt** without a rim anchor lost to v0.1, with RMSE 1.702 and eight large errors. A bounded correction tied to the geometric seed reduced RMSE to **1.338** versus **1.441** for v0.1 and **1.646** for RimFit. It won 34 of 48 sectors on squared error. Three large errors remain, up from two for v0.1. The peak rose from 5.142 to 5.383. This measures extrapolation from the rim. It supplies no truth for the missing interior.

I tested two more layouts on the original 40 holdout crops. Full corrections hurt short breaks, so a gap no deeper than one parent-cell diagonal keeps the v0.1 estimate. The correction ramps up on wider interiors. The unrestricted runs are included to make this decision reproducible.

| Parent-grid check | Sites | v0.1 | Unrestricted | v0.2 |
|---|---:|---:|---:|---:|
| Short breaks, retained | 190 | 0.749 / 0 | 0.808 / 0 | 0.749 / 0 |
| Short breaks, reconstructed | 45,640 | 0.732 / 4 | 0.743 / 4 | 0.732 / 4 |
| Rectangles, retained | 490 | 1.116 / 1 | 1.217 / 1 | 1.088 / 1 |
| Rectangles, reconstructed | 77,440 | 1.005 / 171 | 1.061 / 216 | 0.981 / 164 |

These controls influenced the guards. None is an additional independent holdout. [Coarse simulation](study/coarse.csv) · [Surround test](study/edges.csv) · [Without anchoring](study/edges_unanchored.csv) · [Short breaks](study/knots.csv) · [Rectangles](study/blocks.csv) · [Unrestricted short breaks](study/knots_unrestricted.csv) · [Unrestricted rectangles](study/blocks_unrestricted.csv)

## 4 · Review order and delivery checks

Ranking uses grid distortion and disagreement with v0.1, without reference coordinates. I inspected the development set to choose the rule. The first quarter of cases contains the following errors. This estimates review coverage by whole patch. It doesn't measure time saved or the accuracy of individual heat-map pixels.

| First quarter by queue score | Inspected sites / total | Errors over 4 in those cases / total |
|---|---:|---:|
| 50 / 200 | 67,612 / 206,500 | 165 / 221 |
| 10 / 40 | 16,624 / 41,300 | 9 / 9 |
| 3 / 12 | 16,433 / 55,162 | 218 / 350 |

The review checks exercised 23 actual patch ZIP exports, six merged parents and an edited copy. A separate batch kept 11 openings and left 43 knots in the twelfth untouched. The six outputs changed 363 knots. The other 1,120,931 positions matched byte for byte. The pinned villa spiral-fitting reader loaded the exported geometry and matched the complete ZYX tensors and scales. The scripted UI checks use Node with control and canvas stubs. Browser layout and the VC3D desktop interface were not exercised.

Run `python verify_release.py --all --reader reader --quicklook ../QuickLook_v2.html` with the CT cache and reader prepared as in [REPRODUCE.md](REPRODUCE.md). [Queue data](study/triage.csv) · [Raw sources](study/sources.csv) · [Original segments](examples/sources.json)
