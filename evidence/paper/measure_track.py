"""Measure sheet landmarks from fixed donor windows. Writes numerical observations only."""

import argparse
import csv
from pathlib import Path
import cv2
import numpy as np

ROOT = Path(__file__).resolve().parent


def frame_at(cap, f):
    cap.set(cv2.CAP_PROP_POS_FRAMES, f)
    ok, img = cap.read()
    if not ok:
        raise ValueError(f"Missing donor frame {f}")
    return img


def crop(a, xy):
    x, y, w, h = xy
    return a[y : y + h, x : x + w]


def main(donor):
    cap = cv2.VideoCapture(str(donor))
    master = frame_at(cap, 600)
    settled = frame_at(cap, 633)
    post_message = frame_at(cap, 684)[433:492, 426:735]
    # offset = donor y to local master y. Frame 600 top is 163, frame 633 top is -408.
    landmarks = [
        ("heading", master, (320, 250, 250, 49), 87),
        ("grip", master, (670, 174, 95, 17), 11),
        ("first-photo", master, (310, 492, 143, 70), 329),
        ("second-photo", settled, (310, 180, 145, 60), 588),
        ("third-photo", settled, (310, 432, 145, 60), 840),
        ("fourth-photo", settled, (310, 692, 145, 60), 1100),
    ]
    out = []
    cap.set(cv2.CAP_PROP_POS_FRAMES, 555)
    for f in range(555, 686):
        ok, a = cap.read()
        if not ok:
            raise RuntimeError(f)
        hits = []
        for tag, ref, xy, offset in landmarks:
            x, y, w, h = xy
            temp = crop(ref, xy)
            r = cv2.matchTemplate(a[:, x : x + w], temp, cv2.TM_CCOEFF_NORMED)
            score = float(r.max())
            if score > (0.92 if tag == "grip" else 0.85):
                hits.append((score, int(r.argmax()) - offset, tag))
        sheet_y = round(float(np.median([h[1] for h in hits]))) if hits else None
        if hits and (max(h[1] for h in hits) - min(h[1] for h in hits) > 5):
            sheet_y = max(hits)[1]
        # Between the last landmark leaving view and the edge leaving the raster, identify the flat top edge.
        if sheet_y is None:
            z = np.flatnonzero(
                (a[:, 510, 0] > 239)
                & (a[:, 510, 0] < 247)
                & (abs(a[:, 510, 0].astype(int) - a[:, 510, 2]) >= 1)
                & (np.arange(len(a)) > 850)
            )
            if len(z) > 5 and 672 < f < 676 and z[0] > 750:
                sheet_y = int(z[0])
        background = int(np.median(a[30:60, :12, :]))
        message_y = None
        if f >= 664:
            r = cv2.matchTemplate(a[:, 426:735], post_message, cv2.TM_CCOEFF_NORMED)
            if float(r.max()) > 0.95:
                message_y = int(r.argmax()) - 433
        out.append(
            [
                f,
                "" if sheet_y is None else sheet_y,
                background,
                max(hits)[2]
                if hits
                else "flat-top"
                if sheet_y is not None
                else "offscreen",
                round(max(hits)[0], 4) if hits else "",
                message_y,
            ]
        )
    with (ROOT / "results" / "track.csv").open("w") as dest:
        writer = csv.writer(dest)
        writer.writerow(
            [
                "source_frame",
                "sheet_top_y",
                "left_edge_luma",
                "landmark",
                "confidence",
                "post_message_shift_y",
            ]
        )
        writer.writerows(out)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("donor", type=Path)
    main(p.parse_args().donor)
