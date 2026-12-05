"""Savestate -> OBJ handoff (tools/shared/tools/ss_obj.py): which regions are dumped, in
what order objmap wants them, and which options reach it. The tool's own logic is the
warp plus this argv; the OBJ decode itself is objmap.py's (game repo) and objprobe.py's,
pinned by test_objprobe.py, and the VRAM window render is rawtile.py's."""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
TOOL = os.path.join(HERE, "..", "ss_obj.py")
import ss_obj  # noqa: E402

DUMPS = {r: "/out/" + r + ".bin" for r in ss_obj.DUMPS}  # literal, not os.path.join: the argv pin is platform-neutral (Windows join would inject backslashes the expected list lacks)


def test_the_dump_order_is_vram_oam_palette():
    # objmap takes them positionally: reading OAM as the palette is silent nonsense
    assert ss_obj.DUMPS == ("vramfull", "oam", "palette")


def test_objmap_argv_is_positional_then_options():
    cmd = ss_obj.objmap_cmd("/repo/tools/objmap.py", DUMPS, "/repo/build/game.gba", "0:0", None)
    assert cmd[0] == sys.executable
    assert cmd[1:] == ["/repo/tools/objmap.py", "/out/vramfull.bin", "/out/oam.bin",
                       "/out/palette.bin", "/repo/build/game.gba",
                       "--rom-pool", "0:0", "--runs"]


def test_box_filter_and_rom_pool_reach_objmap():
    cmd = ss_obj.objmap_cmd("objmap.py", DUMPS, "game.gba", "0x1000:0x2000", "190:60:50:100")
    assert cmd[cmd.index("--rom-pool") + 1] == "0x1000:0x2000"
    assert cmd[-2:] == ["--box", "190:60:50:100"]


def test_no_box_means_no_box_flag():
    cmd = ss_obj.objmap_cmd("objmap.py", DUMPS, "game.gba", "0:0", None)
    assert "--box" not in cmd


def test_cli_help_boots_nothing():
    r = subprocess.run([sys.executable, "-X", "utf8", TOOL, "--help"],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    for flag in ("--frame", "--box", "--rom-pool"):
        assert flag in r.stdout
