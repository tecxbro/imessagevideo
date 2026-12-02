# Component authoring guide

Every master records its device, OS/build or unknown, viewport, pixel ratio, typeface, text ink, light/dark colors and supported states. Store original capture, checked image and editable named Paper states alongside React source. Light and dark variants receive independent evidence. Unknown OS donors only establish donor-matched appearance. The upstream native simulator manifests are the reference for corresponding native configurations.

| Family | Evidence to measure |
|---|---|
| Handset, bare screen, status bar, Dynamic Island | Outer silhouette and shadow, safe areas, time baseline, signal/battery, Island dimensions at rest and while active. |
| Header, controls and identity | Avatar, back and video buttons, touch spacing, ink and baseline. For a Memoji retain master subject, angle, crop, expression and lighting across all poses. |
| Bubbles, tails, typing, receipts and emoji | Direction, consecutive-message grouping, final tail silhouette, line wrap and padding, text baseline, dot cycle, read/delivered placement, glyph source. |
| Composer and keyboard | Plus-to-mic distance, placeholder center, keyboard visibility, inset and suggestion row, individual editable keys and alternate key states. |
| Tapbacks and rich cards | Reaction main circle, glyph, detached dot and side measured separately. Links, map/photo artwork, multi-row cards, labels, truncation and selection remain separate inputs. |
| Sheets | Scrim, grabber or header when visible, fixed panel, row landmarks, parent offset, keyboard interaction and sheet dismissal. |

Start from the pinned upstream React registry. Match rectangle, text ink, alpha and colors in both the Paper export and the production still against the independent source; compare them to one another. Log an exception only after two controlled reproductions establish a specific unsupported Paper property. Keep a labeled editable state in Paper and bind the React fallback to that property.
