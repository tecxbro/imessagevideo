"""Render an experimental Paper state sequence. Requires only the stored Paper exports and track."""

import argparse
import csv
import subprocess
import time
from pathlib import Path
from PIL import Image, ImageChops, ImageEnhance, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent
WIDTH, HEIGHT = 1440, 1080


def render(first, end, transfer, out):
    track = {
        int(r["source_frame"]): r
        for r in csv.DictReader((ROOT / "results" / "track.csv").open())
    }
    prefix = "transfer" if transfer else "sheet"
    states = {
        key: Image.open(ROOT / "states" / (key + ".png")).convert("RGBA")
        for key in [
            prefix + "-empty",
            prefix + "-selected",
            "conversation-map",
            "conversation-after",
        ]
    }
    max_pad = 145
    shadow = Image.new("L", (940 + max_pad * 2, 1770 + max_pad * 2))
    d = ImageDraw.Draw(shadow)
    d.rounded_rectangle(
        (max_pad, max_pad, max_pad + 940, max_pad + 1770), radius=80, fill=19
    )
    shadow = shadow.filter(ImageFilter.GaussianBlur(34))
    cmd = [
        "ffmpeg",
        "-y",
        "-v",
        "error",
        "-f",
        "rawvideo",
        "-pixel_format",
        "rgb24",
        "-video_size",
        f"{WIDTH}x{HEIGHT}",
        "-framerate",
        "30000/1001",
        "-i",
        "-",
        "-an",
        "-c:v",
        "libx264",
        "-preset",
        "fast",
        "-crf",
        "14",
        "-colorspace",
        "bt709",
        "-color_trc",
        "bt709",
        "-color_primaries",
        "bt709",
        "-vf",
        "scale=out_color_matrix=bt709",
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
        str(out),
    ]
    t = time.monotonic()
    with subprocess.Popen(cmd, stdin=subprocess.PIPE) as enc:
        for f in range(first, end):
            rec = track[f]
            after = f >= 664
            bg = states["conversation-after" if after else "conversation-map"].convert(
                "RGB"
            )
            # The first map card settles vertically. The later shot pans the conversation upwards.
            shift = (
                int(rec["post_message_shift_y"])
                if after
                else -round(7 * min(max((f - 563) / 11, 0), 1))
            )
            bg = ImageChops.offset(bg, 0, shift)
            luma = int(rec["left_edge_luma"])
            if luma < 253:
                bg = ImageEnhance.Brightness(bg).enhance(luma / 253)
            if rec["sheet_top_y"]:
                y = int(rec["sheet_top_y"])
                state = "selected" if f >= 633 else "empty"
                bg.paste(
                    (0, 0, 0),
                    (250 - max_pad, y - max_pad, 1190 + max_pad, y + 1770 + max_pad),
                    shadow,
                )
                sheet = states[prefix + "-" + state]
                bg.paste(sheet, (250, y), sheet)
            enc.stdin.write(bg.tobytes())
        enc.stdin.close()
        if enc.wait():
            raise RuntimeError("FFmpeg encoding failed")
    print(out.name, round(time.monotonic() - t, 2), "seconds")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--first", type=int, default=563)
    p.add_argument("--end", type=int, default=685)
    p.add_argument("--transfer", action="store_true")
    p.add_argument("output", type=Path)
    args = p.parse_args()
    render(args.first, args.end, args.transfer, args.output)
