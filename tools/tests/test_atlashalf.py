"""Half-translated art detector (tools/shared/tools/atlashalf.py) on synthetic carts:
one HG04 partly rewritten, one fully, one untouched, one resized, one HG05 with a
changed run and an unchanged run, and one LZ payload with one changed tile.
Payload bytes stay below 0x10 so the LZ scanner cannot invent headers inside them."""
import os
import struct
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import atlas_codec  # noqa: E402
import atlashalf  # noqa: E402
from atlashalf import art_blocks, compare, glyphish  # noqa: E402

JP = bytearray(0x800)
EN = bytearray(0x800)


def hg04(rom, off, blocks):
    rom[off:off + 16] = b"HG\x04\x00" + struct.pack("<HHHI", len(blocks), 4, 0, len(blocks) * 64) + b"\x00\x00\x00\x00"
    for i, blk in enumerate(blocks):
        rom[off + 16 + i * 64:off + 16 + (i + 1) * 64] = blk


def hg05(rom, off, runs):
    rom[off:off + 4] = b"HG\x05\x00"
    struct.pack_into("<HH", rom, off + 4, len(runs), 0)
    base = off + 16 + 8 * len(runs)
    at = 0
    for i, run in enumerate(runs):
        struct.pack_into("<II", rom, off + 16 + 8 * i, at, len(run))
        rom[base + at:base + at + len(run)] = run
        at += len(run)


def lz(rom, off, data):
    rom[off:off + 4] = bytes([0x10, len(data) & 0xFF, (len(data) >> 8) & 0xFF, 0])
    p = off + 4
    for i in range(0, len(data), 8):
        chunk = data[i:i + 8]
        rom[p:p + 9] = b"\x00" + chunk + b"\x00" * (8 - len(chunk))
        p += 9


def blk(fill, tag=0):
    """64 bytes, no byte >= 0x10, distinguishable by fill."""
    return bytes([(fill + i) & 0x0F if i != 0 else tag for i in range(64)])


# JP cart: MIXED hg04 at 0x40, fully-changed at 0x300, untouched at 0x400,
# resized at 0x600, mixed hg05 at 0x500, mixed lz at 0x700.
hg04(JP, 0x40, [blk(1), blk(2), blk(3), blk(4)])
hg04(EN, 0x40, [blk(1), blk(9), blk(3), blk(8)])
hg04(JP, 0x300, [blk(1), blk(2)])
hg04(EN, 0x300, [blk(9), blk(8)])
hg04(JP, 0x400, [blk(5), blk(6)])
hg04(EN, 0x400, [blk(5), blk(6)])
hg04(JP, 0x600, [blk(1), blk(2)])
hg04(EN, 0x600, [blk(1), blk(2), blk(3)])
hg05(JP, 0x500, [blk(7)[:64] + blk(8)[:64], blk(9)[:32]])
hg05(EN, 0x500, [blk(7)[:64] + blk(1)[:64], blk(9)[:32]])
lz(JP, 0x700, bytes([1] * 64))
lz(EN, 0x700, bytes([1] * 32 + [2] * 32))


def rows():
    mixed, sized, only = compare(bytes(JP), bytes(EN))
    got = {off: (kind, tiles, changed, unchanged, glyphs)
           for off, kind, _bpp, tiles, changed, unchanged, glyphs in mixed}
    return got, sized, only


def test_mixed_containers_are_named_with_their_unchanged_tiles():
    got, sized, only = rows()
    assert set(got) == {0x40, 0x500, 0x700}, got
    for off, expect in ((0x40, ("hg04", 4, [1, 3], [0, 2])),
                        (0x500, ("hg05", 5, [2, 3], [0, 1, 4])),
                        (0x700, ("lz", 2, [1], [0]))):
        assert got[off][:4] == expect, (off, got[off])
        # the noise tiles carry 3+ indices at glyph-like coverage; the LZ fill (one
        # index, solid) does not
        assert set(got[off][4]) <= set(got[off][3]), (off, got[off])
        assert bool(got[off][4]) == (off != 0x700), (off, got[off])
    assert [r[0] for r in sized] == [0x600]
    assert only == []


def test_blocks_decode_per_container_kind():
    blocks = {(o, k): t for o, k, _b, t in art_blocks(bytes(JP))}
    assert len(blocks[(0x40, "hg04")]) == 4 and len(blocks[(0x40, "hg04")][0]) == 64
    assert len(blocks[(0x500, "hg05")]) == 5 and len(blocks[(0x500, "hg05")][0]) == 32
    assert len(blocks[(0x700, "lz")]) == 2 and blocks[(0x700, "lz")][1] == bytes([1] * 32)


def test_glyphish_separates_glyph_ink_from_flat_chrome():
    blank = atlas_codec.enc([[0] * 8 for _ in range(8)])
    flat = atlas_codec.enc([[3 if y < 2 else 0 for _ in range(8)] for y in range(8)])
    glyph = atlas_codec.enc([[(3 + (x + y) % 3) if (x + y) % 4 == 0 else 0
                              for x in range(8)] for y in range(8)])
    assert not glyphish(blank, 4) and not glyphish(flat, 4)
    assert glyphish(glyph, 4)


def test_cli_prints_rows_and_writes_the_tsv(tmp_path, monkeypatch, capsys):
    jp, en = tmp_path / "jp.bin", tmp_path / "en.bin"
    jp.write_bytes(bytes(JP))
    en.write_bytes(bytes(EN))
    monkeypatch.setattr(sys, "argv", ["atlashalf", str(jp), str(en),
                                      "--tsv", str(tmp_path / "o.tsv"),
                                      "--sheets", str(tmp_path / "png")])
    atlashalf.main()
    res = capsys.readouterr()
    out, err = res.out.splitlines(), res.err
    assert out[0] == "0x000040 hg04 bpp=4 tiles=4 changed=2 unchanged:0,2 glyphish:0,2"
    assert len(out) == 3 and "MIXED 3" in err
    assert (tmp_path / "o.tsv").read_text().splitlines()[0] == \
        "off\tkind\tbpp\ttiles\tchanged\tunchanged\tglyphish"
    assert (tmp_path / "png" / "hg04_000040.png").exists()
