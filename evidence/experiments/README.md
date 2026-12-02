# Poke admission result, December 2, 2026

Open the [editable Paper file](https://app.paper.design/file/01M8V7BPY2E2KR3P99E31SJ0CC/p-1-0). It contains 23 artboards and 246 nodes after the corrected control was drawn. The [Paper MCP readback](paper-mcp.json) identifies the file and artboards. [Paper export results](../paper/README.md) and [React build results](../react/README.md) include timings, repair history and limitations.

| Probe | Observed outcome |
|---|---|
| Frame export | Paper’s native Mesh Gradient moved. CSS keyframes supplied through MCP produced a stationary square after warmup. Use Paper masters with code-driven interpolation for this property. |
| Restaurant sheet | Both paths switch the selected restaurant at source 633. Both were rejected by the fresh reviewer in [the full-sheet experiment](full-sheet-blind/blinded-verdict.json) and [the row experiment](row-blind/blinded-verdict.json). Whole-sheet React replay after two repairs averaged 2.340/255 on [574,675). Paper averaged 3.976/255 on [563,685); those means cover different intervals. The blind comparison used the common 101 frames. |
| Transfer | The critic saw the changed name, photograph and selection. The strict sheet transfer also found differences outside the allowed region and incompatible target photo/empty-control pixels. [Sheet attempt](../runs/6e94e9c107604933bcc7d0db85a0723c/card.json) |
| Isolated control | The [revised editable master and React source](../../candidates/selection-control/precision/) passed measured replay, both three-way state comparisons and a reversed-state transfer. [Independent inspection](../runs/bad2b2fa94394c8f85ee801e19e058d2/blind/blinded-verdict.json) rejected the join, contour and backing. The control stays out of approved search. |
| Historical regressions | Poke switched 12 frames late and lost 2,048 sound samples per channel. Linq omitted the card reaction. Gallery is short by 181 frames. Its archive frame 1049 matches source 1230 much more closely than source 1049. [Regression packet](../regressions/) |

## Stop diagnosis

The sheet first diverges during opening (local 5 is a blind-review witness). Text ink, ring stroke and exit bubble geometry fail in different regions. Changing headline widths alone cannot fix all three. The two measured repairs and both independent implementations are preserved. The entire sheet cannot serve as a verified fallback. Keep its panel, rows, typography and gestures separate when learning their replacements.

The isolated control exposes another failure: its backing is correct in the production still and 2 RGB levels too dark in the MP4. The check tip also differs by about one pixel. The first transfer exceeded its outside-region budget. A CRF-0 H.264 probe was refused by the pinned renderer. A compatible precision encode using PNG intermediates and CRF 1 passed transfer; the second blind decision remained negative. The [direct pixel probe](../runs/bad2b2fa94394c8f85ee801e19e058d2/color-pipeline.json) isolates the backing change to the movie pipeline. The visible glyph difference is a separate authoring issue. A useful discriminating fixture for future work is a gray ramp, a blue disk, and a white diagonal passed through the same source clock, color conversion and delivery codec. The preserved editable masters can be used to test that fixture without rebuilding the full sheet.

Technical admission is blocked for these entries. No approved fallback is available. Full Poke assembly, the other five donor films, GENIC direction and the four-component/four-motion budget reforecast have not been reached. Initial route budgets remain planning estimates.
