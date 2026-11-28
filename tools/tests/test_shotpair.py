"""shotpair.pair(): JP-over-EN zoom-pair canvas geometry (tools/shotpair.py)."""
import os
import sys

from PIL import Image

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import shotpair  # noqa: E402


def _png(dirpath, name, color):
    p = os.path.join(dirpath, name)
    Image.new("RGB", (240, 160), color).save(p)
    return p


def test_pair_stacks_regions_and_scales(tmp_path):
    jp = _png(str(tmp_path), "jp.png", (1, 2, 3))
    en = _png(str(tmp_path), "en.png", (4, 5, 6))
    out = str(tmp_path / "pair.png")
    path, sizes = shotpair.pair(jp, en, out, [(52, 8, 88, 32), (0, 0, 240, 160)], scale=2)
    im = Image.open(path)
    assert im.size == (480 * 2 + 8, (64 + 8) + (320 + 8) - 8), im.size
    assert (im.getpixel((0, 0)), im.getpixel((490, 0))) == ((1, 2, 3), (4, 5, 6))


def test_pair_defaults_to_whole_frames(tmp_path):
    jp = _png(str(tmp_path), "jp.png", (7, 7, 7))
    en = _png(str(tmp_path), "en.png", (8, 8, 8))
    path, sizes = shotpair.pair(jp, en, str(tmp_path / "p.png"), None, 1)
    assert sizes == [(240, 160)]
    assert Image.open(path).size == (488, 160)
