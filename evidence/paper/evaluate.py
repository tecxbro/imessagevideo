"""Decode every frame in the Paper experiment and measure local failures and transfer."""

import argparse
import csv
import json
from pathlib import Path
import cv2
import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent


def bounds(mask, x=0, y=0):
    ys, xs = np.where(mask)
    if not len(xs):
        return None
    return [int(xs.min() + x), int(ys.min() + y), int(xs.max() + x), int(ys.max() + y)]


def pixel_stats(a, b):
    d = cv2.absdiff(a, b)
    return round(float(d.mean()), 4), max(
        (round(float(cell.mean()), 4), r, c)
        for r, row in enumerate(np.array_split(d, 6))
        for c, cell in enumerate(np.array_split(row, 8, axis=1))
    )


def bgrmask(a, color):
    b, g, r = cv2.split(a)
    return (
        ((b.astype(float) - r > 100) & (g.astype(float) - r > 55) & (b > 170))
        if color == "blue"
        else a.max(axis=2) < (110 if color == "black" else 185)
    )


def observe(a, x, y, w, h, color):
    lo = max(0, y)
    hi = min(1080, y + h)
    return bounds(bgrmask(a[lo:hi, x : x + w], color), x, lo) if hi > lo else None


def evaluate(donor):
    cap = cv2.VideoCapture(str(donor))
    cap.set(1, 563)
    a = cv2.VideoCapture(str(ROOT / "results" / "sheet.mp4"))
    t = cv2.VideoCapture(str(ROOT / "results" / "sheet-transfer.mp4"))
    tracks = list(csv.DictReader((ROOT / "results" / "track.csv").open()))
    rows = []
    observations = {}
    selected = [None, None]
    transfer = {}
    views = []
    for f in range(563, 685):
        r0, ref = cap.read()
        r1, test = a.read()
        r2, edit = t.read()
        if not all((r0, r1, r2)):
            raise ValueError(f)
        mean, (peak, gr, gc) = pixel_stats(test, ref)
        o = tracks[f - 555]["sheet_top_y"]
        y = int(o) if o else None
        roi = (max(y, 0), 1080) if y is not None else None
        sheet_mean = (
            round(
                float(
                    cv2.absdiff(
                        test[roi[0] :, 250:1190], ref[roi[0] :, 250:1190]
                    ).mean()
                ),
                4,
            )
            if roi and roi[0] < 1080
            else None
        )
        rows.append([f, mean, peak, gr, gc, sheet_mean])
        if y is None:
            continue
        row3 = y + 830
        for i, frame in enumerate([ref, test]):
            blue = observe(frame, 1070, row3 + 30, 90, 100, "blue")
            if blue and selected[i] is None:
                selected[i] = f
        if f in [579, 600, 625, 633, 645, 664]:
            props = {}
            for name, xx, yy, ww, hh, col in [
                ("heading", 310, y + 62, 790, 94, "black"),
                ("row3.name", 483, row3 + 32, 330, 57, "black"),
                ("row3.detail", 483, row3 + 85, 465, 49, "gray"),
                ("row3.selected", 1078, row3 + 30, 80, 90, "blue"),
            ]:
                props[name] = {
                    "reference": observe(ref, xx, yy, ww, hh, col),
                    "paper": observe(test, xx, yy, ww, hh, col),
                }
            observations[f] = props
            if f in [600, 633, 664]:
                pair = np.concatenate([ref, test], axis=1)
                views.append(
                    Image.fromarray(
                        cv2.cvtColor(cv2.resize(pair, (800, 300)), cv2.COLOR_BGR2RGB)
                    )
                )
        if f == 661:
            transfer = {
                "frame": f,
                "original_first": observe(test, 1078, y + 350, 80, 110, "blue"),
                "changed_first": observe(edit, 1078, y + 350, 80, 110, "blue"),
                "original_third": observe(test, 1078, row3 + 30, 80, 110, "blue"),
                "changed_third": observe(edit, 1078, row3 + 30, 80, 110, "blue"),
                "changed_name_source_mae": round(
                    float(
                        cv2.absdiff(
                            edit[y + 358 : y + 407, 486:945],
                            test[y + 358 : y + 407, 486:945],
                        ).mean()
                    ),
                    3,
                ),
                "changed_image_source_mae": round(
                    float(
                        cv2.absdiff(
                            edit[y + 324 : y + 478, 298:454],
                            test[y + 324 : y + 478, 298:454],
                        ).mean()
                    ),
                    3,
                ),
            }
    with (ROOT / "results" / "frame-errors.csv").open("w") as h:
        w = csv.writer(h)
        w.writerow(
            [
                "source_frame",
                "full_mae",
                "worst_cell_mae",
                "grid_row",
                "grid_column",
                "sheet_rect_mae",
            ]
        )
        w.writerows(rows)
    result = {
        "frame_interval": [563, 685],
        "full_mae": round(float(np.mean([r[1] for r in rows])), 4),
        "worst_frame": max(rows, key=lambda r: r[2]),
        "first_zareen_blue_reference_then_paper": selected,
        "observations": observations,
        "transfer": transfer,
    }
    (ROOT / "results" / "metrics.json").write_text(json.dumps(result, indent=2) + "\n")
    c = Image.new("RGB", (800, 960))
    d = ImageDraw.Draw(c)
    for i, (f, pair) in enumerate(zip([600, 633, 664], views)):
        c.paste(pair, (0, i * 320))
        d.text((2, i * 320 + 301), f"Source frame {f}    /    Paper recreation (right)")
    c.save(ROOT / "results" / "comparison.jpg", quality=88)
    print(json.dumps(result))


def controls():
    records = {}
    for path in sorted((ROOT / "controls").glob("*.mp4")):
        c = cv2.VideoCapture(str(path))
        frames = []
        changed = []
        first = None
        while True:
            ok, img = c.read()
            if not ok:
                break
            if first is None:
                first = img.copy()
            b, g, r = cv2.split(img)
            red = (r > 130) & (g < 80) & (b < 120)
            where = np.where(red)[1]
            frames.append(round(float(where.mean()), 3) if len(where) else None)
            changed.append(round(float(cv2.absdiff(img, first).mean()), 5))
        records[path.name] = {
            "frames": len(frames),
            "rate": c.get(5),
            "red_centroids_x": frames,
            "mae_from_first_frame": changed,
        }
    (ROOT / "controls" / "decoded.json").write_text(
        json.dumps(records, indent=2) + "\n"
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("donor", type=Path)
    evaluate(p.parse_args().donor)
    controls()
