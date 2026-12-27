"""Run from the source folder (tests, tools), the modules that talk to the torrent engine can not reach the one on this PC: scripts/engine_fence.py. A built Kodi has no such file beside
the add-on, so nothing happens there."""
import os
import runpy

_FENCE = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', '..', 'scripts', 'engine_fence.py')
if os.path.isfile(_FENCE):
    runpy.run_path(_FENCE)
