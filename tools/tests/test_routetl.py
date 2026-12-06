"""routetl.py (tools/shared/tools/routetl.py) from pytest: the route-file grammar
(`<span> <keys>` per line, `#`/blank skipped), the cumulative frame timeline, the
printed row form `f<frame> line<ln> <keys>`, `end f<last>` and --tail N. Synthetic
route files - the timeline is arithmetic over spans."""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROUTETL = os.path.join(HERE, "..", "routetl.py")
sys.path.insert(0, os.path.join(HERE, ".."))
import routetl  # noqa: E402


def run_cli(*args):
    return subprocess.run([sys.executable, "-X", "utf8", ROUTETL, *args],
                          capture_output=True, text=True)


def write_route(tmp_path, text):
    p = tmp_path / "route.txt"
    p.write_text(text, encoding="utf-8")
    return str(p)


def test_timeline_is_cumulative_and_skips_comments_and_blanks(tmp_path):
    route = write_route(tmp_path,
                        "# a comment\n"
                        "\n"
                        "10 a\n"
                        "   \n"
                        "5 -\n"
                        "20 b*3\n")
    assert routetl.timeline(route) == [(10, 3, "a"), (15, 5, "-"), (35, 6, "b*3")]


def test_cli_prints_rows_and_end_line(tmp_path):
    route = write_route(tmp_path, "10 a\n5 -\n")
    r = run_cli(route)
    assert r.returncode == 0
    lines = r.stdout.splitlines()
    assert lines[0] == "f    10 line   1 a"
    assert lines[1] == "f    15 line   2 -"
    assert lines[2] == "end f15"


def test_tail_keeps_only_the_last_n_rows_but_end_still_names_the_last_frame(tmp_path):
    route = write_route(tmp_path, "10 a\n5 -\n20 c\n")
    r = run_cli(route, "--tail", "2")
    lines = r.stdout.splitlines()
    assert lines[0] == "f    15 line   2 -"
    assert lines[1] == "f    35 line   3 c"
    assert lines[2] == "end f35"
