# React and Remotion experiment

The locked renderer produced an editable Poke restaurant sheet, its row-selection interval and a materially different transfer on macOS 27.2 (26B5091g), Chrome 158.0.8127.91, Node 23.11.0 and FFmpeg 7.1.1. All reported frame numbers are zero-based donor frames.

| Output | Source interval | Delivery |
|---|---|---|
| [Full sheet](sheet.mp4) and [transfer](sheet-transfer.mp4) | [574,675) | 101 frames, 1440 × 1080, 30000/1001 |
| [Row selection](row.mp4) and [transfer](row-transfer.mp4) | [625,646) | 21 frames, same dimensions and clock |
| [Light component fixtures](patch-components-light.png) and [pristine variants](upstream-components-light.png) | Still, 402 × 510 | Native component coordinate space |
| [Fixture measurements](patch-measurements.json) and [patch application](pin-patch-replay.json) | Daniel Tian 90, Linq 748, Poke 742 | Variant-specific evidence |
| [Independent content observations](transfer-observations.json) | Poke 600, 632, 633 | OCR, bounded image comparisons and blue selection pixels |

## Observed repairs and residual errors

[First attempt](sheet-first.mp4) and [first repair](sheet-repair1.mp4) remain available with separate traces and per-frame CSVs. Each CSV records the global mean, worst of 48 equal grid cells and checkmark-region error for every decoded picture.

| Attempt | Whole-interval mean on 0–255 scale | Largest local mean | Finding and change |
|---|---:|---:|---|
| [First run](sheet-first.errors.csv) | 3.327 | 32.147 at 665 | At 600, the heading ink ended at x921 instead of x967. Matched its width while preserving editable type. Adjusted secondary text tone, section width and the sheet exit. |
| [First repair](sheet-repair1.errors.csv) | 2.517 | 28.773 at 674 | Exit conversation ink started at x200 instead of x215. Repositioned the message ink and measured the shrinking, translating reply chip. |
| [Second repair](sheet.errors.csv) | 2.340 | 26.072 at 668 | Local difference remains during dismissal: visible sheet rim and heading appear at a different height. The top-track estimate increases from 930 at 667 to 1030 at 668, then falls to 996 at 669. Stop after these two repairs. |
| [Isolated row](row.errors.csv) | 1.917 | 10.200 at 631 | At 633, the control switches in the correct position. Font ink, colors, shadows and subpixel rasterization still differ. |

The first bad exit frame should be isolated by measuring the rim/header edge in delivery pixels with a dedicated template through 667–672. The nonmonotone trace gives a concrete measurement issue. This is an authoring/measurement issue. The experiment supplies no evidence of a Remotion constraint here. Keep this sheet out of the approved library pending independent replay, transfer and blind review.

At source 600, OCR reads “Ettan” in the baseline and “Little Kyoto Noodle House” in the transfer. The replacement photo's RGB mean error to the Darbar art falls from 60.77 to 4.27. At 632 neither measured control contains blue pixels. At 633 the original third control contains 2,389 blue pixels. In the transfer the first control has 866 visible blue pixels and the third has zero. The first control is partly above the captured frame at that moment. The wider interval lets the reviewer inspect the editable name and picture before the camera shifts. [Transfer measurements](transfer-observations.json)

The composer patch places placeholder center 0.5413 of the plus-to-mic distance, compared with 0.2756 in this pristine fixture and 0.541 in Daniel Tian. For the Tapback, the detached dots moved from x53 to x47 on the left and x348 to x354 on the right, with both y centers at 148 in the fixture. The software keys are editable. Frame 742 documents only the visible top portion of the keyboard. Full donor-scale keyboard geometry, keyboard-to-composer integration across states, true dark mode, complete native capture parity and blind review of these three patches remain unverified. The earlier fixture pair without the `-light` suffix picked up the host color scheme and is preserved as failed diagnostic evidence.

## Execution and cost

The first preserved donor snapshot was written at 03:14:26 Pacific, the first complete sheet at 03:22:23, the second repair at 03:29:22, and the final matched transfer at 03:29:39 on December 2. The 15m13s interval includes footage inspection, initial implementation, renderer setup, integration tasks and both repairs. Active authoring time and model-token counts were not instrumented separately. Runtime traces hash props and source dependencies and record observed DOM actor intervals. Visual experiments are silent. Entire-film audio parity, timing outside [574,675) and the remaining 1,182 Poke frames have not been tested here.

Run the production commands in [the renderer guide](../../renderer/README.md). [Runtime regression evidence](runtime-regression.json) covers real Remotion execution with a synthetic two-frame project, rejection of an unapproved source in normal mode, and reuse of an earlier approved edition in an edit. The test's disposable registry never touches approved entries. `python3 patches/measure-fixtures.py` reproduces the component observations with OpenCV and NumPy installed.

The A/B outputs pin renderer revision `4485f2899c2f79ae06b712ad4bc4ec6d7de1e727ecac85074352021c60fb93b9`. The two A/B runtime source files in [the snapshot](runtime-4485f289/renderer/) preserve that revision after generic staging and pinned-edition support were added. Artwork, source clock, exact props and every module hash appear in each movie's `.mp4.trace.json`. [Clean-install replay](reproduction.json) records a timed independent install and baseline/transfer rerenders with the archived source.

A clean install took 4.50 seconds. Baseline preparation, bundling and render took 40.12 seconds; transfer took 16.97 seconds. Both clean outputs had matching implementation hashes and different decoded-pixel hashes. A second baseline rerender differed on all 101 pictures, with mean RGB error 0.149/255. The worst cell differed by 1.636/255 at frame 661 and the largest channel difference in that frame was 59. The source of this variation is unisolated. Use the saved media for blind comparisons and repeat all gates on a new encoding. [Repeatability measurement](repeatability-delta.json)
