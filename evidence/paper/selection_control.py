"""Author the independent editable selection control and compare the exported variant with the donor."""

import argparse
import hashlib
import io
import json
import shutil
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageCms, ImageDraw

from author import Experiment, ROOT

OUT = ROOT / "selection-control"
BOX = (1085, 473, 1149, 537)
PLACEMENTS = {"upper": (26, 18), "lower": (174, 120)}
STATES = {"empty": 632, "selected": 633}


def icon(selected):
    # Coordinates were observed independently in donor delivery pixels, relative to BOX.
    shape = (
        '<circle cx="32.2" cy="30.7" r="28.35" fill="#0a8df7"/><path d="M23 32.3L29.5 40.5L41 23.5" fill="none" stroke="#ffffff" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round"/>'
        if selected
        else '<ellipse cx="31.9" cy="32" rx="27.55" ry="27.65" fill="none" stroke="#181818" stroke-width="1.05"/>'
    )
    return (
        '<svg layer-name="Selection control" style="position:absolute;left:0px;top:0px;width:64px;height:64px" viewBox="0 0 64 64" width="64" height="64">'
        + shape
        + "</svg>"
    )


def export(e, node, state):
    result = json.loads(e.p("export", nodes={node: [{"format": "png", "scale": "1x"}]}))
    shutil.copyfile(result["exports"][0]["filePath"], OUT / f"{state}-paper.png")
    (OUT / f"{state}.jsx").write_text(e.p("get_jsx", nodeId=node) + "\n")


def normalize(image):
    # Paper stores Display P3 values with an embedded ICC. Comparison happens in sRGB.
    profile = image.info.get("icc_profile")
    if not profile:
        raise ValueError("Paper PNG requires an embedded ICC profile")
    original = ImageCms.ImageCmsProfile(io.BytesIO(profile))
    return ImageCms.profileToProfile(
        image.convert("RGB"),
        original,
        ImageCms.getOpenProfile(str(OUT / "reference-srgb.icc")),
        outputMode="RGB",
    )


def author(file):
    e = Experiment(file)
    nodes = {}
    for state in STATES:
        node = e.art(
            "Poke · selection control · " + state, 64, 64, backgroundColor="#fdfdfd"
        )
        e.add(node, icon(state == "selected"))
        export(e, node, state)
        nodes[state] = node
    for active in ("upper", "lower"):
        node = e.art(
            "Poke · control placement · " + active, 256, 208, backgroundColor="#fdfdfd"
        )
        for slot, (x, y) in PLACEMENTS.items():
            source = nodes["selected" if active == slot else "empty"]
            e.add(
                node,
                f'<x-paper-clone node-id="{source}" style="position:absolute;left:{x}px;top:{y}px;width:64px;height:64px"/>',
            )
        children = json.loads(e.p("get_children", nodeId=node))["children"]
        e.p(
            "update_styles",
            updates=[
                {
                    "nodeIds": [child["id"]],
                    "styles": {
                        "position": "absolute",
                        "left": f"{x}px",
                        "top": f"{y}px",
                    },
                }
                for child, (x, y) in zip(children, PLACEMENTS.values())
            ],
        )
        export(e, node, "transfer-" + active)
        nodes["transfer-" + active] = node
    e.p("finish_working_on_nodes")
    return nodes


def rect(mask):
    ys, xs = np.where(mask)
    if len(xs):
        return [int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())]
    return None


def properties(image, state):
    a = np.asarray(image).astype(int)
    yy, xx = np.indices((64, 64))
    if state == "empty":
        return {"ring": rect(a.max(axis=2) < 180)}
    blue = (a[:, :, 2] - a[:, :, 0] > 100) & (a[:, :, 1] - a[:, :, 0] > 50)
    inner = (xx - 32) ** 2 + (yy - 31) ** 2 < 20**2
    inside = inner & (a[:, :, 0] < 40)
    return {
        "disk": rect(blue),
        "glyph": rect(inner & (a[:, :, 0] > 135)),
        "disk_srgb_median": np.median(a[inside], axis=0).tolist(),
    }


def measure(donor):
    cap = cv2.VideoCapture(str(donor))
    cards = {}
    atlas = Image.new("RGB", (535, 370), "#f3f3f3")
    d = ImageDraw.Draw(atlas)
    for i, (state, f) in enumerate(STATES.items()):
        cap.set(1, f)
        ok, a = cap.read()
        if not ok:
            raise ValueError(f)
        ref = Image.fromarray(cv2.cvtColor(a, cv2.COLOR_BGR2RGB)).crop(BOX)
        art = normalize(Image.open(OUT / f"{state}-paper.png"))
        ref.save(OUT / f"{state}-donor.png")
        art.save(OUT / f"{state}-srgb.png")
        delta = cv2.absdiff(np.asarray(ref), np.asarray(art))
        cards[state] = {
            "frame": f,
            "donor": properties(ref, state),
            "paper": properties(art, state),
            "mae": round(float(delta.mean()), 4),
        }
        for j, (name, image) in enumerate(
            [
                ("Donor", ref),
                ("Paper (sRGB)", art),
                (
                    "4x pixel difference",
                    Image.fromarray(
                        np.minimum(delta.astype(int) * 4, 255).astype("uint8")
                    ),
                ),
            ]
        ):
            atlas.paste(
                image.resize((128, 128), Image.Resampling.NEAREST),
                (12 + j * 174, 34 + i * 177),
            )
            d.text((12 + j * 174, 10 + i * 177), f"{name} · {state}", fill="#171717")
    for active in PLACEMENTS:
        im = normalize(Image.open(OUT / f"transfer-{active}-paper.png"))
        im.save(OUT / f"transfer-{active}-srgb.png")
        pixels = np.array(im).astype(int)
        cards["transfer-" + active] = {}
        for slot, (x, y) in PLACEMENTS.items():
            region = pixels[y : y + 64, x : x + 64]
            blue = int(((region[:, :, 2] - region[:, :, 0]) > 100).sum())
            cards["transfer-" + active][slot] = {
                "blue_pixels": blue,
                "expected_selected": slot == active,
                "passed": (blue > 1500) == (slot == active),
            }
    atlas.save(OUT / "atlas.png")
    return cards


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("donor", type=Path)
    parser.add_argument("--author-in-file")
    args = parser.parse_args()
    OUT.mkdir(exist_ok=True)
    manifest_file = OUT / "fixture.json"
    manifest = json.loads(manifest_file.read_text()) if manifest_file.exists() else {}
    if args.author_in_file:
        manifest["file"] = args.author_in_file
        manifest["paper_artboards"] = author(args.author_in_file)
    manifest.update(
        donor="donors/04-poke/source.mp4",
        donor_sha256=hashlib.sha256(args.donor.read_bytes()).hexdigest(),
        source_xyxy_half_open=BOX,
        transfer_positions_xy=PLACEMENTS,
        observations=measure(args.donor),
    )
    manifest_file.write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps(manifest, indent=2))
