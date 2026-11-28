"""The boot-probe mappers' pure math (tools/atlasmap.py, tools/zerowindow.py).

The boot halves need the vendored mGBA and skip the package suite; these pin the
probe-pattern arithmetic and the diff reports - the parts that decide which tile owns
a pixel and whether a window paints the screen at all."""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import atlasmap  # noqa: E402
import zerowindow  # noqa: E402


def test_credit_attributes_pixels_to_the_probe_pattern():
    # 4 blocks -> probes k=0,1. Block 1 (index 1) vanishes only in probe 0; block 3
    # (index 3) vanishes in both.
    masks = np.zeros((10, 10), dtype=np.uint16)
    masks[2, 4] = 0b01  # block 1
    masks[3, 4] = 0b01
    masks[5, 7] = 0b11  # block 3
    got = atlasmap.credit(masks, nblocks=4)
    assert got[1] == [4, 2, 4, 3], got[1]
    assert got[3] == [7, 5, 7, 5], got[3]


def test_credit_reports_unattributable_pixels_as_minus_one():
    masks = np.zeros((4, 4), dtype=np.uint16)
    masks[0, 0] = 0b100  # pattern beyond a 3-block window: shared/duplicated art
    masks[1, 1] = 0b000  # never changed: not credited at all
    got = atlasmap.credit(masks, nblocks=3)
    assert list(got) == [-1], got
    assert got[-1] == [0, 0, 0, 0]


def test_zero_window_diff_report_bands_and_bbox():
    base = np.zeros((8, 8, 3), dtype=np.uint8)
    zeroed = base.copy()
    zeroed[2, 1] = (4, 4, 4)
    zeroed[3, 1:4] = (5, 5, 5)
    rep = zerowindow.diff_report(base, zeroed)
    assert rep["px"] == 4, rep
    assert rep["bbox"] == (1, 2, 3, 3), rep
    assert rep["rows"] == {2: 1, 3: 3}, rep


def test_zero_window_diff_report_says_nothing_changed():
    a = np.random.default_rng(1).integers(0, 255, (5, 5, 3))
    assert zerowindow.diff_report(a, a.copy()) == {"px": 0, "bbox": None, "rows": {}}
