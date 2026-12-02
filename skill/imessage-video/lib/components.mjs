/**
 * iMessage Video Skill — Editable HyperFrames DOM/SVG Component Library
 * Zero external runtime framework required; deterministic for frame-by-frame Chrome rendering.
 *
 * Geometry sources:
 *  - Bubble tail cubic Beziers traced from iOS 26 Messages (theswerd/imessage-ui @ 1f13290)
 *  - Typing indicator dimensions from ChatKit (57.5x35 balloon, 8.5px dots @ 12.5px pitch)
 *  - Emoji licensing metadata tracks provider, revision, and licence explicitly
 */

/** Traced iOS 26 cubic Bezier tail path inside a 22x28 box. */
const TAIL_SEGMENTS = [
  [-0.442, -13.682, -3.003, -8.238, -7.457, -4.87],
  [-9.101, -3.553, -10.598, -1.75, -10.513, 0.463],
  [-10.766, 2.71, -8.409, 4.088, -8.319, 6.13],
  [-8.33, 6.55, -8.6, 6.75, -9.0, 6.698],
  [-14.001, 6.333, -17.413, 1.539, -22.0, 0],
];

export function buildTailSvg(side = "right", fillColor = "#0088ff", scale = 1) {
  const w = 22 * scale;
  const h = 21.2 * scale;
  const hang = 6.8 * scale;
  const mx = (x) => (side === "right" ? w + x * scale : -x * scale);
  const my = (y) => h + y * scale;
  const fmt = (n) => Number(n.toFixed(3)).toString();
  const d = [
    `M${fmt(mx(-22))},${fmt(my(-21.2))}`,
    `L${fmt(mx(0))},${fmt(my(-21.2))}`,
    `L${fmt(mx(0))},${fmt(my(-19.203))}`,
    ...TAIL_SEGMENTS.map(
      ([x1, y1, x2, y2, x, y]) =>
        `C${fmt(mx(x1))},${fmt(my(y1))} ${fmt(mx(x2))},${fmt(my(y2))} ${fmt(mx(x))},${fmt(my(y))}`,
    ),
    "Z",
  ].join(" ");
  return `<svg class="im-bubble-tail" viewBox="0 0 ${fmt(w)} ${fmt(h + hang)}" width="${fmt(w)}" height="${fmt(h + hang)}" aria-hidden="true"><path d="${d}" fill="${fillColor}"/></svg>`;
}

/**
 * Emoji asset registry & licence disclosure.
 * Source reference: iamcal/emoji-data @ e77759c296ed37beb0dbd63908b43d8619509c6d
 *  - noto: Google Noto Emoji v2.051 — Apache License 2.0 (commercial-cleared)
 *  - twemoji: Twemoji fork v17.0.1 — CC-BY 4.0 (commercial-cleared with attribution)
 *  - system: OS system font (Apple Color Emoji on macOS — NOT licensed for commercial redistribution)
 */
export const EMOJI_PROVIDERS = {
  noto: {
    provider: "Google Noto Emoji (via iamcal/emoji-data)",
    revision: "e77759c296ed37beb0dbd63908b43d8619509c6d / noto-emoji v2.051",
    license: "Apache-2.0",
    commercialCleared: true,
    cdnPattern: (codepoint) =>
      `https://cdn.jsdelivr.net/npm/emoji-datasource-google@16.0.0/img/google/64/${codepoint}.png`,
  },
  twemoji: {
    provider: "Twemoji (via iamcal/emoji-data)",
    revision: "e77759c296ed37beb0dbd63908b43d8619509c6d / twemoji v17.0.1",
    license: "CC-BY-4.0",
    commercialCleared: true,
    cdnPattern: (codepoint) =>
      `https://cdn.jsdelivr.net/npm/emoji-datasource-twitter@16.0.0/img/twitter/64/${codepoint}.png`,
  },
  system: {
    provider: "Host OS Emoji Font",
    revision: "host-local",
    license: "Proprietary OS font (Apple Color Emoji non-commercial)",
    commercialCleared: false,
    cdnPattern: null,
  },
};

export function emojiToCodepoint(str) {
  return [...str]
    .map((ch) => ch.codePointAt(0).toString(16))
    .filter((cp) => cp !== "fe0f")
    .join("-");
}

export function renderEmojiHtml(emoji, { provider = "noto", localDir = null, size = 24 } = {}) {
  const cp = emojiToCodepoint(emoji);
  if (localDir) {
    return `<img class="im-emoji" data-emoji-provider="${provider}" data-emoji-codepoint="${cp}" src="${localDir}/${cp}.png" alt="${emoji}" style="width:${size}px;height:${size}px;display:inline-block;vertical-align:-0.18em;" />`;
  }
  return `<span class="im-emoji-glyph" data-emoji-provider="${provider}" style="font-family:var(--im-font-emoji);font-size:${size}px;line-height:1;">${emoji}</span>`;
}

export function renderStatusBar({ time = "9:41", dark = false } = {}) {
  const fg = dark ? "#ffffff" : "#000000";
  return `
  <div class="im-status-bar" data-slot="status-bar" style="color:${fg}">
    <span class="im-status-time" data-var-text="statusTime">${time}</span>
    <div style="display:flex;align-items:center;gap:6px;">
      <svg width="18" height="12" viewBox="0 0 18 12" fill="${fg}" aria-hidden="true">
        <rect x="0" y="7" width="3" height="5" rx="1"/>
        <rect x="4.5" y="5" width="3" height="7" rx="1"/>
        <rect x="9" y="2.5" width="3" height="9.5" rx="1"/>
        <rect x="13.5" y="0" width="3" height="12" rx="1"/>
      </svg>
      <svg width="16" height="12" viewBox="0 0 16 12" fill="none" stroke="${fg}" stroke-width="1.6" stroke-linecap="round" aria-hidden="true">
        <path d="M1.5 4.2C5.2 0.8 10.8 0.8 14.5 4.2"/>
        <path d="M4.2 7.2C6.4 5.2 9.6 5.2 11.8 7.2"/>
        <circle cx="8" cy="10.2" r="1.2" fill="${fg}" stroke="none"/>
      </svg>
      <svg width="26" height="12" viewBox="0 0 26 12" fill="none" aria-hidden="true">
        <rect x="0.7" y="0.7" width="21.6" height="10.6" rx="3" stroke="${fg}" stroke-opacity="0.45" stroke-width="1.2"/>
        <rect x="2.4" y="2.4" width="18.2" height="7.2" rx="1.6" fill="${fg}"/>
        <path d="M24 4.2v3.6a1.4 1.4 0 0 0 0-3.6z" fill="${fg}" fill-opacity="0.45"/>
      </svg>
    </div>
  </div>`;
}

export function renderNavHeader({
  id = "nav-header",
  contactName = "Alex",
  initials = "A",
  avatarSrc = null,
  unreadCount = "",
  showVideoIcon = true,
  varTextId = null,
} = {}) {
  const avatarHtml = avatarSrc
    ? `<img src="${avatarSrc}" alt="${contactName}" style="width:44px;height:44px;border-radius:50%;object-fit:cover;"/>`
    : `<div style="width:44px;height:44px;border-radius:50%;background:linear-gradient(180deg,#a9c2e1 0%,#747fb9 100%);color:#fff;font-size:18px;font-weight:600;display:flex;align-items:center;justify-content:center;">${initials}</div>`;
  const varAttr = varTextId ? ` data-var-text="${varTextId}"` : "";
  return `
  <header id="${id}" class="im-nav-bar" data-slot="nav-bar" data-fixed-layer="true">
    <div style="position:absolute;left:14px;top:50%;transform:translateY(-50%);display:flex;align-items:center;gap:4px;color:var(--im-blue-solid);">
      <svg width="13" height="22" viewBox="0 0 13 22" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"><path d="M10.5 2L2.5 11l8 9"/></svg>
      ${unreadCount ? `<span style="background:var(--im-blue-solid);color:#fff;font-size:12px;font-weight:600;padding:1px 7px;border-radius:10px;">${unreadCount}</span>` : ""}
    </div>
    <div style="display:flex;flex-direction:column;align-items:center;gap:3px;">
      ${avatarHtml}
      <div style="display:flex;align-items:center;gap:3px;">
        <span class="im-nav-title"${varAttr} style="font-size:13px;font-weight:600;color:var(--im-nav-label);">${contactName}</span>
        <svg width="6" height="10" viewBox="0 0 6 10" fill="none" stroke="var(--im-nav-chevron)" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M1 1l4 4-4 4"/></svg>
      </div>
    </div>
    ${
      showVideoIcon
        ? `<div style="position:absolute;right:18px;top:50%;transform:translateY(-50%);color:var(--im-blue-solid);">
            <svg width="26" height="18" viewBox="0 0 26 18" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round">
              <rect x="1" y="2" width="16" height="14" rx="3.2"/>
              <path d="M17 6.8l7-3.8v12l-7-3.8z"/>
            </svg>
          </div>`
        : ""
    }
  </header>`;
}

export function renderTapbackSvg(symbol = "heart") {
  if (symbol === "♥" || symbol === "heart") {
    return `<svg width="15" height="14" viewBox="0 0 24 22" fill="#ff2d55" aria-hidden="true"><path d="M12 21.35l-1.45-1.32C5.4 15.36 2 12.28 2 8.5 2 5.42 4.42 3 7.5 3c1.74 0 3.41.81 4.5 2.09C13.09 3.81 14.76 3 16.5 3 19.58 3 22 5.42 22 8.5c0 3.78-3.4 6.86-8.55 11.54L12 21.35z"/></svg>`;
  }
  return `<span>${symbol}</span>`;
}

export function renderBubble({
  id,
  direction = "outgoing",
  service = "imessage",
  text = "",
  tail = true,
  newGroup = false,
  status = "",
  replyTo = null,
  tapback = null,
  varTextId = null,
  dark = false,
  hasSwipeReply = false,
} = {}) {
  const isOut = direction === "outgoing";
  const tailColor = isOut
    ? service === "sms"
      ? "#34c759"
      : dark
        ? "#0091ff"
        : "#0088ff"
    : dark
      ? "#262629"
      : "#e9e9eb";
  const varAttr = varTextId ? ` data-var-text="${varTextId}"` : "";
  const replyHtml = replyTo
    ? `<div class="im-reply-stub" style="font-size:12px;color:var(--im-secondary);margin-bottom:3px;padding:4px 10px;border-radius:12px;background:rgba(142,142,147,0.14);max-width:220px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">${replyTo}</div>`
    : "";
  const tapbackHtml = tapback
    ? `<div id="${id}-tapback" class="im-tapback-badge" style="position:absolute;top:-14px;${isOut ? "left:-12px;" : "right:-12px;"}width:30px;height:30px;border-radius:50%;background:${tapback.mine ? "var(--im-tapback-mine)" : "var(--im-tapback-theirs)"};color:${tapback.mine ? "#fff" : "var(--im-incoming-text)"};border:2px solid var(--im-bg);box-shadow:0 3px 10px rgba(0,0,0,0.14);display:flex;align-items:center;justify-content:center;font-size:14px;font-weight:700;z-index:8;transform-origin:center bottom;">${renderTapbackSvg(tapback.symbol)}</div>`
    : "";
  const replyArrowHtml = hasSwipeReply
    ? `<div id="${id}-reply-arrow" class="im-swipe-reply-arrow" style="position:absolute;left:4px;top:50%;margin-top:-14px;width:28px;height:28px;border-radius:50%;background:rgba(142,142,147,0.22);color:var(--im-secondary);display:flex;align-items:center;justify-content:center;opacity:0;transform:scale(0.5);pointer-events:none;z-index:1;"><svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><polyline points="9 14 4 9 9 4"/><path d="M20 20v-7a4 4 0 0 0-4-4H4"/></svg></div>`
    : "";
  const statusHtml = status
    ? `<div id="${id}-status" class="im-status-label">${status}</div>`
    : "";
  return `
  <div id="${id}-row" class="im-bubble-row ${direction} ${service === "sms" ? "sms" : ""} ${newGroup ? "new-group" : ""}" data-message-id="${id}">
    ${replyArrowHtml}
    <div id="${id}" class="im-bubble-wrap">
      ${replyHtml}
      <div class="im-bubble-core" style="position:relative;">
        <div class="im-bubble-body">
          <span class="im-bubble-text"${varAttr}>${text}</span>
        </div>
        ${tail ? buildTailSvg(isOut ? "right" : "left", tailColor, 1) : ""}
        ${tapbackHtml}
      </div>
      ${statusHtml}
    </div>
  </div>`;
}

export function renderTypingIndicator({ id = "typing-indicator", dark = false } = {}) {
  const fill = dark ? "#262629" : "#e9e9eb";
  return `
  <div id="${id}-row" class="im-bubble-row incoming new-group">
    <div id="${id}" class="im-bubble-wrap" data-slot="typing-indicator" style="width:57.5px;height:35px;">
      <div class="im-bubble-body" style="width:57.5px;height:35px;padding:0;display:flex;align-items:center;justify-content:center;gap:4px;background:${fill};">
        <span class="im-typing-dot" data-dot="0" style="width:8.5px;height:8.5px;border-radius:50%;background:var(--im-secondary);display:block;"></span>
        <span class="im-typing-dot" data-dot="1" style="width:8.5px;height:8.5px;border-radius:50%;background:var(--im-secondary);display:block;"></span>
        <span class="im-typing-dot" data-dot="2" style="width:8.5px;height:8.5px;border-radius:50%;background:var(--im-secondary);display:block;"></span>
      </div>
      ${buildTailSvg("left", fill, 1)}
    </div>
  </div>`;
}

export function renderComposer({ id = "composer", text = "", placeholder = "iMessage", showSend = false } = {}) {
  return `
  <div id="${id}" class="im-composer" data-slot="composer">
    <div class="im-composer-plus" aria-hidden="true">
      <svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M8 2.5v11M2.5 8h11"/></svg>
    </div>
    <div class="im-composer-field">
      <span id="${id}-text" class="${text ? "" : "im-composer-placeholder"}">${text || placeholder}</span>
      <div id="${id}-send" class="im-composer-send" style="opacity:${showSend ? 1 : 0};transform:scale(${showSend ? 1 : 0.6});">
        <svg width="14" height="14" viewBox="0 0 14 14" fill="none" stroke="#ffffff" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M7 11.5V2.5M3 6.2L7 2.2l4 4"/></svg>
      </div>
    </div>
  </div>`;
}

export function renderKeyboard({ id = "ios-keyboard", activeKey = null } = {}) {
  const rows = [
    ["q", "w", "e", "r", "t", "y", "u", "i", "o", "p"],
    ["a", "s", "d", "f", "g", "h", "j", "k", "l"],
    ["⇧", "z", "x", "c", "v", "b", "n", "m", "⌫"],
    ["123", "space", "return"],
  ];
  const rowHtml = rows
    .map((keys, rIdx) => {
      const keyHtml = keys
        .map((k) => {
          const isFn = ["⇧", "⌫", "123", "return"].includes(k);
          const isSpace = k === "space";
          const isActive = activeKey && activeKey.toLowerCase() === k.toLowerCase();
          const flex = isSpace ? "flex:4;" : isFn ? "flex:1.45;" : "flex:1;";
          const bg = isActive ? "var(--im-blue-solid)" : isFn ? "var(--im-key-fn-bg)" : "var(--im-key-bg)";
          const color = isActive ? "#ffffff" : "var(--im-key-text)";
          return `<div class="im-key" data-key="${k}" style="${flex}height:42px;border-radius:6px;background:${bg};color:${color};display:flex;align-items:center;justify-content:center;font-size:${isFn || isSpace ? 15 : 21}px;font-weight:${isFn ? 500 : 400};box-shadow:0 1px 0 var(--im-key-shadow);">${k}</div>`;
        })
        .join("");
      const padX = rIdx === 1 ? "20px" : "4px";
      return `<div style="display:flex;gap:6px;padding:0 ${padX};">${keyHtml}</div>`;
    })
    .join("");
  return `
  <div id="${id}" class="im-keyboard" style="background:var(--im-keyboard-bg);padding:8px 3px 26px;display:flex;flex-direction:column;gap:11px;flex-shrink:0;">
    ${rowHtml}
  </div>`;
}

export function renderPhotoRailCard({
  id = "photo-rail-card",
  heading = "Osteria Mozza",
  subtitle = "Italian · 0.4 mi · Open now",
  photos = [],
} = {}) {
  const tiles = photos
    .map(
      (p, i) => `
      <div class="im-rail-item" data-rail-index="${i}" style="width:196px;height:142px;border-radius:14px;overflow:hidden;flex-shrink:0;position:relative;background:${p.fallbackBg || "#2a2a2e"};">
        ${p.src ? `<img src="${p.src}" alt="${p.label || ""}" style="width:100%;height:100%;object-fit:cover;display:block;"/>` : ""}
        ${p.label ? `<div style="position:absolute;left:8px;bottom:8px;padding:3px 8px;border-radius:8px;background:rgba(0,0,0,0.55);color:#fff;font-size:12px;font-weight:600;">${p.label}</div>` : ""}
      </div>`,
    )
    .join("");
  return `
  <div id="${id}" class="im-photo-rail-card" style="width:100%;border-radius:20px;background:var(--im-surface);border:0.5px solid var(--im-separator);overflow:hidden;padding:12px 0;">
    <div id="${id}-heading" data-fixed-layer="true" style="padding:0 14px 10px;display:flex;flex-direction:column;gap:2px;">
      <div style="font-size:16px;font-weight:700;color:var(--im-incoming-text);" data-var-text="cardHeading">${heading}</div>
      <div style="font-size:12px;color:var(--im-secondary);">${subtitle}</div>
    </div>
    <div id="${id}-viewport" data-layout-allow-overflow="true" style="width:100%;overflow:hidden;padding:0 14px;">
      <div id="${id}-track" data-moving-layer="true" style="display:flex;gap:10px;will-change:transform;">
        ${tiles}
      </div>
    </div>
  </div>`;
}

export function renderCallOverlay({
  id = "call-overlay",
  callerName = "Maya Chen",
  callState = "00:12",
  portraitSrc = null,
  brandLabel = "iMessage Audio",
} = {}) {
  const portrait = portraitSrc
    ? `<img src="${portraitSrc}" alt="${callerName}" style="width:136px;height:136px;border-radius:50%;object-fit:cover;border:3px solid rgba(255,255,255,0.22);"/>`
    : `<div style="width:136px;height:136px;border-radius:50%;background:linear-gradient(135deg,#667eea,#764ba2);display:flex;align-items:center;justify-content:center;color:#fff;font-size:48px;font-weight:700;">${callerName.slice(0, 1)}</div>`;
  return `
  <div id="${id}" style="position:absolute;inset:0;background:radial-gradient(circle at 50% 25%, #2b3545 0%, #10141c 100%);color:#fff;display:flex;flex-direction:column;align-items:center;justify-content:space-between;padding:86px 28px 54px;z-index:38;">
    <div style="display:flex;flex-direction:column;align-items:center;gap:10px;">
      <div style="font-size:13px;font-weight:600;letter-spacing:0.04em;color:rgba(255,255,255,0.68);">${brandLabel}</div>
      ${portrait}
      <div style="font-size:28px;font-weight:700;letter-spacing:-0.02em;margin-top:6px;" data-var-text="callerName">${callerName}</div>
      <div id="${id}-timer" style="font-size:15px;color:rgba(255,255,255,0.72);">${callState}</div>
    </div>
    <div style="display:flex;align-items:center;gap:28px;">
      <div class="im-call-btn" data-control="speaker" style="width:64px;height:64px;border-radius:50%;background:rgba(255,255,255,0.18);display:flex;align-items:center;justify-content:center;">
        <svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="#fff" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5"/><path d="M15.54 8.46a5 5 0 0 1 0 7.07"/><path d="M19.07 4.93a10 10 0 0 1 0 14.14"/></svg>
      </div>
      <div class="im-call-btn" data-control="mute" style="width:64px;height:64px;border-radius:50%;background:rgba(255,255,255,0.18);display:flex;align-items:center;justify-content:center;">
        <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="#fff" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 1a3 3 0 0 0-3 3v8a3 3 0 0 0 6 0V4a3 3 0 0 0-3-3z"/><path d="M19 10v2a7 7 0 0 1-14 0v-2"/><line x1="12" y1="19" x2="12" y2="23"/></svg>
      </div>
      <div class="im-call-btn" data-control="hangup" style="width:64px;height:64px;border-radius:50%;background:#ff3b30;display:flex;align-items:center;justify-content:center;">
        <svg width="28" height="28" viewBox="0 0 24 24" fill="#fff"><path d="M12 9c-3.1 0-6 .7-8.4 1.9-.6.3-.9 1-.8 1.6l.6 2.3c.2.7.9 1.1 1.6.9l2.5-.7c.6-.2 1-.7 1-1.3V12c1.1-.3 2.3-.4 3.5-.4s2.4.1 3.5.4v1.7c0 .6.4 1.1 1 1.3l2.5.7c.7.2 1.4-.2 1.6-.9l.6-2.3c.2-.7-.2-1.3-.8-1.6C18 9.7 15.1 9 12 9z"/></svg>
      </div>
    </div>
  </div>`;
}

/** Group Snowglobe Avatar Stack (iOS Messages group header). */
export function renderGroupAvatarStack({ members = [] } = {}) {
  const slots = [
    { x: 2, y: 10, sz: 22 },
    { x: 24, y: 4, sz: 24 },
    { x: 26, y: 26, sz: 20 },
    { x: 6, y: 28, sz: 18 },
  ];
  const circles = members.slice(0, 4).map((m, idx) => {
    const s = slots[idx];
    const inner = m.src
      ? `<img src="${m.src}" alt="${m.label || ""}" style="width:100%;height:100%;object-fit:cover;"/>`
      : `<span style="font-size:${Math.round(s.sz * 0.45)}px;font-weight:700;color:#fff;">${m.label || "?"}</span>`;
    return `<div style="position:absolute;left:${s.x}px;top:${s.y}px;width:${s.sz}px;height:${s.sz}px;border-radius:50%;overflow:hidden;background:${m.bg || "#007aff"};border:1.5px solid var(--im-bg);display:flex;align-items:center;justify-content:center;">${inner}</div>`;
  }).join("");
  return `<div class="im-group-snowglobe" style="position:relative;width:52px;height:48px;">${circles}</div>`;
}

/** Horizontal Photo Pager with page indicator dots (iMessage photo paging). */
export function renderPhotoPager({ id = "photo-pager", photos = [], activeIndex = 0 } = {}) {
  const slides = photos.map((p, i) => `
    <div class="im-pager-slide" style="width:338px;height:210px;border-radius:18px;overflow:hidden;flex-shrink:0;position:relative;background:${p.fallbackBg || "#1f2937"};">
      ${p.src ? `<img src="${p.src}" alt="${p.label || ""}" style="width:100%;height:100%;object-fit:cover;display:block;"/>` : ""}
      ${p.label ? `<div style="position:absolute;left:12px;bottom:10px;padding:4px 10px;border-radius:10px;background:rgba(0,0,0,0.6);color:#fff;font-size:13px;font-weight:600;">${p.label}</div>` : ""}
    </div>`).join("");
  const dots = photos.map((_, i) => `<span class="im-pager-dot" data-dot-idx="${i}" style="width:7px;height:7px;border-radius:50%;background:${i === activeIndex ? "var(--im-blue-solid)" : "rgba(142,142,147,0.45)"};display:inline-block;"></span>`).join("");
  return `
  <div id="${id}" class="im-photo-pager" style="width:100%;margin-top:10px;">
    <div id="${id}-viewport" data-layout-allow-overflow="true" style="width:338px;overflow:hidden;border-radius:18px;margin:0 auto;">
      <div id="${id}-track" data-moving-layer="true" style="display:flex;gap:12px;will-change:transform;">${slides}</div>
    </div>
    <div id="${id}-dots" style="display:flex;justify-content:center;gap:6px;margin-top:8px;">${dots}</div>
  </div>`;
}

/** Photon 2.0-style compact live call pill banner (portrait/emoji/brand + timer + editable speaker & hang-up). */
export function renderCallPill({ id = "call-pill", name = "Maya", timer = "04:06", avatarSrc = null, emoji = null, discBg = "#a9c2e1" } = {}) {
  const badge = avatarSrc
    ? `<img src="${avatarSrc}" alt="${name}" style="width:52px;height:52px;border-radius:50%;object-fit:cover;"/>`
    : `<div style="width:52px;height:52px;border-radius:50%;background:${discBg};display:flex;align-items:center;justify-content:center;font-size:24px;">${emoji || name.slice(0, 1)}</div>`;
  return `
  <div id="${id}" class="im-call-pill" style="display:inline-flex;align-items:center;gap:12px;padding:8px 12px 8px 8px;border-radius:999px;background:#0a0a0c;color:#fff;box-shadow:0 8px 24px rgba(0,0,0,0.22);">
    ${badge}
    <div style="display:flex;flex-direction:column;min-width:110px;">
      <span style="font-size:12px;font-weight:600;color:#34c759;">${timer}</span>
      <span style="font-size:16px;font-weight:600;color:#fff;">${name}</span>
    </div>
    <div style="width:40px;height:40px;border-radius:50%;background:#3a3a3c;display:flex;align-items:center;justify-content:center;">
      <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#fff" stroke-width="2"><polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5"/><path d="M15.54 8.46a5 5 0 0 1 0 7.07"/></svg>
    </div>
    <div style="width:40px;height:40px;border-radius:50%;background:#ff3b30;display:flex;align-items:center;justify-content:center;">
      <svg width="18" height="18" viewBox="0 0 24 24" fill="#fff"><path d="M12 9c-3.1 0-6 .7-8.4 1.9-.6.3-.9 1-.8 1.6l.6 2.3c.2.7.9 1.1 1.6.9l2.5-.7c.6-.2 1-.7 1-1.3V12c1.1-.3 2.3-.4 3.5-.4s2.4.1 3.5.4v1.7c0 .6.4 1.1 1 1.3l2.5.7c.7.2 1.4-.2 1.6-.9l.6-2.3c.2-.7-.2-1.3-.8-1.6C18 9.7 15.1 9 12 9z"/></svg>
    </div>
  </div>`;
}

/** Rich Link Preview Card inside an iMessage bubble. */
export function renderLinkCard({ id = "link-card", title = "Lakeview Cabin in Tahoe", domain = "airbnb.com", imageSrc = null, fallbackBg = "#1e3a5f" } = {}) {
  return `
  <div id="${id}" class="im-link-card" style="width:262px;border-radius:18px;overflow:hidden;background:var(--im-surface);border:0.5px solid var(--im-separator);margin-top:8px;">
    <div style="width:100%;height:132px;background:${fallbackBg};overflow:hidden;">
      ${imageSrc ? `<img src="${imageSrc}" alt="${title}" style="width:100%;height:100%;object-fit:cover;display:block;"/>` : ""}
    </div>
    <div style="padding:10px 12px;">
      <div style="font-size:14px;font-weight:700;color:var(--im-incoming-text);line-height:1.25;">${title}</div>
      <div style="font-size:12px;color:var(--im-secondary);margin-top:2px;">${domain}</div>
    </div>
  </div>`;
}

/** iOS Lock Screen / Push Messages Notification Banner. */
export function renderNotificationBanner({ id = "notif-banner", sender = "Maya", body = "Table confirmed for 7:30!", time = "now", avatarSrc = null } = {}) {
  const av = avatarSrc
    ? `<img src="${avatarSrc}" alt="${sender}" style="width:38px;height:38px;border-radius:50%;object-fit:cover;flex-shrink:0;"/>`
    : `<div style="width:38px;height:38px;border-radius:50%;background:#34c759;color:#fff;font-weight:700;display:flex;align-items:center;justify-content:center;flex-shrink:0;">${sender.slice(0, 1)}</div>`;
  return `
  <div id="${id}" class="im-notif-banner" style="margin:12px 14px;padding:12px 14px;border-radius:22px;background:rgba(28,28,32,0.86);backdrop-filter:blur(20px);color:#fff;display:flex;align-items:center;gap:12px;box-shadow:0 12px 30px rgba(0,0,0,0.28);">
    ${av}
    <div style="flex:1;min-width:0;">
      <div style="display:flex;justify-content:space-between;align-items:center;">
        <span style="font-size:14px;font-weight:700;">${sender}</span>
        <span style="font-size:12px;color:rgba(255,255,255,0.65);">${time}</span>
      </div>
      <div style="font-size:13px;color:rgba(255,255,255,0.9);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;margin-top:2px;">${body}</div>
    </div>
  </div>`;
}

/** iOS Messages Inbox Navigation Bar (Edit | Messages | Compose). */
export function renderInboxHeader({ id = "inbox-header", title = "Messages", leftLabel = "Edit", dark = false } = {}) {
  const fg = dark ? "#ffffff" : "#000000";
  const pillBg = dark ? "rgba(255,255,255,0.12)" : "rgba(0,0,0,0.05)";
  return `
  <div id="${id}" class="im-inbox-header" data-fixed-layer="true" style="display:flex;align-items:center;justify-content:space-between;padding:10px 18px 8px;color:${fg};">
    <span style="font-size:15px;font-weight:500;padding:5px 12px;border-radius:999px;background:${pillBg};color:${fg};">${leftLabel}</span>
    <span style="font-size:17px;font-weight:700;letter-spacing:-0.02em;">${title}</span>
    <span style="width:32px;height:32px;border-radius:50%;background:${pillBg};display:flex;align-items:center;justify-content:center;">
      <svg width="15" height="15" viewBox="0 0 18 18" fill="none" stroke="${fg}" stroke-width="1.8" stroke-linecap="round"><line x1="2" y1="5" x2="16" y2="5"/><line x1="4" y1="9" x2="14" y2="9"/><line x1="6" y1="13" x2="12" y2="13"/></svg>
    </span>
  </div>`;
}

/** iOS Messages Pinned Contacts Row (circular avatars + names + optional verified badge). */
export function renderPinnedContactsRow({ id = "pinned-row", contacts = [], avatarSize = 78 } = {}) {
  const items = contacts.map((c, idx) => {
    const av = c.avatarSrc
      ? `<img src="${c.avatarSrc}" alt="${c.name}" style="width:${avatarSize}px;height:${avatarSize}px;border-radius:50%;object-fit:cover;display:block;"/>`
      : `<div style="width:${avatarSize}px;height:${avatarSize}px;border-radius:50%;background:${c.avatarBg || "#8e8e93"};color:#fff;font-size:${Math.round(avatarSize * 0.36)}px;font-weight:700;display:flex;align-items:center;justify-content:center;">${c.initials || c.name.slice(0, 1)}</div>`;
    const badge = c.verified
      ? `<svg width="12" height="12" viewBox="0 0 16 16" fill="#8e8e93" style="margin-left:3px;vertical-align:-1px;" aria-hidden="true"><circle cx="8" cy="8" r="7"/><path d="M5 8.2l2 2 4-4.2" fill="none" stroke="#fff" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>`
      : "";
    return `
    <div id="${id}-item-${idx}" class="im-pinned-contact" style="display:flex;flex-direction:column;align-items:center;gap:6px;width:${avatarSize + 18}px;">
      <div style="width:${avatarSize}px;height:${avatarSize}px;border-radius:50%;overflow:hidden;box-shadow:0 2px 10px rgba(0,0,0,0.08);">${av}</div>
      <div style="font-size:12px;font-weight:500;color:var(--im-secondary);display:flex;align-items:center;white-space:nowrap;"><span>${c.name}</span>${badge}</div>
    </div>`;
  }).join("");
  return `<div id="${id}" class="im-pinned-row" style="display:flex;align-items:flex-start;justify-content:space-around;padding:10px 14px 14px;">${items}</div>`;
}

/** iOS Messages Inbox Conversation List Row (unread dot, avatar, sender, timestamp, chevron, preview). */
export function renderInboxRow({
  id = "inbox-row",
  name = "Alex",
  preview = "Hey, still on for tonight?",
  time = "9:41 AM",
  unread = false,
  avatarSrc = null,
  initials = "A",
  avatarBg = "#a9c2e1",
  varTextId = null,
} = {}) {
  const av = avatarSrc
    ? `<img src="${avatarSrc}" alt="${name}" style="width:48px;height:48px;border-radius:50%;object-fit:cover;flex-shrink:0;"/>`
    : `<div style="width:48px;height:48px;border-radius:50%;background:${avatarBg};color:#fff;font-size:18px;font-weight:700;display:flex;align-items:center;justify-content:center;flex-shrink:0;">${initials}</div>`;
  const varAttr = varTextId ? ` data-var-text="${varTextId}"` : "";
  return `
  <div id="${id}" class="im-inbox-row" style="display:flex;align-items:center;gap:10px;padding:10px 16px 10px 8px;border-bottom:0.5px solid var(--im-separator);">
    <div style="width:10px;height:10px;border-radius:50%;background:${unread ? "var(--im-blue-solid)" : "transparent"};flex-shrink:0;"></div>
    ${av}
    <div style="flex:1;min-width:0;display:flex;flex-direction:column;gap:2px;">
      <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;">
        <span style="font-size:16px;font-weight:700;color:var(--im-incoming-text);">${name}</span>
        <span style="font-size:14px;color:var(--im-secondary);display:flex;align-items:center;gap:4px;">${time}<svg width="7" height="12" viewBox="0 0 7 12" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M1 1l5 5-5 5"/></svg></span>
      </div>
      <div${varAttr} style="font-size:14px;color:var(--im-secondary);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">${preview}</div>
    </div>
  </div>`;
}

/** Inline Assistant Suggestion Action Pills (e.g. No / Send? / Yes) beneath a message bubble. */
export function renderSuggestionActions({ id = "suggestion-actions", actions = [{ label: "No" }, { label: "Send?", active: true }] } = {}) {
  const btns = actions.map((a, idx) => `
    <div id="${id}-btn-${idx}" class="im-action-pill ${a.active ? "is-active" : ""}" style="padding:7px 18px;border-radius:14px;font-size:16px;font-weight:500;background:${a.active ? "#d9d9de" : "#e5e5ea"};color:#1c1c1e;box-shadow:0 2px 6px rgba(0,0,0,0.06);display:inline-flex;align-items:center;gap:6px;">
      <span>${a.label}</span>
    </div>`).join("");
  return `<div id="${id}" class="im-suggestion-actions" style="display:inline-flex;align-items:center;gap:10px;margin-top:8px;">${btns}</div>`;
}

/** Crisp macOS-style Vector Pointer Cursor for Interactive Demo Clicks. */
export function renderPointerCursor({ id = "pointer-cursor", size = 34 } = {}) {
  return `
  <div id="${id}" class="im-pointer-cursor" style="position:absolute;left:0;top:0;width:${size}px;height:${size}px;pointer-events:none;z-index:90;filter:drop-shadow(0 3px 6px rgba(0,0,0,0.28));transform-origin:4px 4px;">
    <svg width="${size}" height="${size}" viewBox="0 0 28 28" fill="none" aria-hidden="true">
      <path d="M4 2.5L4 22.2L9.2 17.4L13.1 25.3L16.3 23.7L12.4 15.9L19.4 15.9L4 2.5Z" fill="#111111" stroke="#ffffff" stroke-width="2" stroke-linejoin="round"/>
    </svg>
  </div>`;
}

/** Contact Profile Carousel Card (Large circular avatar + Name + Pastel Trait Pill). */
export function renderProfileCarouselCard({
  id = "profile-card",
  name = "Lisa",
  traitText = "likes hiking",
  avatarSrc = null,
  initials = "L",
  avatarBg = "radial-gradient(circle at 50% 45%, #b9f6ca 0%, #69f0ae 100%)",
  traitBg = "#e8f8ec",
  traitColor = "#1b7a3d",
  avatarSize = 210,
} = {}) {
  const av = avatarSrc
    ? `<img src="${avatarSrc}" alt="${name}" style="width:100%;height:100%;object-fit:cover;display:block;"/>`
    : `<span style="font-size:${Math.round(avatarSize * 0.36)}px;font-weight:700;color:#fff;">${initials}</span>`;
  return `
  <div id="${id}" class="im-profile-card" style="display:flex;flex-direction:column;align-items:center;gap:14px;">
    <div style="width:${avatarSize}px;height:${avatarSize}px;border-radius:50%;overflow:hidden;background:${avatarBg};display:flex;align-items:center;justify-content:center;box-shadow:0 12px 32px rgba(0,0,0,0.08);">${av}</div>
    <div style="font-size:40px;font-weight:500;color:#1c1c1e;letter-spacing:-0.02em;" data-var-text="${id}Name">${name}</div>
    <div style="padding:8px 18px;border-radius:999px;background:${traitBg};color:${traitColor};font-size:20px;font-weight:500;white-space:nowrap;">${traitText}</div>
  </div>`;
}

/** Frosted/Shadowed iOS Rounded-Square App Icon Tile for Integration Clusters. */
export function renderAppIconTile({ id = "app-tile", size = 128, bg = "#ffffff", innerHtml = "", radius = null } = {}) {
  const r = radius !== null ? radius : Math.round(size * 0.225);
  return `
  <div id="${id}" class="im-app-icon-tile" style="width:${size}px;height:${size}px;border-radius:${r}px;background:${bg};box-shadow:0 16px 40px rgba(0,0,0,0.14), 0 2px 8px rgba(0,0,0,0.08);display:flex;align-items:center;justify-content:center;overflow:hidden;">
    ${innerHtml}
  </div>`;
}
