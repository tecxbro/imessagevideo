# Poke restaurant controls and Paper motion experiment

Paper Desktop 0.5.19 on macOS authored editable design states and exported video on December 2, 2026. The controls test establishes a constraint on CSS keyframes imported via this version’s MCP. The restaurant experiment produced a replay, a content substitution, and evidence of remaining discrepancies. Its candidate has no release authorization. [Editable Paper file](https://app.paper.design/file/01M8V7BPY2E2KR3P99E31SJ0CC/p-1-0) · [Source donor](../../donors/04-poke/source.mp4) · [Frame-locked visual comparison](results/side-by-side.mp4).

## CSS playback

The test requested a 32×32 square at (20,40) to travel 100 px right over one second. Every video in the CSS experiment is a native Paper MCP export at 200×128 and 60 fps. Reported centroids use decoded red pixels. The style readback covers the square and Mac exports were decoded independently with OpenCV. [Decoded measurements per frame](controls/decoded.json) · [Imported CSS readback](controls/styles.json) · [Longhand readback](controls/longhand-styles.json).

| Construction | Decoded result over two exports |
|---|---|
| Imported stylesheet with transform keyframes and inline animation shorthand | Red center stayed at x=35.5 for all 120 frames. Maximum RGB difference from each clip’s first frame was 0.07651/255. Paper dropped the keyframe definition, duration and name. |
| Same square with no animation declaration | Identical centroid throughout both 60-frame exports. Maximum difference was 0.07651. |
| Second CSS formulation using left-position keyframes, then MCP longhand style updates | The readback omitted animation properties. In the first export frames 0–46 showed only the canvas background. The red square appeared at x=35.5 on frames 47–59. The second export showed x=35.5 on every frame. Neither export traversed the requested path. The first export exposes a separate readiness risk. |
| Paper’s native Mesh Gradient with speed 100% | Maximum decoded change was 17.93419 and 18.77793/255. The desktop Shaders picker inserted the native layer into the dedicated test artboard. MCP sized it, read back its properties and exported it twice. [Shader JSX](controls/shader.jsx) |

**Decision.** Use Paper for editable motion states. Use frame-clocked code for the tested CSS transition. Native shaders have working video export. Precise arbitrary seek of a native Paper timeline remains untested. The result applies to these two MCP CSS authoring routes and this build. [Paper MCP](https://paper.design/docs/mcp) · [Native shader picker](https://paper.design/docs/support) · [Frame and shader video export](https://paper.design/build-log).

## Editable sheet and motion

Paper contains a map attachment with editable caption, a conversation bubble, a reply attachment, a sheet surface and grabber, the heading, section label, four photographic assets, restaurant names, cuisine and distance, and four selection controls. Each component is a named editable layer. The five allowed art crops are the map and four photographs. No complete donor frame is used as a background. The experiment models the backdrop around the panel with a dimming scrim and a shadow in code. Divider pixels were not independently identified or modeled as separate actors. [Art crops with donor frame and rectangle](assets/provenance.json) · [Master artboards and IDs](states/artboards.json) · [Individual component masters](states/components.json).

The input is the 1440×1080 Poke donor with SHA-256 `a3d5dd064dc4482813a332d7e3821a43d557c015c5cbb5be6ff09b29874db50f`. All ranges are zero-based and half-open. The full experiment spans [563,685). The isolated row spans [625,646). Both render at 30000/1001 fps. Matching photos and heading landmarks establish the sheet trajectory relative to the screen. The apparent top moves from y=−391 at 625 to −408 at 632 and 633. The control switches at source 633. The sheet rises into view at 575, makes a large displacement at the 663→664 join, then travels offscreen. The transfer renames Ettan to “Little Kyoto Noodle House”, replaces its photo, and selects the first row. The row is partly offscreen at switch time and visibly selected during dismissal. [Frame-by-frame track](results/track.csv) · [Row film](results/row.mp4) · [Full sheet](results/sheet.mp4) · [Transfer](results/sheet-transfer.mp4).

| Attempt | Mean absolute error, whole 122-frame interval | Observations |
|---|---:|---|
| Initial | 5.8641/255 | At 600 the heading ended at x=922, against donor x=967. The row name was 7 px narrower than the reference at 633. [Evidence](results/attempts/initial.json) |
| Repair 1 | 4.3525 | Correcting text size/tracking, selected-control position, encoder settings, and panel shadow brought the sampled title, row name and detail ink bounds within 2 px. [Evidence](results/attempts/repair-1.json) |
| Repair 2 | 3.9762 | Replaced linear dismissal-background movement with tracked message displacement, and adjusted background bubble, map captions and attachment text. Worst 8×6 cell is grid row 2, column 4 at frame 576, 25.6129/255. The source and candidate both first select at 633. In this frozen sheet candidate the disk bounds coincide, while its glyph shape and color still differ. [Every measured frame](results/frame-errors.csv) · [Actor metrics and transfer](results/metrics.json) · [Visual checkpoints](results/comparison.jpg) |

The second repair ends this experiment’s screenshot-adjustment cycle. The donor remains the geometry and appearance authority. The full-sheet renderer used raw RGB values from the P3-tagged Paper PNGs. The independent control test below isolated that color-handling error. Record the earlier asset comparison as a renderer skill issue. A subsequent production candidate must normalize the ICC profile before composing, then compare rendered actors to independent donor crops. Other unresolved issues include edge/shadow treatment and the source’s opening background detail. The experiment excludes sound and uses Python/FFmpeg to animate exported states. The production film must render and pass gates through its production entry point. A blind reviewer receives anonymized films separately from this builder report.

### Independent control fixture

The candidate in `selection-control/` is a separate editable vector reconstruction after the whole-sheet experiment. The 64×64 donor crop has exclusive bounds (1085,473) to (1149,537). Frame 632 provides the empty ring and frame 633 supplies the selected disk and glyph. Store the native PNGs with their embedded Display P3 ICC profiles and separate normalized sRGB PNGs. Keeping both allows an independent reviewer to check the conversion. The donor observations and artwork are separate files. [Capture atlas](selection-control/atlas.png) · [Fixture, Paper IDs and measurements](selection-control/fixture.json).

The empty ring, selected disk and checkmark ink all match every measured edge to within one pixel. The selected fill’s median RGB is (10,141,247) in the donor and (9,141,247) after Paper’s export is normalized. The control remains editable as an ellipse, circle and check path. The two-location transfer moves the selected control from (26,18) to (174,120) and back. Each chosen slot has 2,436 blue pixels, and the unselected slot has zero. Paper initially preserved a nested clone’s relative flex position despite its markup. Applying absolute positioning through `update_styles` after cloning fixed the failed placement test. This is a documented Paper authoring skill issue. [First failed transfer](results/attempts/selection-transfer-first.json) · [Final upper transfer](selection-control/transfer-upper-srgb.png) · [Final lower transfer](selection-control/transfer-lower-srgb.png).

## Effort and scope

The control setup began at approximately 11:13 UTC. Final full-sheet experiment encodes completed around 11:27 UTC, roughly fourteen elapsed minutes including measurement, state authoring and two corrections. This figure includes tool waits. Summed initial six master-write/export timers were 5.33 s, with the two content-substitution master writes/exports taking 1.66 s. The final four encoding calls took 4.68, 3.37, 2.16 and 0.68 s respectively for full original, full transfer, original row and transfer row. The independent vector fixture required a further edit to the transferred clone placement. Per-route model token billing and separately metered active reasoning time were unavailable. These timings do not establish a comparative speedup over React. The paired React path and blind verdict are separate from this experiment.

## Reproduce

Use Python with OpenCV, Pillow with LittleCMS, NumPy and FFmpeg with libx264. The stored PNG state exports allow offline reproduction. Re-rendering all four sheet/row MP4s into a temporary directory reproduced their SHA-256 hashes byte for byte on this Mac. The standalone control measurement also reproduced all checksummed outputs using the saved reference sRGB ICC profile. `states/*.jsx` are native Paper readbacks including layer IDs and asset references. The images those references represent are in `assets/`. For fresh authoring, local Paper and SF Pro Display are required. Use a separate blank Paper file to keep this evidence file intact.

```sh
cd evidence/paper
python3 measure_track.py ../../donors/04-poke/source.mp4
python3 render.py results/sheet.mp4
python3 render.py --transfer results/sheet-transfer.mp4
python3 render.py --first 625 --end 646 results/row.mp4
python3 render.py --transfer --first 625 --end 646 results/row-transfer.mp4
python3 evaluate.py ../../donors/04-poke/source.mp4
python3 selection_control.py ../../donors/04-poke/source.mp4
shasum -a 256 -c SHA256SUMS
```

Fresh authoring writes new artboards and exports to the current checkout. Run in a disposable working copy. The saved controls can be re-exported directly from the source Paper file, and `evaluate.py` re-runs their decoded measurements.

```sh
python3 author.py --file "$PAPER_TEST_FILE_ID"
python3 selection_control.py ../../donors/04-poke/source.mp4 --author-in-file "$PAPER_TEST_FILE_ID"
```
