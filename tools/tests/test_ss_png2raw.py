"""Savestate bridge (tools/shared/tools/ss_png2raw.py): mGBA >= 0.11 quick saves are PNGs with
the state zlib-compressed in a `gbAs` chunk, which the repo's mgba python binding
refuses. Synthetic PNG - the GUI states themselves are gitignored."""
import os
import struct
import sys
import zlib

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from ss_png2raw import main, state_of  # noqa: E402

RAW = b"\x07\x00\x00\x01\x03#\xfeY" + b"HIKARUNOGO\x00\x00AHKJ" + bytes(range(64))


def chunk(kind: bytes, payload: bytes) -> bytes:
    return struct.pack(">I", len(payload)) + kind + payload + struct.pack(
        ">I", zlib.crc32(kind + payload))


def png(*chunks: bytes) -> bytes:
    return b"\x89PNG\r\n\x1a\n" + b"".join(chunks)


def screenshot_with_state() -> bytes:
    """The shape mGBA 0.11 writes: IDAT screenshot, then gbAs, then gbAx SRAM."""
    return png(
        chunk(b"IHDR", struct.pack(">IIBBBBB", 240, 160, 8, 2, 0, 0, 0)),
        chunk(b"IDAT", zlib.compress(b"\x00" * 480)),
        chunk(b"gbAs", zlib.compress(RAW)),
        chunk(b"gbAx", struct.pack(">II", 2, 0x8000) + zlib.compress(b"\xff" * 32)),
        chunk(b"IEND", b""),
    )


def test_state_of_recovers_the_raw_stream():
    assert state_of(screenshot_with_state()) == RAW


def test_old_raw_state_is_not_a_png():
    with pytest.raises(ValueError, match="not a PNG"):
        state_of(RAW)


def test_png_without_a_state_chunk_is_rejected():
    with pytest.raises(ValueError, match="no gbAs"):
        state_of(png(chunk(b"IHDR", b"\0" * 13), chunk(b"IEND", b"")))


def test_cli_writes_a_loadable_file(tmp_path):
    src = tmp_path / "freeplay_side.ss0"
    src.write_bytes(screenshot_with_state())
    main([str(src)])
    out = tmp_path / "freeplay_side.raw.ss0"
    assert out.read_bytes() == RAW
