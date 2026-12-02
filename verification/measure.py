"""Actor-selective measurements. Rectangles use exclusive right and bottom coordinates."""
from collections import defaultdict

import cv2
import numpy as np


def region(image, rect):
    x, y, w, h = rect
    if not all(isinstance(v, int) for v in rect) or min(x, y) < 0 or min(w, h) < 1:
        raise ValueError(f"Invalid rectangle {rect}")
    if x + w > image.shape[1] or y + h > image.shape[0]:
        raise ValueError(f"Rectangle exceeds image bounds {rect}")
    return image[y:y+h, x:x+w]


def grid(diff):
    """Use every pixel, including when a frame is not divisible by eight or six."""
    height, width, _ = diff.shape
    if width < 8 or height < 6:
        raise ValueError("Frame smaller than verification grid")
    if width % 8 == 0 and height % 6 == 0:
        return np.array([
            [sum(cv2.mean(diff[y*height//6:(y+1)*height//6, x*width//8:(x+1)*width//8])[:3]) / 3
             for x in range(8)] for y in range(6)])
    return np.array([[sum(cv2.mean(tile)[:3]) / 3 for tile in np.array_split(row, 8, axis=1)]
                     for row in np.array_split(diff, 6)])


def mask_for(img, spec):
    low, high = spec["rgb_min"], spec["rgb_max"]
    if len(low) != 3 or len(high) != 3 or any(not 0 <= a <= b <= 255 for a, b in zip(low, high)):
        raise ValueError("Invalid RGB mask")
    mask = cv2.inRange(img, np.array(low, dtype=np.uint8), np.array(high, dtype=np.uint8))
    for plus, minus, threshold in spec.get("channel_difference_min", []):
        channels = {"r": 0, "g": 1, "b": 2}
        delta = img[..., channels[plus]].astype(np.int16) - img[..., channels[minus]]
        mask[delta < threshold] = 0
    return mask


def geometry(image, spec):
    rect = spec["roi"]
    mask = mask_for(region(image, rect), spec)
    if spec.get("largest_component"):
        n, labels, stats, _ = cv2.connectedComponentsWithStats(mask)
        if n > 1:
            chosen = 1 + np.argmax(stats[1:, cv2.CC_STAT_AREA])
            mask = np.uint8(labels == chosen)
    count = cv2.countNonZero(mask)
    limit = spec["min_pixels"]
    if not isinstance(limit, int) or limit <= 0:
        raise ValueError("min_pixels must be positive")
    if count < limit:
        return None
    x, y, w, h = cv2.boundingRect(mask)
    return [rect[0]+x, rect[1]+y, w, h]


def box_distance(a, b):
    def points(box):
        x,y,w,h = box
        return x,y,w,h,x+w,y+h
    return max(abs(i-j) for i,j in zip(points(a),points(b)))


def spans(states):
    # Each run saves its absolute first frame and its state.
    return [[k, bool(v)] for i, (k, v) in enumerate(states)
            if i == 0 or bool(v) != bool(states[i-1][1])]


class Actor:
    def __init__(self, spec):
        self.spec = spec
        self.reference = []
        self.candidate = []
        self.peak_roi = 0
        self.peak_roi_frame = None

    def add(self, frame, src, made, diff):
        if not self.spec["frames"][0] <= frame < self.spec["frames"][1]:
            return
        self.reference.append((frame, geometry(src, self.spec)))
        self.candidate.append((frame, geometry(made, self.spec)))
        mae = sum(cv2.mean(region(diff, self.spec["roi"]))[:3]) / 3
        if mae > self.peak_roi:
            self.peak_roi, self.peak_roi_frame = mae, frame

    def result(self):
        spec = self.spec
        errors = []
        lo, hi = spec["frames"]
        if not self.reference or len(self.reference) != hi - lo:
            errors.append("Ledger interval incompletely observed")
        r, c = spans(self.reference), spans(self.candidate)
        rg = dict(self.reference)
        for frame in spec.get("source_present_at", []):
            if not rg.get(frame):
                errors.append(f"Independent donor presence fixture failed at {frame}")
        for frame in spec.get("source_absent_at", []):
            if frame not in rg or rg[frame]:
                errors.append(f"Independent donor absence fixture failed at {frame}")
        if not spec.get("source_present_at") and not spec.get("source_absent_at"):
            errors.append("Missing independent donor state witness")
        if not any(v for _, v in self.reference):
            errors.append("Actor never detected in donor interval")
        if [v for _,v in r] != [v for _,v in c]:
            errors.append("State sequence mismatch")
        elif any(abs(rc-cc) > 1 for (rc,_),(cc,_) in zip(r,c)):
            errors.append("State change differs by more than one frame")
        worst, frame_of_worst = 0, None
        shared = 0
        for (frame, expected), (_, observed) in zip(self.reference, self.candidate):
            if expected and observed:
                shared += 1
                # Position, size, and far edges must each satisfy the contract.
                error = box_distance(expected, observed)
                if error > worst:
                    worst, frame_of_worst = error, frame
        if not shared:
            errors.append("No frame shows this actor in both inputs")
        if worst > 2:
            errors.append("Actor geometry exceeds 2 px")
        if "max_roi_mae" in spec and self.peak_roi > spec["max_roi_mae"]:
            errors.append("Actor appearance exceeds declared local bound")
        return {"id": spec["id"], "passed": not errors, "failures": errors, "reference_states": r,
                "candidate_states": c, "worst_geometry_px": worst, "worst_geometry_frame": frame_of_worst,
                "landmarks": [{"frame": fr, "reference_xywh": box, "candidate_xywh": obs}
                              for (fr,box),(_,obs) in zip(self.reference,self.candidate)],
                "shared_visible_frames": shared, "worst_roi_mae": round(self.peak_roi, 4),
                "worst_roi_frame": self.peak_roi_frame}


def image_diff(src, made):
    diff = cv2.absdiff(src, made)
    return diff, sum(cv2.mean(diff)[:3]) / 3


def bucket_failures(errors):
    first = defaultdict(list)
    for e in errors:
        first[e[0]].append(e[1])
    return {e: {"count": len(frames), "first": frames[0], "last": frames[-1]} for e,frames in first.items()}
