---
name: imessage-video
description: Recreate an iMessage film frame-for-frame on HyperFrames, learn reusable iMessage motions directly from donor footage, direct original iMessage films from an ordinary brief, and apply targeted copy or donor-gesture edits to existing projects or MP4s. Portable across coding agents with zero private-repo dependencies.
---

# iMessage Video Skill (HyperFrames)

Build, recreate, learn from, direct, and edit authentic iMessage videos as deterministic, Studio-editable **HyperFrames** projects.

Every deliverable renders from **independent editable HTML/CSS/SVG/GSAP layers**, **independent artwork** (generated or cleared assets), and **independently authored audio**—never by playing or re-encoding the reference MP4.

---

## 1. Route the User's Request First

Always pick one of four routes directly from the user's goal:

| Ordinary Request | Route | Required Action |
|---|---|---|
| **"Recreate this video."** | **Route 1: Recreate** | Match the supplied MP4 frame for frame on its native clock. Check first whether a verified editable project already exists for this exact film (by SHA-256 or project manifest) and reopen it without duplicating. Otherwise run the full MP4 → Editable HyperFrames pipeline, learn any missing motion from the footage during recreation, verify against the reference, and render independently. |
| **"Learn this swipe."** | **Route 2: Learn** | Start from **only the donor MP4 and the user's request** (never require a pre-existing `scene.json`). Identify the target interval, moving layers, and fixed layers. Measure native start position, absolute travel (never self-normalized), direction, timing, overshoot, landing, and fixed-layer drift. Save parameterized recipe code + defaults into `motions/`, render **both** a donor-interval replay preview and a different-content transfer preview, and return both previews + runnable code. |
| **"Make an iMessage film about this."** / **"Make a new film in the style of..."** | **Route 3: Direct** | Ask **once** for an optional reference and clarify only story decisions that change the film. Without a reference, start from the measured iPhone/Messages baseline (`lib/`) and verified motion catalog (`motions/catalog.json`). Select motions strictly from the story goal (e.g. keeping a restaurant heading fixed while browsing photos → moving photo rail beneath fixed header; showing which message is answered → swipe-to-reply). Present proposed shots, a representative phone frame, playable motion previews, and why each movement serves the story. Render after explicit approval. |
| **"Change this line and use the gesture from this clip."** | **Route 4: Edit** | Identify target and donor separately. If target is an existing HyperFrames project, open it cleanly; if target arrives **only as an MP4**, recover its editable layers first via Route 1. Learn/extract the donor gesture via Route 2. Apply ONLY the requested copy and gesture edits, then verify the affected region, surrounding untouched shots, and audio sync. |

---

## 2. Environment & Tooling Route

Check entitlement and local prerequisites before starting:

1. **HyperFrames CLI**: `npx -y hyperframes --version` (Node.js ≥ 22, Chrome/Chromium, FFmpeg).
   - Check `npx -y hyperframes auth status`.
   - HyperFrames Pro's `reverse` workflow requires a paid plan and defaults to embedding source audio/cropped reference sub-assets, which conflicts with independent reconstruction.
   - **Standard open-source route (default)**: Use local `npx -y hyperframes init/check/snapshot/render/diff/measure/audio` + `rea-video` (`survey`/`decompose`, recording whether `--vlm` or deterministic + agent-vision mode ran) + this skill's Python/OpenCV/FFmpeg scripts in `scripts/`.
2. **Python CV & Audio stack**: `python3` (≥ 3.10) with `numpy`, `pillow`, `opencv-python-headless`, `scipy`, `scikit-image`, `soundfile`.
3. **Custom Artwork & Portraits**: Use the executing agent's available image-generation tools for illustrated caller portraits, custom stickers, and editorial photos. Inspect every generated asset at its **final display size** for expression, angle, lighting, proportions, and crop.
4. **Emoji Licensing**: Always record emoji provider, revision, and licence (see `lib/components.mjs` `EMOJI_PROVIDERS`):
   - Default cleared sets: **Google Noto Emoji** (Apache-2.0, `emoji-datasource-google@16.0.0`) or **Twemoji** (CC-BY-4.0, `emoji-datasource-twitter@16.0.0`).
   - Note: Apple Color Emoji artwork (© Apple Inc.) is **not** licensed for commercial redistribution.

---

## 3. Route 1 — MP4 → Editable HyperFrames Recreation

Never stop at a contact sheet or analysis markdown. Execute the complete runnable pipeline:

### Step 1: Recover Clock, Cuts, Dense Storyboard, Events, and Audio Cues
```bash
python3 <SKILL_DIR>/scripts/analyze_video.py <input.mp4> -o work/analysis --run-hf-measure --run-rea-video
python3 <SKILL_DIR>/scripts/storyboard_strip.py <input.mp4> -o work/analysis/storyboard_05s.png --every-sec 0.5 --cols 6 --json-out work/analysis/storyboard.json
```
- Inspect `work/analysis/manifest.json` for exact `width × height`, rational `r_frame_rate`, `presented_frames`, `duration_sec`, hard/UI cuts, and audio LUFS + onsets.
- Inspect `work/analysis/storyboard_05s.png` (and zoomed `--start-frame A --end-frame B --step 1` strips around fast transitions) frame by frame so NO beat, text string, emoji, brand mark, cursor click, or whip transition is missed.
- Record any visual judgment calls (exact cut frames, blur extents, screen-mask escape frames, background gradient hexes).

### Step 2: Measure Layers, Parents, Exact Onsets, Trajectories & Ink Boxes
```bash
# A. Track parent/child swipes & mask escapes
python3 <SKILL_DIR>/scripts/track_layers.py <input.mp4> \
  --start-frame <A> --end-frame <B> \
  --moving-roi <x,y,w,h> --fixed-roi <x,y,w,h> \
  [--screen-box <sx,sy,sw,sh>] -o work/tracks/<shot_track>.json

# B. Measure exact (±0 frame) localized UI state-change onsets (toggles, checkmarks, badges, pills)
python3 <SKILL_DIR>/scripts/measure_ui_events.py onsets <input.mp4> \
  --start-frame <A> --end-frame <B> --roi badge=x,y,w,h -o work/tracks/onsets.json

# C. Extract exact per-frame native (frame, cx, cy) path for flying bubbles, cursors, or cards
python3 <SKILL_DIR>/scripts/measure_ui_events.py path <input.mp4> \
  --start-frame <A> --end-frame <B> --search-roi x,y,w,h --mode diff_centroid --bg-frame <BG> \
  -o work/tracks/path.json

# D. Measure exact native ink bounding boxes (x, y, w, h) for headlines, pills, and cards
python3 <SKILL_DIR>/scripts/measure_ui_events.py boxes <input.mp4> --frame <F> -o work/tracks/boxes_f<F>.json

# E. Sample a 5x5 background/ambient-glow RGB hex grid so CSS radial gradients match exactly
python3 <SKILL_DIR>/scripts/measure_ui_events.py bggrid <input.mp4> --frame <F> --grid 5 -o work/tracks/bg_f<F>.json

# F. Measure exact phone bezel outer box, bezel thickness, and outer corner radius (never guess iPhone border-radius!)
python3 <SKILL_DIR>/scripts/measure_ui_events.py bezel <input.mp4> --frame <F> -o work/tracks/bezel_f<F>.json

# G. Render native pixel-coordinate ruler overlays on key frames for ±2px bubble/keyboard/bezel alignment
python3 <SKILL_DIR>/scripts/storyboard_strip.py <input.mp4> --frames <F1,F2,F3> --ruler --cols 3 --tile-w 640 -o work/analysis/ruler_keyframes.png
```
- **Never eyeball moving paths, UI pop-in frames, bubble positions, or ambient glow opacity**:
  - Drive every flying element, cursor, and camera zoom/pan from `sampleKeyframePath(KEYFRAMES, frame)` in `lib/motion-core.mjs` using `js_keyframes` from `measure_ui_events.py path` (keeping anchor error `< 1.5 px` instead of drifting 10–50 px, and avoiding spurious whip-transition cuts).
  - Match every small UI onset (toggle, checkmark, pill, delivered receipt) to `±0 frames` using `measure_ui_events.py onsets`.
  - Match headline, pill, bubble, keyboard, and bezel coordinates to `±2 px` using `measure_ui_events.py boxes`, `storyboard_strip.py --ruler`, and `fitTextTracking(el, targetWidthPx)` in `lib/motion-core.mjs` so per-shot MAE stays comfortably `≤ 4.5` (well below `6.0`) and ROI p95 stays `≤ 12.0` (below `15.0`).
  - Match ambient color glows and vignette gradients using exact RGB values sampled by `measure_ui_events.py bggrid`.
- Separate **phone/handset movement** from **in-screen content movement**.
- Distinguish **fixed parent layers** (nav header, bezel, status bar) from **moving child layers** (bubbles, inbox list rows, photo rails, sheets, cursors).
- For any object moving outside the phone screen (e.g., mini-app breakout), determine the exact frame it leaves `.im-phone-screen` and place it on `.im-phone-breakout-layer` (outside the screen's `overflow: hidden`).
- For fast motion (> 12 px/frame), enable directional SVG motion blur (`setDirectionalBlur`) or HyperFrames `data-motion-blur="on" data-motion-blur-events="on"` matching measured smear extent and direction.
- Never let an obsolete layer from Shot N survive into Shot N+1: each hard-cut shot owns its own `compositions/shot_XX.html` sub-composition with explicit `[data-start, data-start + data-duration)`.

### Step 3: Author Independent Editable HyperFrames Project & Sound
- For straightforward single-phone films, scaffold via `scripts/build_scene.py work/scene.json -o work/project`.
- **For rich multi-shot launch films** (mixing Messages inbox lists, pinned contacts, zoomed macro bubbles, action pills + cursors, profile carousels, app-icon clusters, kinetic typography slates, and ambient color glows), author bespoke, Studio-editable HyperFrames compositions (`index.html` + `compositions/shot_XX.html`) directly importing `lib/tokens.css`, `lib/components.mjs`, and `lib/motion-core.mjs`!
- Generate custom portraits, avatars, stickers, and photography with the agent's image-generation tool and inspect every asset at final display size. Use cleared vector/Noto/Twemoji icons and brand SVG artwork. **NEVER reference, copy, crop, or embed the source MP4 or its audio.**
- Bind editable copy, theme tokens, and motion parameters through `data-composition-variables` / `data-var-text` / `data-var-src` so removing the source MP4 still allows full rebuild and live text/motion edits.
- Synthesize independent frame-aligned audio (`scripts/synth_sfx.py` with `plucked_bed` + salient UI cues aligned to `manifest.json` onsets and target LUFS within ±2 LU).
- Validate and render on the exact source clock:
```bash
npx -y hyperframes lint work/project --json
npx -y hyperframes render work/project --fps <exact_r_frame_rate> -q high -o work/render.mp4
```

### Step 4: Verify Frame-by-Frame & Iterate Until Every Gate Passes
```bash
python3 <SKILL_DIR>/scripts/diff_sheet.py <input.mp4> work/render.mp4 \
  --shots-json work/analysis/manifest.json \
  -o work/verification/diff_sheet.png --json-out work/verification/diff_summary.json
python3 <SKILL_DIR>/scripts/verify_recreation.py <input.mp4> work/render.mp4 \
  --rois work/rois_spec.json --tracks work/tracks_spec.json \
  --cut-leaks work/cut_leaks.json --event-onsets work/onsets_spec.json \
  --project-dir work/project -o work/verification
```
- **Clock & cuts**: exact `presented_frames`, `W×H`, `fps`, zero missed or extra cuts.
- **Geometry**: native per-axis anchor error ≤ `4 * W / 2000` px on ≥95% frames, ≤ `8 * W / 2000` px max; fixed-layer drift ≤ `2 * W / 2000` px; absolute travel & direction match without self-normalization. **Always anchor each track at its full pre-motion `start_frame` across the entire gesture interval** (never narrow the track window to hide early slide offsets!).
- **Picture error (Whole-Frame AND Localized UI ROIs)**: RGB 0–255 per-shot mean MAE ≤ 6, p95 ≤ 10, **and every designated UI ROI (`--rois work/rois_spec.json`: mascot/portrait, Dynamic Island/header, cards, bubbles, end-card lockup) p95 ≤ 15**. Inspect `work/verification/diff_sheet.png` (Source | Candidate | 4× Diff), fix the **earliest failing frame/shot/ROI**, re-render, and repeat until all mandatory gates pass.
- **Observer check**: inspect side-by-side frames and listen to both soundtracks for portrait identity, expression, emoji, copy, UI state, blur, and sound character.
- **Editability test**: verify project contains zero reference-video paths, remove reference from reach, rebuild and mutate a text variable and motion parameter via `npx -y hyperframes render work/project --variables '{"key":"New Copy","motionScale":1.15}'`, and confirm targeted layers update while surrounding shots remain exact (`MAE == 0.000`).

---

## 4. Route 2 — Learn a Movement Directly From Footage

```bash
python3 <SKILL_DIR>/scripts/learn_motion.py \
  --video <donor.mp4> --start-frame <A> --end-frame <B> \
  --id <motion_slug> --name "<Human Title>" --category <cat> \
  --goal "<Story reason to choose this motion>" \
  --catalog-dir <SKILL_DIR>/motions --render-previews
```
- Works directly from the donor MP4 with **no prior `scene.json`**.
- Automatically discovers moving and fixed ROIs if not supplied (or accepts exact `--moving-roi` / `--fixed-roi`).
- Saves runnable ES module `motions/recipes/<id>.mjs`, updates `motions/catalog.json`, and renders both `<id>_replay.mp4` (donor kinematics) and `<id>_transfer.mp4` (transferred onto different content).
- Verify replay kinematics before promoting into the shared release catalog.

---

## 5. Route 3 — Direct an Original iMessage Film

1. Ask **once** for an optional reference video and only the story decisions that materially affect the film (characters, key plot beat, light/dark mode, aspect ratio).
2. Query the verified motion catalog by story goal:
```bash
python3 <SKILL_DIR>/scripts/director.py --brief "<user goal>" --catalog <SKILL_DIR>/motions/catalog.json
```
3. Present before rendering:
   - Proposed shot-by-shot list with durations and audio cues
   - A rendered representative phone frame (`npx -y hyperframes snapshot`)
   - Playable motion previews (`motions/previews/<id>_replay.mp4` / `_transfer.mp4`)
   - Explicit explanation of why each chosen movement serves the story
4. After approval, compile with `scripts/build_scene.py`, run `npx -y hyperframes check`, render MP4, and perform an observer review noting where the film achieves or loses authentic iMessage feel.

---

## 6. Route 4 — Targeted Copy & Donor-Gesture Edit

1. Separate **target** (film/project to modify) from **donor** (clip supplying the gesture).
2. If target is an existing HyperFrames project, open it in place (`npx -y hyperframes timeline --json` & `scene.json`). If target arrives only as an MP4, recover editable layers via Route 1 first.
3. Learn the donor gesture via Route 2 (`learn_motion.py`) so its exact native kinematics are parameterized.
4. Apply the requested copy change (via `variables` / `scene.json`) and attach the learned donor motion to the target layer.
5. Re-render and verify:
   - Affected region reflects the new copy and donor gesture kinematics
   - Untouched surrounding shots remain pixel-consistent with the pre-edit target
   - Audio cues remain synchronized within ±1 frame.

---

## 7. Files in This Skill

- `SKILL.md` — Routing, contracts, and workflows (this file)
- `INSTALL.md` — Online pinned dependencies and cross-agent installation steps
- `lib/tokens.css` — Measured iOS 26 / iOS 18 light & dark visual tokens and handset rig
- `lib/components.mjs` — Editable HyperFrames DOM/SVG iMessage components & cleared emoji registry
- `lib/motion-core.mjs` — Pure-function-of-frame springs, keyframes, directional blur, and HyperFrames timeline binder
- `lib/scene-layer-engine.mjs` — REA-verified hierarchical `[start, end)` lifetime-culled SVG layer engine
- `motions/catalog.json`, `motions/CATALOG.md`, `motions/recipes/*.mjs`, `motions/previews/*.mp4` — Verified iMessage motion library (75 distinct entries)
- `scripts/analyze_video.py` — Clock, cut (`hyperframes measure cuts` + OpenCV), contact-sheet, `rea-video`, and audio onset analyzer
- `scripts/storyboard_strip.py` — Dense storyboard & frame-by-frame zoom strip + corner/center color sampler
- `scripts/diff_sheet.py` — Side-by-side `Source | Candidate | 4x RGB Diff` visual sheet + per-shot MAE diagnostic reporter
- `scripts/measure_ui_events.py` — Frame-exact (`±0f`) UI onset detector, native-pixel motion-path keyframe extractor, and ink bounding-box measurer
- `scripts/track_layers.py` — Native-pixel moving/fixed layer, parent decomposition, and mask-escape tracker
- `scripts/mp4_to_scene.py` — End-to-end runnable MP4 → editable HyperFrames project synthesizer
- `scripts/learn_motion.py` — Donor-MP4 → parameterized recipe + replay/transfer preview generator
- `scripts/build_scene.py` — Editable `scene.json` → HyperFrames project compiler
- `scripts/edit_from_mp4.py` — MP4-only target + donor-gesture edit pipeline
- `scripts/synth_sfx.py` — Frame-aligned procedural iMessage UI SFX & loudness-matched mix synthesizer
- `scripts/verify_recreation.py` — Native clock, cut, cut-leak, localized UI onset, non-normalized geometry, RGB MAE, audio & independence verifier
- `scripts/director.py` — Story-goal-driven shot & motion selector
- `scripts/project_registry.py` — Verified project lookup preventing duplicate recreation on repeat requests
- `scripts/check_portability.py` — Portability and cleanliness scanner
