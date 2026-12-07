#!/usr/bin/env python3
"""srt_captions.py — load per-scene captions from an .srt file.

A scene in scenes.json can point at an SRT file instead of inline
captions, which keeps caption-heavy scenes readable:

    {
      "clip": "clip3.mp4",
      "audio": "s3.mp3",
      "length": 11.5,
      "captions_file": "s3.srt"
    }

Timings in the SRT are scene-relative, exactly like the inline ones.
A cue that spans several lines is joined into one caption pop-in.

Gold lines: a cue whose text starts with "!" is gold (the "!" is
stripped), the same as an inline {"color": "gold"} caption. SRT styling
tags (<i>, <b>, <font ...>) are stripped; a <v Speaker> tag keeps the
speaker name as "Speaker: text".

A scene must use either "captions" or "captions_file", not both.
"""

import os
import re

_TIMESTAMP_RE = re.compile(
    r"^(?:(\d+):)?(\d{1,2}):(\d{1,2})[,.](\d{1,3})$"
)


def parse_srt_timestamp(raw):
    """One SRT timestamp ("01:02:03,456" or "01:02:03.456") to seconds."""
    m = _TIMESTAMP_RE.match(raw.strip())
    if not m:
        raise ValueError(f"bad SRT timestamp: {raw!r}")
    hours = int(m.group(1) or 0)
    minutes, seconds = int(m.group(2)), int(m.group(3))
    millis = int(m.group(4).ljust(3, "0"))
    return hours * 3600 + minutes * 60 + seconds + millis / 1000.0


def strip_srt_tags(text):
    """Drop SRT styling tags, keeping a <v Speaker> name as "Speaker: "."""
    text = re.sub(r"<v\s+([^>]+)>", r"\1: ", text, flags=re.IGNORECASE)
    text = re.sub(r"<[^>]+>", "", text)
    return text


def parse_srt_text(text):
    """Parse SRT text into caption dicts like the inline scenes.json ones.

    Each dict has "text", "start", "end" (seconds, floats), and "color"
    ("gold" for a leading-"!" cue, otherwise absent). Cue numbers are
    ignored, a leading WEBVTT header is skipped, and cues with no text
    are dropped. A cue whose end is not after its start is a data error
    and raises ValueError — better to fail the build than ship a caption
    that can never show.
    """
    blocks = re.split(r"\n\s*\n", text.strip())
    captions = []
    for block_no, block in enumerate(blocks, start=1):
        lines = [ln.strip() for ln in block.strip().splitlines() if ln.strip()]
        if not lines:
            continue
        if lines[0].upper() == "WEBVTT":
            lines = lines[1:]
            if not lines:
                continue
        if lines and lines[0].isdigit():
            lines = lines[1:]
        if not lines:
            continue
        m = re.match(r"(\S+)\s*-->\s*(\S+)", lines[0])
        if not m:
            raise ValueError(f"SRT block {block_no}: no timing line: {lines[0]!r}")
        start = parse_srt_timestamp(m.group(1))
        end = parse_srt_timestamp(m.group(2))
        if end <= start:
            raise ValueError(
                f"SRT block {block_no}: end ({end}s) is not after start ({start}s)"
            )
        caption = strip_srt_tags(" ".join(lines[1:])).strip()
        if not caption:
            continue
        cap = {"text": caption, "start": start, "end": end}
        if caption.startswith("!"):
            cap["text"] = caption[1:].lstrip()
            cap["color"] = "gold"
        captions.append(cap)
    return captions


def load_srt_captions(path):
    """Read an .srt file and return its captions (see parse_srt_text)."""
    with open(path, encoding="utf-8") as f:
        return parse_srt_text(f.read())


def load_scene_captions(scene, project_dir):
    """Captions for one scene: inline "captions", or "captions_file".

    Returns the inline list unchanged when the scene has no
    "captions_file". Raises ValueError when a scene sets both, and
    FileNotFoundError when the SRT file is missing.
    """
    if "captions_file" in scene:
        if "captions" in scene:
            raise ValueError(
                'use either "captions" or "captions_file", not both'
            )
        srt_path = os.path.join(project_dir, scene["captions_file"])
        if not os.path.isfile(srt_path):
            raise FileNotFoundError(f"captions file not found: {srt_path}")
        return load_srt_captions(srt_path)
    return scene.get("captions", [])
