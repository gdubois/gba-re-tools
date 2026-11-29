"""Register read-off (tools/shared/tools/ss_disp.py): the IO offset table and the u16 decode.

The offsets are GBA hardware, not game addresses, so the way this tool goes wrong is a
swapped row - BGCNT0-3 live at 0x008/0x00A/0x00C/0x00E and the scroll pairs at
0x010..0x01E - or a window register read from the wrong address. A synthetic 256-byte IO
image catches both without a cart, and `--help` must not boot an emulator."""
import os
import struct
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
TOOL = os.path.join(HERE, "..", "ss_disp.py")
import ss_disp  # noqa: E402

# one plausible screen: mode 0, BG0+BG1 on, OBJ map at 1100h; BG1 is the text layer
IO = {0x000: 0x1403, 0x008: 0x0603, 0x00A: 0x0204, 0x00C: 0x0705, 0x00E: 0x0006,
      0x010: 0x00F0, 0x012: 0x01FF, 0x014: 0x000A, 0x016: 0x0000, 0x018: 0x0014,
      0x01A: 0x0000, 0x01C: 0x0000, 0x01E: 0x0000,
      0x0A0: 0x0060, 0x0A2: 0x0028, 0x0A4: 0x0000, 0x0A6: 0x0000,
      0x0A8: 0x0012, 0x0AA: 0x001C}


class U16:
    """The shape of `core.memory.io.u16`: little-endian u16 indexed by IO offset."""

    def __init__(self, image: bytes):
        self.image = image

    def __getitem__(self, addr):
        return int.from_bytes(self.image[addr:addr + 2], "little")


def io() -> U16:
    image = bytearray(0x100)
    for addr, val in IO.items():
        struct.pack_into("<H", image, addr, val)
    return U16(bytes(image))


def test_io_table_names_the_hardware_offsets():
    at = dict(ss_disp.REGS)
    assert at[0x008] == "BG0CNT" and at[0x00A] == "BG1CNT"
    assert at[0x00C] == "BG2CNT" and at[0x00E] == "BG3CNT"
    assert at[0x012] == "BG0VOFS" and at[0x01C] == "BG3HOFS"
    assert at[0x0A8] == "WININ" and at[0x0AA] == "WINOUT"
    assert len(ss_disp.REGS) == 19 and len(set(at.values())) == 19
    assert all(0 <= addr < 0x100 and addr % 2 == 0 for addr, _ in ss_disp.REGS)
    assert all(len(name) <= 8 for _, name in ss_disp.REGS)  # the 8-column report


def test_u16_decode_puts_every_register_on_its_own_row():
    vals = ss_disp.read_regs(io())
    for addr, name in ss_disp.REGS:
        assert vals[name] == IO[addr], (name, hex(addr))
    assert vals["BG1CNT"] == 0x0204 and vals["BG1HOFS"] == 0x000A
    assert vals["WININ"] == 0x0012 and vals["WIN1H"] == 0x0000


def test_report_is_fixed_width_upper_hex_in_table_order():
    rows = ss_disp.lines(ss_disp.read_regs(io())).splitlines()
    assert len(rows) == len(ss_disp.REGS)
    assert rows[0] == "DISPCNT  1403"
    assert rows[4] == "BG1CNT   0204"
    assert rows[-1] == "WINOUT   001C"


def test_cli_help_boots_nothing():
    r = subprocess.run([sys.executable, "-X", "utf8", TOOL, "--help"],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert "--frame" in r.stdout and "] rom state" in r.stdout
