#!/usr/bin/env python3
"""Tests for SRT caption loading in scripts/srt_captions.py.

No test framework needed: run `python3 tests/test_srt_captions.py`.
Each test is a function starting with `test_`; the runner exits
non-zero on failure.
"""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from srt_captions import (  # noqa: E402
    load_scene_captions,
    load_srt_captions,
    parse_srt_text,
    parse_srt_timestamp,
)


def test_timestamp_parsing():
    assert parse_srt_timestamp("00:00:01,500") == 1.5
    assert parse_srt_timestamp("00:00:01.500") == 1.5
    assert parse_srt_timestamp("01:02:03,456") == 3723.456
    assert parse_srt_timestamp("00:00:00,000") == 0.0
    try:
        parse_srt_timestamp("not a time")
    except ValueError:
        pass
    else:
        raise AssertionError("bad timestamp did not raise")


def test_basic_cue():
    caps = parse_srt_text(
        "1\n00:00:00,500 --> 00:00:03,000\nSEPTEMBER 26, 1983\n"
    )
    assert caps == [{"text": "SEPTEMBER 26, 1983", "start": 0.5, "end": 3.0}]


def test_multiline_cue_joins_with_space():
    caps = parse_srt_text(
        "1\n00:00:00,500 --> 00:00:03,000\nFIVE MISSILES\nWERE COMING\n"
    )
    assert caps[0]["text"] == "FIVE MISSILES WERE COMING"


def test_gold_marker():
    caps = parse_srt_text("1\n00:00:00,500 --> 00:00:03,000\n!ONE MAN. ONE DECISION.\n")
    assert caps[0] == {
        "text": "ONE MAN. ONE DECISION.",
        "start": 0.5,
        "end": 3.0,
        "color": "gold",
    }


def test_styling_tags_stripped():
    caps = parse_srt_text(
        "1\n00:00:00,500 --> 00:00:03,000\n<i>He whispered</i> <b>run</b>\n"
    )
    assert caps[0]["text"] == "He whispered run"


def test_speaker_tag_keeps_name():
    caps = parse_srt_text(
        "1\n00:00:00,500 --> 00:00:03,000\n<v Petrov>It is a false alarm.\n"
    )
    assert caps[0]["text"] == "Petrov: It is a false alarm."


def test_webvtt_header_skipped():
    caps = parse_srt_text(
        "WEBVTT\n\n1\n00:00:00,500 --> 00:00:03,000\nHELLO\n"
    )
    assert len(caps) == 1 and caps[0]["text"] == "HELLO"


def test_empty_cue_dropped():
    caps = parse_srt_text(
        "1\n00:00:00,500 --> 00:00:03,000\n\n"
        "2\n00:00:03,500 --> 00:00:06,000\nHELLO\n"
    )
    assert len(caps) == 1 and caps[0]["text"] == "HELLO"


def test_reversed_cue_raises():
    try:
        parse_srt_text("1\n00:00:03,000 --> 00:00:00,500\nBACKWARDS\n")
    except ValueError:
        pass
    else:
        raise AssertionError("end-before-start cue did not raise")


def test_missing_timing_line_raises():
    try:
        parse_srt_text("1\nJUST TEXT, NO TIMING\n")
    except ValueError:
        pass
    else:
        raise AssertionError("cue without a timing line did not raise")


def test_load_scene_captions_inline_unchanged():
    scene = {"captions": [{"text": "HI", "start": 0.5, "end": 2.0}]}
    assert load_scene_captions(scene, "/nonexistent") == scene["captions"]
    assert load_scene_captions({"clip": "c.mp4"}, "/nonexistent") == []


def test_load_scene_captions_both_keys_rejected():
    scene = {"captions": [], "captions_file": "s1.srt"}
    try:
        load_scene_captions(scene, "/nonexistent")
    except ValueError:
        pass
    else:
        raise AssertionError("both captions keys did not raise")


def test_load_scene_captions_missing_file():
    try:
        load_scene_captions({"captions_file": "nope.srt"}, "/nonexistent")
    except FileNotFoundError:
        pass
    else:
        raise AssertionError("missing SRT file did not raise")


def test_load_srt_captions_from_file():
    with tempfile.TemporaryDirectory() as tmp:
        srt = Path(tmp) / "s3.srt"
        srt.write_text(
            "1\n00:00:00,500 --> 00:00:03,000\n!GOLD LINE\n\n"
            "2\n00:00:03,500 --> 00:00:06,000\nplain line\n",
            encoding="utf-8",
        )
        caps = load_srt_captions(str(srt))
        assert caps[0]["color"] == "gold"
        assert caps[1]["text"] == "plain line"
        scene = {"captions_file": "s3.srt"}
        assert load_scene_captions(scene, tmp) == caps


def main():
    tests = sorted(
        (name, fn) for name, fn in globals().items()
        if name.startswith("test_") and callable(fn)
    )
    failed = 0
    for name, fn in tests:
        try:
            fn()
        except Exception as exc:  # noqa: BLE001 - report and keep going
            failed += 1
            print(f"FAIL {name}: {exc}")
        else:
            print(f"ok {name}")
    print(f"\n{len(tests) - failed}/{len(tests)} passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
