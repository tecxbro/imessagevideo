# Historical defect reproduction

On December 2, 2026 the rebuild verifier compared the pinned Remotion delivery for each film to the decoded donor at its native size. The synchronized excerpts below have frame labels above the picture.

| Film | Result | Investigation |
| --- | --- | --- |
| Poke | Both versions contain 1,283 frames on the same presentation clock. The Zareen’s control turns blue on donor frame 633 and archived frame 645. The full-picture mean is 3.962/255. The archive has 2,048 fewer decoded audio samples per channel. | [Comparison clip](04-poke-pair.mp4) · [State and sound report](04-poke.json) · [Every-frame grid](04-poke.grid.tsv) |
| Linq | Both versions contain 1,458 frames on the same clock. The donor’s blue reaction passes the 200-pixel detector at frame 733 and is visible at frame 748. Its archived counterpart never reaches the detector in frames 723–754 inclusive. The full-picture mean is 2.738/255. The decoded soundtracks and clocks match. | [Comparison clip](05-linq-pair.mp4) · [State and sound report](05-linq.json) · [Every-frame grid](05-linq.grid.tsv) |

These are regression fixtures. Each JSON records one targeted actor; a complete film submission needs coverage for every event and actor. Detector thresholds, source witnesses and exact donor identities live under [verification/fixtures](../../verification/fixtures/).

The founding empty index abstained on all fourteen held-out ordinary-language briefs. Positive retrieval still requires approved entries in the respective families. [Initial retrieval results](retrieval-initial.json)

Reproduction and the file formats are in the [verification guide](../../verification/README.md).

The archived Gallery film contains 1,483 of 1,664 frames. The before/after join probes support the omitted source interval [1049,1230). Reproduce with verification/gallery.py and the archived Remotion MP4. [Clock and join probes](06-gallery.json)
