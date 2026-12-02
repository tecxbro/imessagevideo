# Verifying a render

Run these commands from the repository root with Python 3.12 and the repository requirements installed. FFmpeg and FFprobe must be available on PATH. The side-by-side export needs an FFmpeg build with libx264 and drawtext. All frame intervals are half open. Frame zero is the first decoded presentation frame. Rectangles use delivery pixels as `[left,top,width,height]`.

## Replay

```sh
python verification/media.py compare donors/04-poke/source.mp4 path/to/render.mp4 \
  --ledger verification/fixtures/04-poke.json --output path/to/attempt/replay.json
python verification/media.py pair donors/04-poke/source.mp4 path/to/render.mp4 \
  --output path/to/attempt/playback.mp4
```

Write the event and actor ledger from independent donor observations before examining the candidate. Pin the donor SHA-256. Give each moving actor, text run, fixed landmark and state control its own bounded region and observable. The fixture for Poke contains one check specifically for the historical defect. A film ledger must additionally cover the rest of the story, including every cut and state change. For text, the ledger, native-size text-ink comparisons and independent visual review must establish the actual words, line wraps and glyphs. A color landmark alone measures geometry and presence. The film release also needs a render provenance record, transfer and blind review.

In a full film ledger use `"scope":"film","audio":"exact"`. Every decoded presentation boundary, including the end of the final frame, is compared as a rational timestamp. Exact audio compares every decoded channel sample, the sample presentation clock, sample rate, layout, starting offset and stream tail. This supports checking the original audio mix after remux. For mute source and render, both sets of decoded audio streams must be empty.

A bounded visual candidate can use `"scope":"visual-excerpt","audio":"visual-only"` with `--reference-start N --candidate-start M --length L`. For a short candidate exported from frame zero use `M=0`. The report flags audio as unmeasured. Full-film timing or sound cannot be inferred from an excerpt.

Each actor declares a search rectangle, RGB lower and upper bounds, optional color-channel differences, minimum foreground pixel count, a half-open interval and an independently observed present or absent frame. Use `largest_component` when neighboring objects share the color. The verifier records the actual donor and candidate XYWH per frame, their state changes, worst geometry and local error. Source witnesses guard against an empty or incorrect detector silently passing. Both edges, position and size have a 2 px tolerance. Events have a one-frame tolerance. `max_roi_mae` can enforce a local appearance bound for a calibrated region. The global/grid report records every pixel at delivery size without using the mean as a release threshold.

The pair uses one label strip above each picture, preserves source presentation times including variable frame rate and keeps the two original audio sets selectable on a complete comparison. Excerpts are silent. The exporter decodes the resulting file to check frame count, every timestamp and the audio of a complete comparison before replacing the output. Supply the anonymized review packet separately to the blind critic.

## Transfer

```sh
python verification/media.py transfer path/to/baseline.mp4 path/to/substitution.mp4 \
  --ledger path/to/substitution-ledger.json --output path/to/attempt/transfer.json
```

The independent transfer ledger pins `reference_sha256` to the baseline render and declares `audio`, `noise_floor` in RGB code values, `outside_changed_fraction` and `edits`. Prefer losslessly rendered comparison evidence and a zero outside budget. Each edit contains an id, interval, authorized ROI, positive `min_changed_fraction` and a witness. The verifier measures changed pixels throughout the timeline, checks areas outside all authorized rectangles on every frame and requires the edited content to meet its witness. Use a transfer specifically chosen to distinguish an editable implementation from baked visuals.

For a selection transfer, specify `witness.frame`, the same color/geometry detector fields as a replay actor, and the independently expected `expected_sizes_xywh`. For changed artwork or copy in an unchanged frame, specify `kind: "reference-crop"`, a native-size target `roi`, `frame`, a relative `path` to the expected PNG, its `sha256` and `max_mae`. For an exact edit to visible copy, use `kind: "text"`, native-size `roi`, `frame`, `baseline` and `expected` strings, and install Tesseract with English data. The verifier reads the pixels independently in both renders. A moving edit mask can use `frame_rois`, one rectangle or null per frame in the interval. Generate expected targets independently of the candidate rendering path. The changed render must match the target and the baseline must visibly differ.

## Paper drift

```sh
python verification/media.py drift path/to/donor-state.png path/to/react-state.png \
  --paper path/to/paper-export.png --ledger path/to/drift.json --output path/to/attempt/drift.json
```

Export identical viewport, display scale, content, fonts, theme and color profile. The ledger pins the donor state image hash and assigns each static actor its own RGB detector, ROI, positive minimum pixels, `max_rgb_mae` and `max_alpha_mae`. Each of the three pairs must pass. The verifier converts embedded color profiles through LittleCMS to sRGB and interprets untagged delivery RGB as sRGB. Native-size geometry, per-channel color, alpha and original profile hashes are recorded.

## Reproduce the historical negative tests

```sh
python verification/regressions.py --output /tmp/imessage-regressions
python -m unittest discover -s verification -p test_media.py -v
```

The regression runner recovers the archived Remotion files from Git commit `3725586b8fe3759008046001c9deee0fb7c75db7`, verifies both candidate hashes, exercises each detector against a known positive and compares each entire archived film. It requires the specific defects to be found. It also regenerates the two synchronized clips for visual inspection. In a shallow checkout fetch the archive ref or provide `--archive-dir` pointing to its extracted `imessage-recreations/deliverables/`. The committed results and clips are in [evidence/regressions](../evidence/regressions/README.md).

## Held-out retrieval

```sh
python verification/retrieval.py --stage --output /tmp/retrieval-stage.json
python verification/retrieval.py --output /tmp/retrieval-complete.json
```

The independent briefs use the same approved motion index and search implementation as normal direction. If a family is absent, its cases require abstention. Critical confusable cases require the intended family in first place. At least 90% of the remaining positive briefs must retrieve the intended family in the top three. A query with no suitable motion must abstain. The report preserves ranking, chosen revision and decision. An empty index can pass the current-edition abstention check. A full-suite pass also requires all three positive families in the approved index. Extend the independent test bank when admitting new families, and never add query-specific aliases to the director.
