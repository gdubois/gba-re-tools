#!/usr/bin/env python3
"""Self-healing LD_PRELOAD for the mGBA Python bindings: `import mgba_env` before any `import mgba`.

libmgba in the game repo's tools/mgba-build is built without PNG, so it drops the eReader symbols; without
tools/mgba-build/mgba-shim.so preloaded, `import mgba` dies on
`undefined symbol: EReaderScanLoadImage`. LD_PRELOAD is read at exec, so set it and re-exec once
(the second pass sees the shim already listed and imports normally). Windows clones have no .so to
preload, so it is a no-op there.
"""
import os
import sys

# shortcut: the shim is vendored per game repo, so the caller's tools/mgba-build (harness commands all run from
# the repo root) is the fallback; a copy vendored next to this file would win if one ever lands here.
SHIM = next((p for p in (os.path.join(os.path.dirname(os.path.abspath(__file__)), "mgba-build", "mgba-shim.so"),
                         os.path.join(os.getcwd(), "tools", "mgba-build", "mgba-shim.so")) if os.path.exists(p)), "")

if SHIM and "mgba-shim.so" not in os.environ.get("LD_PRELOAD", ""):
    os.environ["LD_PRELOAD"] = (os.environ.get("LD_PRELOAD", "") + ":" + SHIM).lstrip(":")
    os.execv(sys.executable, [sys.executable] + sys.argv)
