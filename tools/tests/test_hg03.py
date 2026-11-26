"""HG container scanning (tools/shared/tools/hg03.py): the one header predicate `scan` and
the filters each caller passes it. Every edge here is a fabricated header, so the rows are
byte choices, not ROM knowledge - the measured real-dump counts live in hg03.py's docstring.
One smoke row runs against the consuming repo's own `rom/` dump; it skips in a bare clone
(the ROMs are gitignored)."""
import glob
import os
import struct
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
from blobs import blobs  # noqa: E402
from hg03 import containers, decode, scan  # noqa: E402

PAD = b"\xff" * 16  # padding that cannot start a header


def header(typ=3, w=16, h=16, tail=b"\0" * 8):
    return b"HG" + bytes([typ, 0]) + struct.pack("<HH", w, h) + tail


def rom(*heads):
    """Header i at offset 32*i (16-byte header + 16 bytes of padding)."""
    return b"".join(h + PAD for h in heads)


OFF = [32 * i for i in range(10)]
BAD = rom(
    header(),                         # 0  clean container
    header(w=0),                      # 1  zero width
    header(h=0),                      # 2  zero height
    header(tail=b"\0" * 7 + b"\1"),   # 3  dirty tail: kept only where tail=False
    header(typ=1),                    # 4  another type
    header(h=65),                     # 5  over blobs' h<=64, inside the sheet's h<=80
    header(h=81),                     # 6  over the sheet's h<=80
    header(w=513),                    # 7  over blobs' w<=512
    header(w=1),                      # 8  under the sheet's w>=2
    header(typ=0x1F),                 # 9  outside the sheet's types 0-15
)


def kept(*a, **k):
    return [o for o, _, _, _ in scan(BAD, *a, **k)]


def test_containers_keeps_the_well_formed_header_only():
    assert list(containers(rom(header()))) == [(0, 3, 16, 16)]


def test_zero_w_or_h_is_not_a_container():
    assert list(containers(rom(header(w=0), header(h=0)))) == []


def test_type_filter_is_an_argument():
    assert list(containers(rom(header(typ=1)))) == []
    assert list(containers(rom(header(typ=1)), 1)) == [(0, 1, 16, 16)]
    assert kept(range(16)) == [OFF[0], OFF[4], OFF[5], OFF[6], OFF[7], OFF[8]]
    assert OFF[9] not in kept(range(16))          # the sheet's header window stops at 0x0f
    assert kept((0x1F,)) == [OFF[9]]


def test_dirty_tail_is_rejected_by_containers_and_kept_by_tail_false():
    assert list(containers(BAD)) == [(OFF[0], 3, 16, 16), (OFF[5], 3, 16, 65),
                                     (OFF[6], 3, 16, 81), (OFF[7], 3, 513, 16),
                                     (OFF[8], 3, 1, 16)]
    assert OFF[3] not in kept((3,))
    assert OFF[3] in kept((3,), tail=False)


def test_bounds_edges_are_inclusive_and_open_by_default():
    assert kept((3,), (1, None), (1, 64)) == [OFF[0], OFF[7], OFF[8]]
    assert kept((3,), (1, None), (1, 65)) == [OFF[0], OFF[5], OFF[7], OFF[8]]
    assert kept((3,), (2, 240), (2, 80)) == [OFF[0], OFF[5]]
    assert kept((3,)) == [OFF[0], OFF[5], OFF[6], OFF[7], OFF[8]]   # hg03: no bounds at all
    assert kept(range(16), (2, 240), (2, 80)) == [OFF[0], OFF[4], OFF[5]]


def test_blobs_default_filter_is_the_documented_one():
    """hikaru2 docs/re/graphics.md publishes 264 blobs on game 2's dump, and that number is
    these arguments - so a drift in blobs.py has to fail here, not in a pass log."""
    assert [o for o, _, _ in blobs(BAD)] == [OFF[0], OFF[3], OFF[8]]
    assert blobs(BAD) == [(o, w, h) for o, _, w, h in scan(BAD, (3,), (1, 512), (1, 64),
                                                           tail=False)]


def test_decode_reads_the_payload_and_refuses_anything_else():
    head = header(h=4) + struct.pack("<4H", 0x7FFF, 0x001F, 0x03E0, 0x7C00)
    assert decode(head, 0) == (16, 4, [0x7FFF, 0x001F, 0x03E0, 0x7C00])
    with pytest.raises(AssertionError, match="not an HG type-03 container"):
        decode(rom(header(typ=1)), 0)


ROM_DIR = os.path.join(HERE, "..", "..", "..", "..", "rom")


@pytest.mark.skipif(not glob.glob(os.path.join(ROM_DIR, "*.gba")),
                    reason="no rom/ in this checkout (ROMs are gitignored)")
def test_real_rom_smoke():
    """The consuming repo's own dump: the filter hierarchy has to hold on a real ROM and the
    first container has to decode (exact counts are per-dump, in hg03.py's docstring)."""
    data = open(sorted(glob.glob(os.path.join(ROM_DIR, "*.gba")))[0], "rb").read()
    rows = list(containers(data))
    assert rows and all(w and h for _, _, w, h in rows)
    assert all(data[o + 8:o + 16] == b"\0" * 8 for o, _, _, _ in rows)
    assert {(o, t) for o, t, _, _ in rows} <= {(o, t) for o, t, _, _ in scan(data, range(16))}
    assert {(o, w, h) for o, w, h in blobs(data)} <= {(o, w, h) for o, _, w, h in rows}
    _, h, codes = decode(data, rows[0][0])
    assert len(codes) == h and all(c <= 0x7FFF for c in codes)
