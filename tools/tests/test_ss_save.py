"""The reload proof (tools/shared/tools/ss_save.py): the state this tool writes is only
worth its bytes if reloading it replays the routed frame exactly. Identical -> exit 0 and
the wording QA greps for; a drift -> the named failure and exit 1. The route run and both
warps go through ss_warp (pinned there); they need the vendored mGBA, so they are not
exercised here - and `--help` must not boot one."""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
TOOL = os.path.join(HERE, "..", "ss_save.py")
import ss_save  # noqa: E402

FRAME = bytes(range(64))


def test_a_state_that_replays_its_frame_passes():
    assert ss_save.verdict(FRAME, bytes(FRAME)) == ("reloads identically", 0)


def test_a_state_that_drifts_names_the_failure_and_fails():
    drifted = bytearray(FRAME)
    drifted[63] = 0xFF
    assert ss_save.verdict(FRAME, bytes(drifted)) == ("DIFFERS after reload", 1)


def test_an_empty_frame_is_not_a_pass_by_accident():
    assert ss_save.verdict(b"", b"\x00")[1] == 1


def test_cli_help_boots_nothing():
    r = subprocess.run([sys.executable, "-X", "utf8", TOOL, "--help"],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    for flag in ("--route", "--shot", "--out"):
        assert flag in r.stdout
