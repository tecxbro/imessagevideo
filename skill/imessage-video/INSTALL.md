# Installing the iMessage Video Skill

This skill is portable across **Claude Code, Codex, Antigravity, Cursor, and OpenCode**, with every dependency pinned to an online public source.

## 1. Prerequisites

- **Node.js ≥ 22** and `npx`
- **Google Chrome / Chromium** (used by HyperFrames for deterministic HTML-to-video rendering)
- **FFmpeg & FFprobe** (`brew install ffmpeg` on macOS or `apt install ffmpeg` on Linux)
- **Python 3.10–3.13** (3.12 recommended via `uv venv --python 3.12` so prebuilt `scikit-image` / `scipy` / `opencv` wheels install cleanly without compiling from source)

## 2. Install Pinned Runtime Dependencies

### HyperFrames CLI (open-source authoring & local rendering)
```bash
npm install -g hyperframes@0.9.85
# or invoke directly without global install:
npx -y hyperframes@0.9.85 doctor
```
Upstream reference revision: `https://github.com/heygen-com/hyperframes` @ `66156bf35ebecfe0075d3d01405773ab2792a6f0`

### Python Measurement, Audio & REA Video Stack
```bash
python3 -m venv .venv-imessage-video
.venv-imessage-video/bin/pip install \
  numpy pillow opencv-python-headless scipy scikit-image soundfile \
  "git+https://github.com/JuneYaooo/rea-video.git@86486c6e104b917fb4b6a2d6501134686c05b219"
```

### Pinned Public Reference Sources
- **HyperFrames**: `https://github.com/heygen-com/hyperframes` (`66156bf35ebecfe0075d3d01405773ab2792a6f0`)
- **REA Video**: `https://github.com/JuneYaooo/rea-video` (`86486c6e104b917fb4b6a2d6501134686c05b219`)
- **Reverse Engineer Anything (REA)**: `https://github.com/morluto/rea` (`e94eb2cb6447897fbffb8024415c54bb55449f2e`)
- **Native iMessage UI measurements**: `https://github.com/theswerd/imessage-ui` (`1f132909792ff540501385f91d37ef20629c55b7`)
- **Launch Video Clone motion utilities**: `https://github.com/per-simmons/launch-video-clone` (`7e97ac6488eb61ca4d25affe7fc1da7cfb80b376`)
- **Emoji data & licence terms**: `https://github.com/iamcal/emoji-data` (`e77759c296ed37beb0dbd63908b43d8619509c6d`)
  - Cleared commercial npm emoji packs: `emoji-datasource-google@16.0.0` (Apache-2.0) and `emoji-datasource-twitter@16.0.0` (CC-BY-4.0)

## 3. Install the Skill Into Your Agent

Copy `skill/imessage-video/` into your agent's skill directory:

- **Claude Code**: `~/.claude/skills/imessage-video/` (or `<project>/.claude/skills/imessage-video/`)
- **Codex / OpenCode / Agent Skills standard**: `~/.agents/skills/imessage-video/` (or `<project>/.agents/skills/imessage-video/`)
- **Cursor**: `<project>/.cursor/skills/imessage-video/`
- **Antigravity**: `~/.gemini/antigravity/skills/imessage-video/` (or `<project>/.agents/skills/imessage-video/`)

## 4. Verify Installation in a Clean Workspace

```bash
python3 <SKILL_DIR>/scripts/check_portability.py <SKILL_DIR>
python3 <SKILL_DIR>/scripts/test_regressions.py
```
