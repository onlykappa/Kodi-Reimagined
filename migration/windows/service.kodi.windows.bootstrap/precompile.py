"""Compile TMDb Helper and the script modules to bytecode in the background (PC #122).

Kodi never writes .pyc files for add-ons, so `addons/` had no `__pycache__` at all and every TMDb Helper call (a show page makes two: the seasons, then the season) compiled its 371 files from
source before doing anything: 1.8 to 7 s per call, 0.3 to 0.7 s once compiled (tester, measured). An explicit compileall run works with Kodi's own interpreter. The first run takes about 22 s,
later ones about 7 s (stale files only). Compatible with Kodi's embedded Python 3.8 (one worker).
"""
import os
import time
import json
import sys
import hashlib


def names(addons):
    return sorted(n for n in os.listdir(addons) if n == 'plugin.video.themoviedb.helper' or n.startswith('script.module.'))


def pyc_count(addons):
    """How many .pyc files the add-on folders hold (a before / after count shows whether a run wrote anything new or only checked)."""
    total = 0
    for name in names(addons):
        for _, _, files in os.walk(os.path.join(addons, name)):
            total += sum(1 for f in files if f.endswith('.pyc'))
    return total


def run(addons, abort, log, clock=time.time, compile_dir=None, marker=None):
    """Compile each add-on folder; stops when abort() says Kodi is closing. Returns how many were compiled. Never raises."""
    try:
        identity = None
        if marker:
            manifest = os.path.join(os.path.dirname(addons), 'windows-manifest.json')
            try:
                with open(manifest, 'rb') as stream:
                    identity = [sys.implementation.cache_tag, hashlib.sha256(stream.read()).hexdigest()]
                with open(marker, encoding='utf-8') as stream:
                    if json.load(stream) == identity:
                        log('Kodi Windows precompile: this package already compiled; skipped directory scan')
                        return 0
            except (OSError, ValueError):
                pass
        if compile_dir is None:
            import compileall

            def compile_dir(folder):      # file by file, so a page that is opening gets its turn (abort waits for it: give_way.py)
                fine = True
                for place, _, files in os.walk(folder):
                    for name in sorted(files):
                        if name.endswith('.py'):
                            if abort():
                                return False
                            fine = bool(compileall.compile_file(os.path.join(place, name), quiet=2)) and fine
                return fine
        began, done, success = clock(), 0, True
        before = pyc_count(addons)
        for name in names(addons):
            folder = os.path.join(addons, name)
            if abort():
                success = False
                break
            if os.path.isdir(folder):
                if compile_dir(folder) is False:
                    success = False
                done += 1
        after = pyc_count(addons)
        log('Kodi Windows precompile: %d add-ons compiled in %.1f s (%d .pyc files before, %d after: %s)' % (
            done, clock() - began, before, after, 'wrote %d new' % (after - before) if after > before else 'nothing new, only checked'))
        if marker and identity and success and done and not abort():
            try:
                os.makedirs(os.path.dirname(marker), exist_ok=True)
                with open(marker + '.tmp', 'w', encoding='utf-8') as stream:
                    json.dump(identity, stream)
                os.replace(marker + '.tmp', marker)
            except OSError:
                pass
        return done
    except Exception as error:
        log('Kodi Windows precompile failed: ' + type(error).__name__)
        return 0
