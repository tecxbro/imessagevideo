---
name: imessage-video
description: Recreate, direct, edit, or learn an iMessage film using the evidence-backed Paper and React library. Use for visual iMessage films, motion studies, and scoped film edits.
---

# iMessage video

Start in the repository containing this file. When installed by symlink, run `python3 "$(realpath ~/.agents/skills/imessage-video)/imvideo.py" start` to print the checkout and entry points. Use its Python 3.12 environment for media work.

| Request | Open first | Intake |
|---|---|---|
| Match a supplied video | [Recreate](routes/recreate.md) | Ask once “Exact replica, or a replica with changes? Which changes?” when the request leaves it open. |
| Make a film from a brief | [Direct](routes/direct.md) | Read the brief and product assets. Default to light mode and final cut first. |
| Modify an existing film | [Edit](routes/edit.md) | Identify the permitted change, beat and affected actors. |
| Teach the library a component or motion | [Learn](routes/learn.md) | Identify and hash the reference. |

Read [admission](../../admission/README.md) and the [approved index](../../library/index.json). Inspect the clip and exclusions before selection. Use Paper for editable masters and named states, pinned React for execution, Remotion for rendering. The independent source capture wins a disagreement. See the [component guide](components.md). A screenshot of a native UI cannot be registered as an editable control.

Deliver a released MP4 and editable project by default. Save the comparison, blind review, and reasons in Git. Ask the user only when the answer changes the product or story. Empty retrieval, unsupported rendering and failed gates enter Learn or repair. Keep the latest approved revision usable. Honor the two-repair limit in [Learn](routes/learn.md).
