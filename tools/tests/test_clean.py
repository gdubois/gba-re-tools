"""clean.py (tools/shared/tools/clean.py) from pytest: the publish gate (no tag anywhere
-> skipped unless --force), the dry-run default, and what --yes deletes vs keeps.
Synthetic git repos in tmp_path: build/, work/, tools/, rom/ fixtures - no real project,
no real disk reclaimed."""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
CLEAN = os.path.join(HERE, "..", "clean.py")

def _env():
    """Env without GIT_*: a caller that isolates a repo (commit hooks, test runners) can leak
    GIT_DIR/GIT_WORK_TREE/GIT_INDEX_FILE; inherited here they redirect the fixture's and
    clean.py's git calls at the caller's repo instead of the tmp repo."""
    return {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}


def sh(*args, cwd=None):
    return subprocess.run(args, capture_output=True, text=True, cwd=cwd, env=_env())


def run_cli(repo, *extra):
    return subprocess.run([sys.executable, "-X", "utf8", CLEAN, str(repo), *extra],
                          capture_output=True, text=True, env=_env())


def make_repo(tmp_path, published=True):
    repo = tmp_path / "proj"
    (repo / "rom").mkdir(parents=True)
    (repo / "build").mkdir()
    (repo / "work" / "states").mkdir(parents=True)
    (repo / "tools" / "mesen").mkdir(parents=True)
    (repo / ".gitignore").write_text("build/\nwork/\ntools/mesen/\n", encoding="utf-8")
    (repo / "build" / "game.gba").write_bytes(b"\x00" * 64)
    (repo / "work" / "junk.bin").write_bytes(b"\x00" * 32)
    (repo / "work" / "states" / "slot.state").write_bytes(b"\x01" * 16)
    (repo / "tools" / "mesen" / "Mesen.exe").write_bytes(b"\x00" * 16)
    (repo / "rom" / "base.gba").write_bytes(b"\x02" * 16)
    r = sh("git", "init", "-q", cwd=repo)
    assert r.returncode == 0 and (repo / ".git").is_dir(), f"git init failed: {r.stderr}"
    sh("git", "add", "-A", cwd=repo)
    sh("git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "x", cwd=repo)
    if published:
        sh("git", "tag", "v1", cwd=repo)
    return repo


def test_unpublished_repo_is_skipped_without_force(tmp_path):
    repo = make_repo(tmp_path, published=False)
    r = run_cli(repo)
    assert r.returncode == 0 and "not published" in r.stdout
    assert (repo / "build").exists()


def test_dry_run_lists_without_deleting(tmp_path):
    repo = make_repo(tmp_path)
    r = run_cli(repo)
    assert r.returncode == 0 and "to free (dry run; --yes to delete)" in r.stdout
    assert (repo / "build" / "game.gba").exists()
    assert "build" in r.stdout


def test_yes_deletes_rebuildables_and_keeps_the_protected(tmp_path):
    repo = make_repo(tmp_path)
    r = run_cli(repo, "--yes")
    assert r.returncode == 0 and "freed" in r.stdout
    assert not (repo / "build").exists()          # rebuildable
    assert not (repo / "tools" / "mesen").exists()  # downloadable emulator
    assert not (repo / "work" / "junk.bin").exists()
    assert (repo / "work" / "states" / "slot.state").exists()  # KEEP list
    assert (repo / "rom" / "base.gba").exists()   # never touched
    assert (repo / ".gitignore").exists()         # tracked file untouched


def test_force_cleans_an_unpublished_repo(tmp_path):
    repo = make_repo(tmp_path, published=False)
    r = run_cli(repo, "--force", "--yes")
    assert r.returncode == 0 and "freed" in r.stdout
    assert not (repo / "build").exists()
