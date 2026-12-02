"""Build the experiment's editable Paper masters in a dedicated Desktop file."""

import argparse
import json
import shutil
import time
from pathlib import Path
from desktop import Desktop

ROOT = Path(__file__).resolve().parent
FILE = "01M8V7BPY2E2KR3P99E31SJ0CC"
BLUE = "#008cf5"
ROWS = [
    ("Ettan", "Italian / Wine", "0.03 mi", "ettan"),
    ("Khazana", "Indian Restaurant", "0.11 mi", "khazana"),
    ("Zareen's", "Indian and Pakistani", "0.16 mi", "zareen"),
    ("Darbar", "South Indian", "0.28 mi", "darbar"),
]


def box(name, x, y, w, h, style="", content=""):
    return f'<div layer-name="{name}" style="display:flex;position:absolute;left:{x}px;top:{y}px;width:{w}px;height:{h}px;{style}">{content}</div>'


def label(
    name,
    value,
    x,
    y,
    w,
    h,
    size,
    weight=400,
    color="#131313",
    family="SF Pro Display",
    tracking=0,
):
    return box(
        name,
        x,
        y,
        w,
        h,
        f"font-family:{family};font-size:{size}px;font-weight:{weight};line-height:{h}px;letter-spacing:{tracking}em;color:{color};white-space:pre",
        value,
    )


def picture(name, x, y, w, h, radius=0):
    path = (ROOT / "assets" / f"{name}.png").resolve()
    return f'<img layer-name="{name} photograph" src="paper-asset://{path}" style="position:absolute;left:{x}px;top:{y}px;width:{w}px;height:{h}px;border-radius:{radius}px" />'


def check(name, x, y, selected):
    if not selected:
        return box(name, x, y, 57, 57, "border-radius:50%;border:2px solid #939393")
    symbol = '<svg width="57" height="57" viewBox="0 0 57 57"><path d="M17 29l8 9 16-21" fill="none" stroke="white" stroke-width="3.3" stroke-linecap="round" stroke-linejoin="round"/></svg>'
    return box(name, x, y, 57, 57, f"background-color:{BLUE};border-radius:50%", symbol)


def make_row(idx, selected, transfer):
    name, kind, dist, img = ROWS[idx]
    if transfer and idx == 0:
        name, img = "Little Kyoto Noodle House", "darbar"
    parts = [
        picture(img, 44, 0, 168, 168, 13),
        label("Restaurant name", name, 238, 39, 550, 43, 36, 600),
        label(
            "Cuisine and distance",
            kind + "  ·  " + dist,
            238,
            86,
            560,
            43,
            31,
            300,
            "#808080",
        ),
        check("Selection", 839, 53, selected),
    ]
    return box(
        "Restaurant row " + name, 0, 320 + 255 * idx, 940, 168, "", "".join(parts)
    )


class Experiment:
    def __init__(self, file):
        self.desktop = Desktop()
        self.file = file
        self.desktop.call("get_guide", topic="paper-mcp-instructions")
        self.page = json.loads(self.p("get_basic_info"))["pageId"]

    def p(self, tool, **args):
        return self.desktop.call(tool, fileId=self.file, **args)["content"][-1]["text"]

    def add(self, node, html):
        self.p("write_html", targetNodeId=node, mode="insert-children", html=html)

    def art(self, name, w, h, **styles):
        info = json.loads(
            self.p(
                "create_artboard",
                name=name,
                pageId=self.page,
                styles={"width": f"{w}px", "height": f"{h}px", **styles},
            )
        )
        return info["nodeId"] if "nodeId" in info else info["id"]

    def sheet(self, id, selected=None, transfer=False):
        self.p(
            "update_styles",
            updates=[
                {
                    "nodeIds": [id],
                    "styles": {
                        "borderRadius": "80px 80px 0px 0px",
                        "overflow": "hidden",
                        "backgroundColor": "#fdfdfd",
                    },
                }
            ],
        )
        self.add(
            id,
            box(
                "Grip bar",
                0,
                0,
                940,
                42,
                "background-color:#f3f3f5",
                box(
                    "Grabber",
                    428,
                    10,
                    84,
                    10,
                    "background-color:#bebebe;border-radius:6px",
                ),
            ),
        )
        self.add(
            id,
            label(
                "Sheet heading",
                "Anything catching your eye?",
                63,
                73,
                830,
                69,
                51,
                650,
                "#101010",
                tracking=-0.002,
            ),
        )
        self.add(
            id,
            box(
                "Cuisine section",
                0,
                174,
                940,
                108,
                "background-color:#f3f3f5",
                label(
                    "Section title",
                    "ITALIAN NEAR YOU",
                    44,
                    34,
                    660,
                    44,
                    30,
                    400,
                    "#868686",
                ),
            ),
        )
        for idx in range(4):
            self.add(id, make_row(idx, idx == selected, transfer))

    def background(self, id):
        self.p(
            "update_styles",
            updates=[
                {
                    "nodeIds": [id],
                    "styles": {"backgroundColor": "#fdfdfd", "overflow": "hidden"},
                }
            ],
        )
        self.add(
            id,
            box(
                "Shared location card",
                604,
                -12,
                552,
                650,
                "background-color:#e6e6e6;border-radius:48px;overflow:hidden",
                picture("map", 0, 12, 552, 493)
                + label("Card title", "Shared Location", 32, 514, 490, 54, 38, 550)
                + label(
                    "Place",
                    "Palo Alto, CA",
                    33,
                    571,
                    490,
                    51,
                    34,
                    400,
                    "#777777",
                    tracking=0.01,
                ),
            ),
        )
        self.add(
            id,
            box(
                "Incoming bubble",
                236,
                707,
                733,
                96,
                "background-color:#e9e9eb;border-radius:52px",
                label(
                    "Message",
                    "found a few solid spots near you",
                    42,
                    14,
                    666,
                    67,
                    45,
                    400,
                    tracking=0.035,
                ),
            ),
        )
        self.add(
            id,
            '<svg layer-name="Bubble tail" style="position:absolute;left:236px;top:768px;width:49px;height:54px" viewBox="0 0 49 54"><path fill="#e9e9eb" d="M12 0h36C38 20 30 42 3 54c11-15 10-36 9-54Z"/></svg>',
        )

    def after(self, id):
        self.p(
            "update_styles",
            updates=[
                {
                    "nodeIds": [id],
                    "styles": {"backgroundColor": "#fdfdfd", "overflow": "hidden"},
                }
            ],
        )
        self.add(
            id,
            box(
                "Incoming bubble",
                153,
                395,
                949,
                131,
                "background-color:#e9e9eb;border-radius:68px",
                label(
                    "Message",
                    "found a few solid spots near you",
                    61,
                    21,
                    850,
                    89,
                    57,
                    400,
                    tracking=0.038,
                ),
            ),
        )
        self.add(
            id,
            '<svg layer-name="Bubble tail" style="position:absolute;left:155px;top:480px;width:64px;height:72px" viewBox="0 0 49 54"><path fill="#e9e9eb" d="M12 0h36C38 20 30 42 3 54c11-15 10-36 9-54Z"/></svg>',
        )
        self.add(
            id,
            box(
                "Poll chip",
                182,
                590,
                116,
                81,
                "border-radius:45px;border:3px solid #747474",
                '<svg width="116" height="81" viewBox="0 0 116 81"><path d="M40 39l13 14 24-32" fill="none" stroke="#767676" stroke-width="4" stroke-linecap="round"/></svg>',
            ),
        )
        self.add(
            id,
            label(
                "Poll attachment",
                "anything catching your eye?",
                326,
                600,
                640,
                64,
                39,
                400,
                "#777777",
                tracking=0.014,
            ),
        )

    def save(self, id, name):
        record = json.loads(
            self.p("export", nodes={id: [{"format": "png", "scale": "1x"}]})
        )
        shutil.copyfile(
            record["exports"][0]["filePath"], ROOT / "states" / f"{name}.png"
        )
        jsx = self.p("get_jsx", nodeId=id, includeNodeIds=True)
        (ROOT / "states" / f"{name}.jsx").write_text(jsx + "\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--file", default=FILE)
    p.add_argument(
        "--existing-boards",
        action="store_true",
        help="Use the initial blank master boards 4-0/5-0, for the initial run only",
    )
    args = p.parse_args()
    e = Experiment(args.file)
    e.p("get_font_family_info", familyNames=["SF Pro Display"])
    targets = (
        json.loads((ROOT / "states" / "artboards.json").read_text())
        if args.existing_boards and (ROOT / "states" / "artboards.json").exists()
        else {}
    )
    for name in [
        "sheet-empty",
        "sheet-selected",
        "transfer-empty",
        "transfer-selected",
        "conversation-map",
        "conversation-after",
    ]:
        if name in targets:
            continue
        t = time.monotonic()
        is_sheet = name.startswith(("sheet", "transfer"))
        if args.existing_boards and name in ["sheet-empty", "conversation-map"]:
            id = {"sheet-empty": "4-0", "conversation-map": "5-0"}[name]
        else:
            id = e.art(name, 940 if is_sheet else 1440, 1770 if is_sheet else 1080)
        if is_sheet:
            e.sheet(
                id,
                selected=0
                if name == "transfer-selected"
                else 2
                if name == "sheet-selected"
                else None,
                transfer=name.startswith("transfer"),
            )
        elif name == "conversation-map":
            e.background(id)
        else:
            e.after(id)
        e.save(id, name)
        targets[name] = {
            "node": id,
            "author_and_export_seconds": round(time.monotonic() - t, 2),
        }
        print(name, targets[name], flush=True)
        (ROOT / "states" / "artboards.json").write_text(
            json.dumps(targets, indent=2) + "\n"
        )
    e.p("finish_working_on_nodes")
