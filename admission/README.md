# Automatic admission

Run from the repository with Python 3.12, the locked React dependencies, ffmpeg/ffprobe and an authenticated Codex CLI.

```sh
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -r requirements.txt
npm ci --prefix renderer
.venv/bin/python skill/imessage-video/imvideo.py start
.venv/bin/python skill/imessage-video/imvideo.py gate path/to/request.json
```

A request records route, stable run/id, render and edit_render (arrays of renderer arguments), reference path, ledger, edit_ledger, review_brief and zero-based local review_frames. Keep evidence paths repository-relative. For Learn, add an entry, its donor window [start,end), and drift cases with state name, independent reference PNG, Paper PNG, still-render arguments and geometry ledger. Use the same module for both contents. Film routes pass approved project JSON to both renders. Direct adds reason, alternative, frames, intent and entry pins per beat to its ledger. Edit supplies an allowed-change ledger. The gate copies the request and saves outputs, media hashes, renderer traces, blind observations and failures under evidence/runs. All three gates plus Paper drift for entries must pass. Publication uses a content address, an exclusive lock and compare-and-swap against the earlier revision.

An entry descriptor binds id, family, kind, description, tags, use/avoid, donor path/SHA and frames, device/theme, named states, moving/fixed actors, guide, clip, thumbnail, filmstrip, Paper file/page/artboard/export, implementation and its entire local dependency list. A motion adds phase durations and component ID/revision pins. Include logical size, DPR, OS, light/dark specs (or unsupported variant), camera, gesture and transition type in its guide and tags. A candidate is isolated from director retrieval until publication. Use `library/index.html` to browse or `imvideo.py search` for semantic retrieval. All inspection and execution paths are rooted at this checkout.

When updating Swerdlow, reapply the ordered patches to a new pristine pin, render upstream default and donor variants, run Paper drift and affected film regressions. Remove a patch only after verifying its fixture passes on pristine upstream. Promote the compatible pin and patch set together.

Every five attempts and each donor milestone generate a corrections report. Keep both failed runs and proposals. Adopt a proposed change only after the cited cases, an independent held-out fixture and old approved outcomes pass. Never convert a fix proposal directly into an approved library entry.
