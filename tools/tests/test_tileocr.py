#!/usr/bin/env python3
"""Pin for tileocr.py: a synthetic 6-tile font atlas and a VRAM strip with the
tiles shuffled in; every tile must be found at its offset, index and --tbl character."""
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import atlas_codec  # noqa: E402

TOOL = os.path.join(os.path.dirname(HERE), "tileocr.py")


def main():
    grids = [[[(x + 17 * k) & 15 for x in range(8)] for _ in range(8)]
             for k in range(6)]
    atlas = b"".join(atlas_codec.enc(g) for g in grids)
    v = (bytes(32) + atlas_codec.enc(grids[2]) + atlas_codec.enc(grids[0])
         + b"\x5A" * 32 + atlas_codec.enc(grids[5]))

    with tempfile.TemporaryDirectory() as td:
        p = lambda n: os.path.join(td, n)
        open(p("a.bin"), "wb").write(atlas)
        open(p("v.bin"), "wb").write(v)
        open(p("t.tbl"), "w", encoding="utf-8").write("00=A\n02=B\n05=C\n")
        r = subprocess.run([sys.executable, "-X", "utf8", TOOL, p("a.bin"), p("v.bin"),
                            "--tbl", p("t.tbl")],
                           capture_output=True, text=True)
        assert r.returncode == 0, r.stderr
        out = r.stdout
        assert "vram+0x00020 tile=2 0x02 B" in out, out
        assert "vram+0x00040 tile=0 0x00 A" in out, out
        assert "vram+0x00080 tile=5 0x05 C" in out, out
        assert "atlas hits: 3 of 5 tiles" in out, out
    print("ok")


if __name__ == "__main__":
    main()
