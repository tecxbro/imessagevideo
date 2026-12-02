#!/usr/bin/env python3
"""
build_scene.py — Editable Scene Spec (scene.json) -> HyperFrames Project Compiler

Compiles a structured, editable iMessage film specification (`scene.json`) into a
clean HyperFrames project with:
  - Root `index.html` with `data-composition-variables` (editable copy, theme, motion params)
  - Independent `compositions/shot_XX.html` sub-compositions (zero obsolete-layer leaks across cuts!)
  - Local `lib/tokens.css`, `lib/components.mjs`, `lib/motion-core.mjs`
  - Independently synthesized SFX/mix `<audio>` tracks aligned to native frame timestamps
  - Zero reference-video embeds (100% independent rendering)
"""

import argparse
import json
import shutil
from pathlib import Path

from synth_sfx import render_cue_plan


def render_shot_html(shot: dict, global_cfg: dict, idx: int) -> str:
    shot_id = shot["id"]
    w = int(global_cfg["width"])
    h = int(global_cfg["height"])
    fps = float(global_cfg["fps"])
    dur = float(shot["duration_sec"])
    theme = shot.get("theme", global_cfg.get("theme", "light"))
    dark_cls = "im-dark" if theme == "dark" else ""
    bg_css = shot.get("backdrop_css", "linear-gradient(155deg, #e8eef7 0%, #cfd9e8 100%)" if theme == "light" else "linear-gradient(155deg, #111521 0%, #090b10 100%)")

    phone = shot.get("phone", {})
    has_cap = bool(shot.get("caption"))
    phone_scale = float(phone.get("scale", min(w, h) / (1120.0 if has_cap else 1060.0)))
    phone_x = float(phone.get("x", w / 2.0))
    phone_y = float(phone.get("y", h / 2.0 + (28.0 if has_cap else 0.0)))

    shot_json = json.dumps(shot, ensure_ascii=False)
    return f"""<template>
  <style>
    #root {{
      position: absolute;
      inset: 0;
      background: {bg_css};
      overflow: hidden;
    }}
    .shot-phone-anchor {{
      position: absolute;
      left: {phone_x}px;
      top: {phone_y}px;
      width: 426px;
      height: 898px;
      margin-left: -213px;
      margin-top: -449px;
      transform-origin: center center;
    }}
    .caption-pill {{
      position: absolute;
      left: 50%;
      top: 22px;
      transform: translateX(-50%);
      padding: 8px 18px;
      border-radius: 999px;
      background: rgba(15, 23, 42, 0.82);
      color: #ffffff;
      font-size: 18px;
      font-weight: 700;
      letter-spacing: -0.01em;
      z-index: 80;
      white-space: nowrap;
    }}
  </style>
  <div id="root" data-composition-id="{shot_id}" data-width="{w}" data-height="{h}" class="im-stage {dark_cls}">
    <div id="{shot_id}-phone-rig" class="shot-phone-anchor">
      <div class="im-phone-chassis">
        <div class="im-dynamic-island"></div>
        <div id="{shot_id}-screen" class="im-phone-screen"></div>
        <div id="{shot_id}-breakout" class="im-phone-breakout-layer"></div>
        <div class="im-home-indicator"></div>
      </div>
    </div>
    <div id="{shot_id}-overlay" style="position:absolute;inset:0;pointer-events:none;z-index:75;"></div>
  </div>
  <script type="module">
    import {{
      renderStatusBar,
      renderNavHeader,
      renderBubble,
      renderTypingIndicator,
      renderComposer,
      renderKeyboard,
      renderPhotoRailCard,
      renderCallOverlay,
      renderPhotoPager,
      renderLinkCard,
      renderNotificationBanner,
      renderCallPill,
    }} from "../lib/components.mjs";
    import {{ kf, clamp, lerp, EASINGS, applyTypingDots, normalizedSpringOffset }} from "../lib/motion-core.mjs";

    const SHOT = {shot_json};
    const VARS = (window.__hyperframes && window.__hyperframes.getVariables) ? window.__hyperframes.getVariables() : {{}};
    const DARK = SHOT.theme === "dark";
    const screen = document.getElementById("{shot_id}-screen");
    const breakout = document.getElementById("{shot_id}-breakout");
    const phoneRig = document.getElementById("{shot_id}-phone-rig");
    const overlay = document.getElementById("{shot_id}-overlay");

    // Resolve editable variable overrides
    const contactName = (SHOT.contact_var && VARS[SHOT.contact_var]) || SHOT.contact_name || "Alex";
    const statusTime = VARS.statusTime || SHOT.status_time || "9:41";
    const motionScale = typeof VARS.motionScale === "number" ? VARS.motionScale : 1.0;

    // Build screen DOM cleanly for this shot only (guarantees zero obsolete-layer leak from prior shots)
    let innerHtml = renderStatusBar({{ time: statusTime, dark: DARK }});
    if (SHOT.mode === "call") {{
      innerHtml += renderCallOverlay({{
        id: "{shot_id}-call",
        callerName: contactName,
        callState: SHOT.call_state || "00:12",
        portraitSrc: SHOT.portrait_src || null,
        brandLabel: SHOT.brand_label || "iMessage Audio",
      }});
    }} else {{
      innerHtml += renderNavHeader({{
        id: "{shot_id}-nav",
        contactName,
        initials: SHOT.contact_initials || contactName.slice(0, 1).toUpperCase(),
        avatarSrc: SHOT.avatar_src || null,
        unreadCount: SHOT.unread_count || "",
      }});

      let transcriptItems = "";
      if (SHOT.date_label) {{
        transcriptItems += `<div class="im-date-sep">${{SHOT.date_label}}</div>`;
      }}
      for (const m of (SHOT.messages || [])) {{
        const txt = (m.var_id && VARS[m.var_id]) ? VARS[m.var_id] : m.text;
        transcriptItems += renderBubble({{
          id: `${{SHOT.id}}-${{m.id}}`,
          direction: m.direction || "outgoing",
          service: m.service || "imessage",
          text: txt,
          tail: m.tail !== false,
          newGroup: !!m.new_group,
          status: m.status || "",
          replyTo: m.reply_to || null,
          tapback: m.tapback || null,
          varTextId: m.var_id || null,
          dark: DARK,
          hasSwipeReply: !!m.swipe_reply,
        }});
      }}
      if (SHOT.notification_banner) {{
        transcriptItems = renderNotificationBanner(SHOT.notification_banner) + transcriptItems;
      }}
      if (SHOT.link_card) {{
        transcriptItems += renderLinkCard(SHOT.link_card);
      }}
      if (SHOT.photo_rail) {{
        const heading = (SHOT.photo_rail.heading_var && VARS[SHOT.photo_rail.heading_var]) || SHOT.photo_rail.heading;
        transcriptItems += `<div style="margin-top:12px;">${{renderPhotoRailCard({{
          id: `${{SHOT.id}}-rail`,
          heading,
          subtitle: SHOT.photo_rail.subtitle || "",
          photos: SHOT.photo_rail.photos || [],
        }})}}</div>`;
      }}
      if (SHOT.photo_pager) {{
        transcriptItems += renderPhotoPager({{
          id: `${{SHOT.id}}-pager`,
          photos: SHOT.photo_pager.photos || [],
          activeIndex: 0,
        }});
      }}
      if (SHOT.call_pill) {{
        transcriptItems += `<div style="margin-top:12px;display:flex;justify-content:center;">${{renderCallPill(SHOT.call_pill)}}</div>`;
      }}
      if (SHOT.typing) {{
        transcriptItems += renderTypingIndicator({{ id: `${{SHOT.id}}-typing`, dark: DARK }});
      }}
      innerHtml += `<div class="im-transcript"><div id="${{SHOT.id}}-transcript-inner" class="im-transcript-inner">${{transcriptItems}}</div></div>`;
      innerHtml += renderComposer({{
        id: `${{SHOT.id}}-composer`,
        text: SHOT.composer_text || "",
        showSend: !!SHOT.composer_text,
      }});
      if (SHOT.show_keyboard) {{
        innerHtml += renderKeyboard({{ id: `${{SHOT.id}}-kbd` }});
      }}
    }}
    screen.innerHTML = innerHtml;

    if (SHOT.breakout_item) {{
      const bi = SHOT.breakout_item;
      breakout.innerHTML = `<div id="${{SHOT.id}}-breakout-el" style="position:absolute;left:${{bi.x}}px;top:${{bi.y}}px;width:${{bi.w}}px;height:${{bi.h}}px;border-radius:18px;overflow:hidden;box-shadow:0 22px 48px rgba(0,0,0,0.32);">${{
        bi.src ? `<img src="${{bi.src}}" alt="${{bi.label || ''}}" style="width:100%;height:100%;object-fit:cover;display:block;"/>` : `<div style="width:100%;height:100%;background:${{bi.bg || '#ff6b35'}};display:flex;align-items:center;justify-content:center;color:#fff;font-size:28px;font-weight:700;">${{bi.label || 'HERO'}}</div>`
      }}</div>`;
    }}

    if (SHOT.caption) {{
      const capText = (SHOT.caption_var && VARS[SHOT.caption_var]) || SHOT.caption;
      overlay.innerHTML = `<div class="caption-pill">${{capText}}</div>`;
    }}

    // Pure-function-of-time animation renderer
    function drawShot(t) {{
      // 1. Phone rig camera transform
      const pCam = SHOT.phone_motion || {{}};
      const px = pCam.x ? kf(t, pCam.x) : 0;
      const py = pCam.y ? kf(t, pCam.y) : 0;
      const ps = pCam.scale ? kf(t, pCam.scale) : {phone_scale:.5f};
      const pr = pCam.rot ? kf(t, pCam.rot) : 0;
      phoneRig.style.transform = `translate3d(${{px.toFixed(2)}}px, ${{py.toFixed(2)}}px, 0) scale(${{ps.toFixed(4)}}) rotate(${{pr.toFixed(2)}}deg)`;

      // 2. Messages entrances, swipe-to-reply, and Tapbacks
      for (const m of (SHOT.messages || [])) {{
        const el = document.getElementById(`${{SHOT.id}}-${{m.id}}`);
        if (!el) continue;
        const enterT = m.enter_sec ?? 0;
        const enterDur = m.enter_dur_sec ?? 0.42;
        if (t < enterT) {{
          el.style.opacity = "0";
          el.style.transform = `translate3d(0, 26px, 0) scale(0.88)`;
          continue;
        }}
        const u = clamp((t - enterT) / enterDur, 0, 1);
        const sp = 1 - normalizedSpringOffset(u, enterDur, 0.73, 11.9);
        let tx = 0;
        let ty = lerp(26, 0, sp);
        let sc = lerp(0.88, 1.0, sp);
        const op = clamp(u * 4.5, 0, 1);

        // Optional swipe-to-reply gesture + left-gutter reply arrow reveal
        if (m.swipe_reply) {{
          const sr = m.swipe_reply;
          const dist = (sr.distance_px ?? 72) * motionScale;
          const sStart = sr.start_sec ?? 0.6;
          const sPeak = sr.peak_sec ?? (sStart + 0.32);
          const sEnd = sr.end_sec ?? (sPeak + 0.35);
          let swipeTx = 0;
          if (t >= sStart && t <= sEnd) {{
            if (t <= sPeak) {{
              swipeTx = dist * EASINGS.easeOutQuart(clamp((t - sStart) / Math.max(1e-4, sPeak - sStart), 0, 1));
            }} else {{
              swipeTx = dist * (1 - EASINGS.iosSpring(clamp((t - sPeak) / Math.max(1e-4, sEnd - sPeak), 0, 1)));
            }}
            tx += swipeTx;
          }}
          const arrow = document.getElementById(`${{SHOT.id}}-${{m.id}}-reply-arrow`);
          if (arrow) {{
            const ap = clamp(swipeTx / Math.max(1, dist * 0.8), 0, 1);
            arrow.style.opacity = ap.toFixed(3);
            arrow.style.transform = `scale(${{(0.5 + 0.55 * ap).toFixed(3)}})`;
          }}
        }}
        el.style.opacity = op.toFixed(3);
        el.style.transform = `translate3d(${{tx.toFixed(2)}}px, ${{ty.toFixed(2)}}px, 0) scale(${{sc.toFixed(4)}})`;

        if (m.tapback) {{
          const tb = document.getElementById(`${{SHOT.id}}-${{m.id}}-tapback`);
          if (tb) {{
            const tbStart = m.tapback.enter_sec ?? (enterT + 0.45);
            const tbU = clamp((t - tbStart) / 0.32, 0, 1);
            const tbScale = t < tbStart ? 0 : EASINGS.easeOutBack(tbU);
            tb.style.opacity = t < tbStart ? "0" : "1";
            tb.style.transform = `scale(${{tbScale.toFixed(4)}})`;
          }}
        }}
      }}

      // 2b. Live ticking call timer in call mode
      if (SHOT.mode === "call" && SHOT.call_start_sec != null) {{
        const timerEl = document.getElementById(`${{SHOT.id}}-call-timer`);
        if (timerEl) {{
          const sec = Math.floor(SHOT.call_start_sec + t);
          const mm = String(Math.floor(sec / 60)).padStart(2, "0");
          const ss = String(sec % 60).padStart(2, "0");
          const suffix = SHOT.call_suffix ? ` · ${{SHOT.call_suffix}}` : "";
          timerEl.textContent = `${{mm}}:${{ss}}${{suffix}}`;
        }}
      }}

      // 2c. Photo pager paging animation
      if (SHOT.photo_pager) {{
        const pTrack = document.getElementById("{shot_id}-pager-track");
        const pDotsWrap = document.getElementById("{shot_id}-pager-dots");
        const pDots = pDotsWrap ? pDotsWrap.querySelectorAll(".im-pager-dot") : [];
        if (pTrack) {{
          const pStart = SHOT.photo_pager.start_sec ?? 0.5;
          const pDur = SHOT.photo_pager.duration_sec ?? 0.8;
          const pu = clamp((t - pStart) / Math.max(1e-4, pDur), 0, 1);
          const pageOffset = -350 * EASINGS.easeInOutCubic(pu);
          pTrack.style.transform = `translate3d(${{pageOffset.toFixed(2)}}px, 0, 0)`;
          const activeIdx = pu >= 0.5 ? 1 : 0;
          pDots.forEach((dot, i) => {{
            dot.style.background = i === activeIdx ? "var(--im-blue-solid)" : "rgba(142,142,147,0.45)";
          }});
        }}
      }}

      // 3. Typing indicator dots + window
      if (SHOT.typing) {{
        const typEl = document.getElementById(`${{SHOT.id}}-typing`);
        if (typEl) {{
          const show = t >= (SHOT.typing.start_sec ?? 0) && t < (SHOT.typing.end_sec ?? 999);
          typEl.style.opacity = show ? "1" : "0";
          applyTypingDots(typEl, t);
        }}
      }}

      // 4. Photo rail horizontal browse beneath fixed heading
      if (SHOT.photo_rail) {{
        const track = document.getElementById(`${{SHOT.id}}-rail-track`);
        if (track) {{
          const rStart = SHOT.photo_rail.start_sec ?? 0.4;
          const rDur = SHOT.photo_rail.duration_sec ?? 1.4;
          const travelX = (SHOT.photo_rail.travel_px ?? -240) * motionScale;
          const ru = clamp((t - rStart) / Math.max(1e-4, rDur), 0, 1);
          const rx = travelX * EASINGS.easeInOutCubic(ru);
          track.style.transform = `translate3d(${{rx.toFixed(2)}}px, 0, 0)`;
        }}
      }}

      // 5. Screen-mask breakout object
      if (SHOT.breakout_item) {{
        const bEl = document.getElementById(`${{SHOT.id}}-breakout-el`);
        const bi = SHOT.breakout_item;
        if (bEl) {{
          const bStart = bi.start_sec ?? 0.3;
          const bDur = bi.duration_sec ?? 0.9;
          const bu = clamp((t - bStart) / Math.max(1e-4, bDur), 0, 1);
          const bp = EASINGS.easeOutQuart(bu);
          const bx = lerp(0, (bi.travel_x ?? 180) * motionScale, bp);
          const by = lerp(0, (bi.travel_y ?? -90) * motionScale, bp);
          const bsc = lerp(bi.start_scale ?? 0.85, bi.end_scale ?? 1.35, bp);
          const brot = lerp(0, bi.rot_deg ?? -8, bp);
          bEl.style.transform = `translate3d(${{bx.toFixed(2)}}px, ${{by.toFixed(2)}}px, 0) scale(${{bsc.toFixed(4)}}) rotate(${{brot.toFixed(2)}}deg)`;
        }}
      }}

      // 6. Transcript scroll
      if (SHOT.scroll_y) {{
        const inner = document.getElementById(`${{SHOT.id}}-transcript-inner`);
        if (inner) {{
          const sy = kf(t, SHOT.scroll_y);
          inner.style.transform = `translate3d(0, ${{sy.toFixed(2)}}px, 0)`;
        }}
      }}
    }}

    const S = {{ t: 0 }};
    const tl = window.gsap.timeline({{ paused: true }});
    tl.to(S, {{ t: {dur:.6f}, duration: {dur:.6f}, ease: "none", onUpdate: () => drawShot(S.t) }}, 0);
    drawShot(0);
    window.__timelines = window.__timelines || {{}};
    window.__timelines["{shot_id}"] = tl;
  </script>
</template>
"""


def compile_scene(scene_path: Path, out_dir: Path, skill_lib_dir: Path):
    spec = json.loads(scene_path.read_text())
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "compositions").mkdir(exist_ok=True)
    (out_dir / "lib").mkdir(exist_ok=True)
    (out_dir / "assets").mkdir(exist_ok=True)

    # Copy reusable skill runtime libs into project so it is 100% self-contained & editable
    for fname in ("tokens.css", "components.mjs", "motion-core.mjs"):
        shutil.copy2(skill_lib_dir / fname, out_dir / "lib" / fname)

    # Copy any declared local assets
    for src_rel, dst_rel in spec.get("copy_assets", {}).items():
        src_p = (scene_path.parent / src_rel).resolve()
        dst_p = out_dir / dst_rel
        dst_p.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src_p, dst_p)

    # Persist editable scene.json inside project
    shutil.copy2(scene_path, out_dir / "scene.json")

    w = int(spec["width"])
    h = int(spec["height"])
    fps = float(spec["fps"])
    shots = spec["shots"]

    # Compute exact shot start times and total duration
    t_cursor = 0.0
    shot_hosts = []
    for i, shot in enumerate(shots):
        dur = float(shot["duration_sec"])
        shot_html = render_shot_html(shot, spec, i)
        (out_dir / "compositions" / f"{shot['id']}.html").write_text(shot_html)
        shot_hosts.append(
            f'      <div id="{shot["id"]}" class="clip" data-composition-id="{shot["id"]}" '
            f'data-composition-src="compositions/{shot["id"]}.html" '
            f'data-start="{t_cursor:.6f}" data-duration="{dur:.6f}" '
            f'data-track-index="1" data-track-kind="graphics" '
            f'data-width="{w}" data-height="{h}"></div>'
        )
        t_cursor += dur

    total_dur = float(spec.get("duration_sec", t_cursor))

    # Synthesize independent audio track if audio_plan present
    audio_tag = ""
    if spec.get("audio_plan"):
        plan = dict(spec["audio_plan"])
        plan.setdefault("duration_sec", total_dur)
        plan.setdefault("fps", fps)
        wav_path = out_dir / "assets" / "soundtrack.wav"
        render_cue_plan(plan, wav_path, target_lufs=plan.get("target_lufs", -16.0))
        audio_tag = f'      <audio id="main-sfx-mix" class="clip" src="assets/soundtrack.wav" data-start="0" data-duration="{total_dur:.6f}" data-volume="1" data-track-index="2"></audio>'

    variables = spec.get("variables", [])
    vars_attr = json.dumps(variables, ensure_ascii=False).replace("'", "&#39;")
    mb_attrs = ' data-motion-blur="on" data-motion-blur-shutter="240" data-motion-blur-events="on"' if spec.get("motion_blur", False) else ""

    index_html = f"""<!doctype html>
<html lang="en" data-composition-variables='{vars_attr}'>
<head>
  <meta charset="utf-8" />
  <title>{spec.get('title', 'iMessage Film')}</title>
  <link rel="stylesheet" href="lib/tokens.css" />
  <script src="https://cdn.jsdelivr.net/npm/gsap@3/dist/gsap.min.js"></script>
  <style>
    html, body {{ margin: 0; padding: 0; background: #000; }}
    #root {{ position: relative; width: {w}px; height: {h}px; overflow: hidden; }}
    .clip {{ position: absolute; inset: 0; }}
  </style>
</head>
<body>
  <div id="root" data-composition-id="main" data-start="0" data-duration="{total_dur:.6f}" data-width="{w}" data-height="{h}" data-fps="{fps}"{mb_attrs}>
{chr(10).join(shot_hosts)}
{audio_tag}
  </div>
  <script>
    window.__timelines = window.__timelines || {{}};
    window.__timelines["main"] = gsap.timeline({{ paused: true }});
  </script>
</body>
</html>
"""
    (out_dir / "index.html").write_text(index_html)
    print(f"Compiled HyperFrames project to {out_dir} ({len(shots)} shots, {total_dur:.3f}s @ {fps} fps, {w}x{h})")


def main():
    ap = argparse.ArgumentParser(description="Compile editable scene.json into a HyperFrames project.")
    ap.add_argument("scene_json", type=Path)
    ap.add_argument("-o", "--out", type=Path, required=True)
    args = ap.parse_args()

    skill_lib_dir = Path(__file__).resolve().parent.parent / "lib"
    compile_scene(args.scene_json, args.out, skill_lib_dir)


if __name__ == "__main__":
    main()
