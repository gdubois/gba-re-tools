"""The boot seam (tools/shared/tools/mgba_env.py): the one --poke grammar every probe shares, the
sys.path setup for the vendored build, and the LD_PRELOAD marker that stops the re-exec dance on its
second pass. `import mgba_env` runs ensure_env() for the game repos' bare-import preamble, so this
test sets that marker before importing - the test runner must not re-exec."""
import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
_VENDOR = os.path.normpath(os.path.join(HERE, "..", "..", "..", "mgba-build", "mgba-shim.so"))
_PREV = os.environ.get("LD_PRELOAD", "")
if os.path.exists(_VENDOR):  # marker already set => the import-time boot is a no-op here
    os.environ["LD_PRELOAD"] = (_PREV + ":" + _VENDOR).lstrip(":")
import mgba_env  # noqa: E402

if _PREV:  # each test sets its own marker state; an empty-but-set marker would un-skip a
    os.environ["LD_PRELOAD"] = _PREV  # game repo's emulator tests in a process that preloaded nothing
else:
    del os.environ["LD_PRELOAD"]


def test_parse_pokes_reads_hex_addr_and_decimal_val():
    assert mgba_env.parse_pokes(["800:0x0202A9A8:6"]) == [(800, 0x0202A9A8, 6, 4)]


def test_parse_pokes_accepts_the_documented_width_form():
    assert mgba_env.parse_pokes(["800:0x03000010:2:2"]) == [(800, 0x03000010, 2, 2)]


def test_parse_pokes_masks_val_to_32_bits():
    assert mgba_env.parse_pokes(["0:0x02000000:0x1FFFFFFFF"])[0][2] == 0xFFFFFFFF


def test_parse_pokes_rejects_wrong_field_counts():
    with pytest.raises(ValueError) as e:
        mgba_env.parse_pokes(["800:0x0202A9A8"])
    assert "FRAME:ADDR:VAL" in str(e.value)


def test_parse_pokes_rejects_negative_fields():
    for spec in ("800:-1:6", "-800:0x0202A9A8:6", "800:0x0202A9A8:-1"):
        with pytest.raises(ValueError) as e:
            mgba_env.parse_pokes([spec])
        assert "non-negative" in str(e.value)


def test_import_ran_the_boot_for_the_bare_import_preamble():
    # the compat shape: `import mgba_env` alone is the whole preamble, so the paths are set
    assert mgba_env.TOOLS in sys.path and mgba_env.HERE in sys.path


def test_ensure_env_reexecs_once_with_the_shim_preloaded(monkeypatch):
    if not os.path.exists(mgba_env.SHIM):
        pytest.skip("needs the vendored mgba-build/mgba-shim.so")
    monkeypatch.setenv("LD_PRELOAD", "")
    seen = []
    monkeypatch.setattr(os, "execv", lambda exe, argv: seen.append((exe, argv)))
    mgba_env.ensure_env()
    assert seen == [(sys.executable, [sys.executable] + sys.argv)]
    assert mgba_env.SHIM in os.environ["LD_PRELOAD"]  # the marker for the second pass


def test_ensure_env_is_a_noop_when_the_marker_is_already_set(monkeypatch):
    # the external LD_PRELOAD=... invocations (AGENTS.md, qa_shots' subprocess rows) run
    # on this branch: no re-exec, and the child imports the bindings directly
    monkeypatch.setenv("LD_PRELOAD", os.path.join(mgba_env.TOOLS, "mgba-build", "mgba-shim.so"))
    monkeypatch.setattr(os, "execv", lambda *a: pytest.fail("re-executed despite the marker"))
    mgba_env.ensure_env()
    assert mgba_env.TOOLS in sys.path


def test_ensure_env_is_idempotent_when_called_twice(monkeypatch):
    # the import already ran it; a consumer calling ensure_env() again must not re-exec
    monkeypatch.setenv("LD_PRELOAD", mgba_env.SHIM)
    monkeypatch.setattr(os, "execv", lambda *a: pytest.fail("re-executed on the second call"))
    mgba_env.ensure_env()
    mgba_env.ensure_env()
    assert mgba_env.HERE in sys.path


def test_no_empty_marker_is_left_in_the_session():
    # a game repo skips its emulator tests on `"LD_PRELOAD" in os.environ`; this file's bare
    # import must not leave an empty marker that un-skips them in a process that preloaded nothing
    assert os.environ.get("LD_PRELOAD") != ""  # absent or a real path, never an empty marker


def test_keys_maps_the_route_letters():
    assert mgba_env.KEYS["a"] == "KEY_A" and mgba_env.KEYS["start"] == "KEY_START"
    assert set(mgba_env.KEYS) == {"a", "b", "select", "start", "right", "left", "up", "down", "l", "r"}


def test_plan_of_reads_the_route_grammar(tmp_path):
    f = tmp_path / "r.txt"
    f.write_text("# comment\n240 -\n2 a|b\n\n30 start\n", encoding="utf-8")
    assert mgba_env.plan_of(str(f)) == [(240, "-"), (2, "a|b"), (30, "start")]


def test_route_consumers_share_the_grammar(monkeypatch):
    # ramwp and dmawp import KEYS/plan_of from here - one grammar, no local copies
    if not os.path.exists(mgba_env.SHIM):
        pytest.skip("needs the vendored mgba-build/mgba-shim.so")
    monkeypatch.setenv("LD_PRELOAD", mgba_env.SHIM)  # marker: their boot seam must not re-exec pytest
    import importlib
    for mod in ("ramwp", "dmawp"):
        try:
            m = importlib.import_module(mod)
        except Exception as e:  # bindings need the vendored build; skip when absent
            pytest.skip(f"{mod}: {e}")
        assert m.KEYS is mgba_env.KEYS and m.plan_of is mgba_env.plan_of


def test_check_arm_window_accepts_a_window_inside_the_plan():
    mgba_env.check_arm_window(50, 1500, [(100, "a"), (200, "-")])  # returns None


def test_check_arm_window_rejects_an_arm_frame_at_or_past_the_run_end():
    # the pass-184 trap: --frames is the TOTAL run length, so --from >= --frames
    # ends the frame loop before the arm frame. The probe must fail loudly instead
    # of printing "0 hits" that reads as quiet RAM.
    with pytest.raises(SystemExit) as e:
        mgba_env.check_arm_window(1200, 1200, [(1388, "-")])
    assert "never arm" in str(e.value)
    with pytest.raises(SystemExit) as e:
        mgba_env.check_arm_window(1500, 100, [(1388, "-")])
    assert "never arm" in str(e.value)


def test_check_arm_window_rejects_an_arm_frame_at_or_past_the_plan_end():
    with pytest.raises(SystemExit) as e:
        mgba_env.check_arm_window(2000, 3000, [(1388, "-")])
    assert "never arm" in str(e.value)


def test_check_arm_window_rejects_a_negative_arm_frame():
    with pytest.raises(SystemExit) as e:
        mgba_env.check_arm_window(-1, 1500, [(1388, "-")])
    assert "negative" in str(e.value)
