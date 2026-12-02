"""Decode presentation frames with FFmpeg. All public time values are rational seconds."""
import contextlib
import hashlib
import json
import subprocess
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path

import numpy as np


def digest(path):
    with open(path, "rb") as reader:
        return hashlib.file_digest(reader, "sha256").hexdigest()


def probe(path, *args):
    result = subprocess.run(["ffprobe", "-v", "error", *args, "-of", "json", str(path)],
                            capture_output=True, check=True)
    return json.loads(result.stdout)


@dataclass
class Video:
    path: Path
    width: int
    height: int
    tick: Fraction
    pts: list
    end: Fraction
    rotation: int
    fps: Fraction

    def at(self, index):
        return self.end if index == len(self.pts) else self.pts[index]


def video(path):
    result = probe(path, "-select_streams", "v:0", "-show_entries",
                   "stream=width,height,time_base,start_pts,duration_ts,avg_frame_rate:"
                   "stream_side_data=rotation:frame=best_effort_timestamp,duration,pkt_duration")
    stream = result["streams"][0]
    tick = Fraction(stream["time_base"])
    frames = result["frames"]
    pts = [int(frame["best_effort_timestamp"]) * tick for frame in frames]
    if not pts or any(b <= a for a, b in zip(pts, pts[1:])):
        raise ValueError("Expected strictly increasing presentation timestamps")
    if stream.get("duration_ts") is not None:
        end = int(stream.get("start_pts", int(pts[0] / tick))) * tick + int(stream["duration_ts"]) * tick
    else:
        last = frames[-1]
        duration = int(last.get("duration", last.get("pkt_duration", 0)))
        if duration <= 0:
            raise ValueError("No measured duration for the final presentation frame")
        end = pts[-1] + tick * duration
    if end <= pts[-1]:
        raise ValueError("Video stream ends before its final frame completes")
    rotation = sum(int(s.get("rotation", 0)) for s in stream.get("side_data_list", []))
    width,height = int(stream["width"]),int(stream["height"])
    if rotation % 180 == 90:
        width,height = height,width
    elif rotation % 180:
        raise ValueError("Normalize non-orthogonal rotation into display pixels before measurement")
    return Video(Path(path), width, height, tick, pts, end,
                 rotation, Fraction(stream["avg_frame_rate"]))


def clock(reference, candidate, ref_start, cand_start, length):
    """Compare entire clocks or explicit, rebased excerpts, without hiding missing frames."""
    if min(ref_start, cand_start) < 0:
        raise ValueError("Negative frame index")
    if (ref_start or cand_start) and length is None:
        raise ValueError("Provide --length when comparing windows")
    if length is not None and length < 1:
        raise ValueError("An excerpt must contain at least one frame")
    nref, ncand = len(reference.pts), len(candidate.pts)
    count = min(nref - ref_start, ncand - cand_start)
    errors = []
    if length is None:
        if nref != ncand:
            errors.append(f"Frame count differs: donor {nref}, candidate {ncand}")
    else:
        if count < length:
            errors.append(f"Incomplete window: requested {length}, available {max(0,count)}")
        count = min(count, length)
    same_size = (reference.width, reference.height) == (candidate.width, candidate.height)
    if not same_size or reference.rotation != candidate.rotation:
        errors.append("Video dimensions or display rotation differ")
    if count <= 0:
        return {"passed": False, "frames": 0, "errors": errors + ["Empty window"]}
    ref_origin = reference.at(ref_start) if length is not None else 0
    cand_origin = candidate.at(cand_start) if length is not None else 0
    # Different track timescales may round the same timestamp by half a tick each.
    tolerance = (0 if candidate.tick == reference.tick else
                 min((reference.tick + candidate.tick)/2, Fraction(1,8)/max(reference.fps,candidate.fps)))
    first_bad = None
    maximum = Fraction(0)
    for i in range(count + 1):
        delta = abs((candidate.at(cand_start + i) - cand_origin)
                    - (reference.at(ref_start + i) - ref_origin))
        if delta > tolerance and first_bad is None:
            first_bad = i
        maximum = max(maximum, delta)
    if first_bad is not None:
        errors.append(f"PTS or terminal duration mismatch at local boundary {first_bad}")
    return {"passed": not errors, "errors": errors, "frames": count, "reference_frames": nref,
            "candidate_frames": ncand, "maximum_pts_error_seconds": str(maximum),
            "reference_start_pts": str(reference.at(ref_start)), "candidate_start_pts": str(candidate.at(cand_start)),
            "reference_end_pts": str(reference.at(ref_start + count)),
            "candidate_end_pts": str(candidate.at(cand_start + count)), "same_size": same_size}


@contextlib.contextmanager
def pixels(movie, start, count):
    """Emit RGB24 frames in presentation order, without CFR duplication or seek-by-time."""
    command = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin",
               "-i", str(movie.path), "-map", "0:v:0", "-an", "-vf",
               f"trim=start_frame={start}:end_frame={start+count}", "-fps_mode", "passthrough",
               "-pix_fmt", "rgb24", "-threads", "1", "-f", "rawvideo", "pipe:1"]
    proc = subprocess.Popen(command, stdout=subprocess.PIPE)
    size = movie.width * movie.height * 3
    def frames():
        for i in range(count):
            row = proc.stdout.read(size)
            if len(row) != size:
                raise ValueError(f"Missing decoded frame {start+i}")
            yield np.frombuffer(row, np.uint8).reshape(movie.height, movie.width, 3)
    try:
        yield frames()
        if proc.stdout.read(1):
            raise ValueError("Unexpected extra decoded pixels")
        if proc.wait() != 0:
            raise RuntimeError("FFmpeg frame decoder failed")
    finally:
        proc.stdout.close()
        if proc.poll() is None:
            proc.kill()
            proc.wait()


def audio(path):
    streams = probe(path, "-select_streams", "a", "-show_entries",
                    "stream=index,sample_rate,channels,channel_layout,start_pts,duration_ts,time_base")["streams"]
    result = []
    for track in streams:
        idx = int(track["index"])
        cmd = ["ffmpeg", "-nostdin", "-v", "error", "-i", str(path), "-map", f"0:{idx}",
               "-acodec", "pcm_s32le", "-f", "s32le", "pipe:1"]
        with subprocess.Popen(cmd, stdout=subprocess.PIPE) as proc:
            h = hashlib.sha256()
            size = 0
            for block in iter(lambda: proc.stdout.read(256 * 1024), b""):
                h.update(block)
                size += len(block)
            if proc.wait() != 0:
                raise RuntimeError("Audio decoder failed")
        tick = Fraction(track["time_base"])
        if "start_pts" not in track or "duration_ts" not in track:
            raise ValueError("Missing audio presentation span")
        frames = probe(path, "-select_streams", str(idx), "-show_entries",
                       "frame=best_effort_timestamp,nb_samples")["frames"]
        sample_rate = int(track["sample_rate"])
        cumulative = 0
        anchors = []
        for frame in frames:
            start = int(frame["best_effort_timestamp"]) * tick
            intercept = start - Fraction(cumulative, sample_rate)
            if not anchors or anchors[-1][1] != str(intercept):
                anchors.append([cumulative,str(intercept)])
            cumulative += int(frame["nb_samples"])
        if cumulative != size // (4 * int(track["channels"])):
            raise ValueError("Audio decoder and presentation clock disagree on sample count")
        result.append({"sample_clock_anchors":anchors,"channels": track["channels"], "layout": track.get("channel_layout"),
                       "sample_rate": int(track["sample_rate"]), "start": str(int(track["start_pts"]) * tick),
                       "duration": str(int(track["duration_ts"]) * tick),
                       "samples_per_channel": size // (4 * int(track["channels"])), "decoded_pcm_sha256": h.hexdigest()})
    return result
