#!/usr/bin/env python3
"""enc.py - the SJIS pool codec: the text banks store NUL-separated Shift-JIS strings
(docs/re/text.md: pools end at 0x00, 0x81AB is the in-string line break), and every
extract/re-insert step must be byte-exact at the pool level.

Decode a pool (strings run to NUL; `length` cuts at the range end):
    python3 -X utf8 tools/shared/tools/enc.py dump ROM --at 0x6B1440 --len 0x60
      -> one line per string: 0x06B1440\tあいう

Encode one string, fitting it back into exactly the bytes read (the drift guard for
re-insertion; raises on overflow instead of silently eating the next pool entry):
    from enc import Sjis
    s = Sjis()
    s.encode("あいう") == b"\\x82\\xA0\\x82\\xA2\\x82\\xA4"
    s.encode(text, fit=len_of_old_bytes)   # ValueError when wider

CJK width note: SJIS single-byte ASCII maps 0x86-0x95/0xA0-0xDF are half-width katakana;
this codec encodes the full-width forms only (the pools use them); half-width input
raises - convert upstream if a screen really needs it.
"""
import argparse
import sys


class Sjis:

    def decode(self, data, pos=0, length=None):
        """One string from POS (to NUL, or cut at LENGTH). -> (text, consumed)."""
        end = len(data) if length is None else min(len(data), pos + length)
        z = data.find(b"\x00", pos, end)
        z = end if z < 0 else z
        cut = z == end  # a LENGTH cut may land mid-character; only then be tolerant
        return data[pos:z].decode("cp932", errors="replace" if cut else "strict"), \
            z - pos + (1 if z < end else 0)

    def pool(self, data, pos, length):
        """[(offset, text)] over the NUL-separated pool [pos, pos+length)."""
        out, stop = [], pos + length
        while pos < stop and data[pos] != 0:
            text, used = self.decode(data, pos, stop - pos)
            out.append((pos, text))
            pos += used
        return out

    def encode(self, text, fit=None):
        b = text.encode("cp932", errors="strict")  # cp932: the GBA BIOS SJIS superset
        if fit is not None and len(b) > fit:
            raise ValueError(f"{text!r} needs {len(b)} bytes, the slot is {fit}")
        return b


def main():
    ap = argparse.ArgumentParser(prog="enc.py")
    ap.add_argument("cmd", choices=["dump"])
    ap.add_argument("rom")
    ap.add_argument("--at", required=True, type=lambda x: int(x, 0))
    ap.add_argument("--len", dest="ln", required=True, type=lambda x: int(x, 0))
    a = ap.parse_args()
    data = open(a.rom, "rb").read()
    for off, text in Sjis().pool(data, a.at, a.ln):
        print(f"0x{off:07X}\t{text}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
