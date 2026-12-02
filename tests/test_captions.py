#!/usr/bin/env python3
"""Tests for caption wrapping in scripts/build_short.py.

No test framework needed: run `python3 tests/test_captions.py`. Each test
is a function starting with `test_`; the runner exits non-zero on failure.
"""
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from build_short import (  # noqa: E402
    CAPTION_MARGIN,
    DEFAULT_FONT,
    WIDTH,
    caption_size,
    text_width,
    wrap_caption,
)

LONG = "FIVE MISSILES WERE COMING AND NOBODY IN MOSCOW BELIEVED THE WARNING"
SIZE = 40


def test_short_caption_is_unchanged():
    assert wrap_caption("SEPTEMBER 26, 1983", 64) == ["SEPTEMBER 26, 1983"]
    assert wrap_caption("HELLO", 40) == ["HELLO"]


def test_long_caption_wraps_at_a_word_boundary():
    assert text_width(LONG, SIZE) > WIDTH - 2 * CAPTION_MARGIN  # it really overflows (negative control)
    lines = wrap_caption(LONG, SIZE)
    assert len(lines) == 2, lines
    assert " ".join(lines) == LONG  # no words lost or reordered
    for line in lines:
        assert text_width(line, SIZE) <= WIDTH - 2 * CAPTION_MARGIN, line
        assert line == line.strip() and "  " not in line  # split on a single word boundary


def test_wrap_is_balanced_not_first_word_only():
    lines = wrap_caption(LONG, SIZE)
    assert all(len(line) > 10 for line in lines), lines  # not a 1-word + rest split


def test_single_unbreakable_word_is_returned_as_is():
    word = "A" * 60
    assert wrap_caption(word, SIZE) == [word]


def test_explicit_large_size_wraps_too():
    lines = wrap_caption("A VERY LONG CAPTION LINE THAT WILL NOT FIT", 64)
    assert len(lines) == 2
    assert all(text_width(line, 64) <= WIDTH - 2 * CAPTION_MARGIN for line in lines)


def test_rendered_lines_stay_inside_the_frame():
    """Render the wrapped lines with ffmpeg drawtext, exactly as build_short.py
    does, and check no text pixel touches the frame edges."""
    from PIL import Image

    lines = wrap_caption(LONG, caption_size(LONG, None))
    assert len(lines) == 2
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        filters = []
        for k, line in enumerate(lines):
            capfile = tmp / f"cap{k}.txt"
            capfile.write_text(line, encoding="utf-8")
            filters.append(
                f"drawtext=fontfile={DEFAULT_FONT}:fontcolor=white:borderw=3:bordercolor=black"
                f":textfile={capfile}:fontsize={SIZE}:x=(w-text_w)/2:y={120 + k * int(SIZE * 1.2)}"
            )
        frame = tmp / "frame.png"
        subprocess.run(
            ["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "color=c=black:s=1080x1920:d=0.1",
             "-vf", ",".join(filters), "-frames:v", "1", str(frame)],
            check=True,
        )
        px = Image.open(frame).convert("L")
        bbox = px.getbbox()  # bounding box of non-black pixels
        assert bbox is not None, "nothing was rendered"
        left, _, right, _ = bbox
        assert left >= CAPTION_MARGIN - 10, f"text starts at x={left}, too close to the left edge"
        assert right <= WIDTH - CAPTION_MARGIN + 10, f"text ends at x={right}, too close to the right edge"


def main():
    failed = []
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
                print(f"  OK     {name}")
            except Exception as exc:  # noqa: BLE001
                print(f"  FAIL   {name}: {exc}")
                failed.append(name)
    if failed:
        print(f"\nFAIL: {len(failed)} test(s) failed")
        return 1
    print("\nOK: all caption tests passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
