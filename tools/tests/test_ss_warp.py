"""Savestate warp runner (tools/shared/tools/ss_warp.py): the state unwrap (mGBA 0.11
quick saves are PNGs with the state in a `gbAs` chunk), the whole-region reads (the shim's
`u8[0:]` lands one byte short of the region), and the raw state save. Fake cores only: the
boot half needs the vendored mGBA, so it lives with its callers - ss_disp/ss_obj/ss_save."""
import os
import struct
import sys
import zlib

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import ss_warp  # noqa: E402

RAW = b"\x07\x00\x00\x01\x03#\xfeY" + b"HIKARUNOGO\x00\x00AHKJ" + bytes(range(64))


def chunk(kind: bytes, payload: bytes) -> bytes:
    return struct.pack(">I", len(payload)) + kind + payload + struct.pack(
        ">I", zlib.crc32(kind + payload))


def quick_save() -> bytes:
    """mGBA 0.11's shape: IDAT screenshot, gbAs state, gbAx SRAM, IEND."""
    return b"\x89PNG\r\n\x1a\n" + b"".join((
        chunk(b"IHDR", struct.pack(">IIBBBBB", 240, 160, 8, 2, 0, 0, 0)),
        chunk(b"IDAT", zlib.compress(b"\x00" * 480)),
        chunk(b"gbAs", zlib.compress(RAW)),
        chunk(b"IEND", b""),
    ))


class _View:
    """The bindings' region view: subscriptable by slice, and `size` says how long it is."""

    def __init__(self, data: bytes):
        self.u8 = _Slice(data)
        self.size = len(data)


class _Slice:
    def __init__(self, data: bytes):
        self.data = data

    def __getitem__(self, at):
        return self.data[at]


class _Core:
    def __init__(self, **regions):
        self.memory = type("Memory", (),
                          {name: _View(data) for name, data in regions.items()})()


def test_state_bytes_unwraps_a_0_11_quick_save():
    assert ss_warp.state_bytes(quick_save()) == RAW


def test_state_bytes_passes_a_raw_state_straight_through():
    assert ss_warp.state_bytes(RAW) == RAW


def test_region_bytes_reads_the_whole_region_not_one_short():
    palette = bytes(range(256)) * 4  # 0x400: the truncation bug loses its last colour pair
    core = _Core(palette=palette, oam=bytes(1024))
    got = ss_warp.region_bytes(core, "palette")
    assert len(got) == 0x400 and got[-2:] == b"\xfe\xff", len(got)
    assert len(ss_warp.region_bytes(core, "oam")) == 1024


def test_save_state_writes_the_stream_that_warps_back_in(tmp_path):
    out = tmp_path / "free_play_main.ss0"
    ss_warp.save_state(_Saver(RAW), str(out))
    assert out.read_bytes() == RAW


def test_save_state_refuses_a_core_that_hands_back_nothing(tmp_path):
    with pytest.raises(RuntimeError, match="could not save a state"):
        ss_warp.save_state(_Saver(None), str(tmp_path / "s.ss0"))


class _Saver:
    def __init__(self, state):
        self.state = state

    def save_raw_state(self):
        return self.state
