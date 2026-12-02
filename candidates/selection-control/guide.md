# Editable restaurant selection control

This is the isolated light Poke row control. The source device, logical viewport, DPR and OS are unknown. Use it as a read-only on-screen indication of a row choice. The empty state has a dark elliptical stroke. The selected state has a solid blue disk and a separate white check. Use an admitted motion to control timing if a surrounding row or its parent sheet moves.

The source interval is [632,642) at 30000/1001 fps. The 92 × 92 delivery-pixel crop starts at (1072,462). The empty state occupies source frame 632, the selected state begins at 633 and holds through 641. The independent replay checks the switch in both directions using the empty ring and blue disk, the interior check ink, a flat patch of blue and the fixed empty background. All geometry is measured at native size. Compare sharp edges with the independently measured error envelope for permitted 2 px displacements. Check flat colors separately. An independent critic reviews the shape and edge treatment at native size; the enlarged filmstrip only aids inspection.

The master is 64 × 64 with an editable SVG outline and glyph. Place it at local (13,11) over the observed RGB (253,253,253) surface to match the donor crop. Paper master 7D-0 is empty and 7H-0 is selected. The remaining 28 px of the test canvas reproduces the real surrounding sheet. The standalone overlay can sit on the parent surface; the flat preview background is used only in this fixture. No previous state is approved by this candidate submission.

The transfer reverses the choice. It starts with the blue checked state and clears on the second frame. Its blue disk must arrive at the independent measured position. Later pixels must match a new crop taken directly from the empty donor. The rest of the preview surface remains fixed. Materially different row content and long names are exercised separately by the complete sheet candidate.

Run `python candidates/selection-control/measure-fixtures.py` at the repository root to rebuild the independent fixtures from the pinned donor and Paper exports. Use `request.json` for admission and save the review card regardless of outcome.
