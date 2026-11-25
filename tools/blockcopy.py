#!/usr/bin/env python3
"""Copy a ROM range over another ROM range in a scratch copy (mutation proof).

    python3 tools/shared/tools/blockcopy.py SRC_ROM SCRATCH_ROM SRC_OFF:DST_OFF[:LEN] [...]

Offsets are ROM file offsets, hex or decimal. No other bytes are touched.
"""
import sys


def main():
    src, dst = sys.argv[1], sys.argv[2]
    jobs = []
    for spec in sys.argv[3:]:
        a, b, ln = (int(x, 0) for x in spec.split(":"))
        jobs.append((a, b, ln))
    data = bytearray(open(src, "rb").read())
    for a, b, ln in jobs:
        print("copy 0x%06X+0x%X -> 0x%06X" % (a, ln, b))
        data[b:b + ln] = data[a:a + ln]
    open(dst, "wb").write(bytes(data))
    print("wrote", dst)


if __name__ == "__main__":
    main()
