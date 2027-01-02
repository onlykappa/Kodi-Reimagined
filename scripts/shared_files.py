"""Where a shared file is. The source is sorted by subject (migration/bundled-bootstrap/<subject>/name.py); the finished app is flat, so `import name` and "the file beside me" work.

    <subject>/name.py         in the app: resources/lib/name.py
    <subject>/start/name.py   in the app: name.py, what Kodi starts by its name
    everything else           in the app: the same place

Tests, page builders and rigs read a flat copy laid out like the app: BOOT is its folder, LIB its resources/lib. It is made when it is needed, whole, under a name that stands for exactly this
state of the source (migration/shared-flat-<number>), so nobody ever sees half a copy or an old one. The packers do not use it for what they pack: lay() writes from the source each time.

    shared_files.LIB / 'own_play.py'       to import, run or read
    shared_files.find('own_play')          the real file, to change it
    python scripts/shared_files.py own_play cast      the same, on the command line. An error's file line works too.

An error in a test names the real file already (_real_names)."""
import hashlib
import os
import re
import shutil
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OLD = 'migration/bundled-bootstrap'
FLAT = 'shared-flat-'
SUBJECTS = ('streaming', 'providers', 'links', 'debrid', 'downloads', 'drive', 'library', 'sports', 'live', 'player', 'subtitles', 'tv', 'accounts', 'addons', 'settings', 'pages', 'p2p', 'base')
KEEP_SECONDS = 2 * 3600      # a copy nobody took for this long is cleared; a test that runs takes it at its start
_ready = {}


def place(name):
    """Where this source file lies in the app."""
    parts = name.split('/')
    if len(parts) < 2 or parts[0] not in SUBJECTS:
        return name
    return '/'.join(parts[2:]) if parts[1] == 'start' and len(parts) > 2 else 'resources/lib/' + '/'.join(parts[1:])


def _files(folder):
    """{name: (path, size, time)} of everything below, without Python's own leftovers."""
    found, waiting = {}, [(str(folder), '')]
    while waiting:
        where, before = waiting.pop()
        for entry in os.scandir(where):
            if entry.name == '__pycache__' or entry.name.endswith('.pyc'):
                continue
            if entry.is_dir():
                waiting.append((entry.path, before + entry.name + '/'))
            else:
                said = entry.stat()
                found[before + entry.name] = (entry.path, said.st_size, said.st_mtime_ns)
    return found


def _plan(folder, files=None):
    """{place in the app: source name}. Two files for one place stop everything."""
    plan, taken = {}, {}
    for name in sorted(files if files is not None else _files(folder)):
        target = place(name)
        other = taken.setdefault(target.lower(), name)
        if other != name:
            raise ValueError('Two shared files would lie in the same place in the app (%s): %s and %s' % (target, other, name))
        plan[target] = name
    return plan


def _copy(files, plan, target):
    made = set()
    for name, source in plan.items():
        to = os.path.join(str(target), *name.split('/'))
        folder = os.path.dirname(to)
        if folder not in made:
            os.makedirs(folder, exist_ok=True)
            made.add(folder)
        shutil.copy2(files[source][0], to)


def lay(root, target):
    """The shared files of the checkout `root`, written straight from the source into `target` as they lie in the app. For the packers."""
    files = _files(Path(root) / OLD)
    _copy(files, _plan(None, files), target)
    return target


def outside(root=ROOT):
    """Program files that lie in no subject."""
    return [name for name in sorted(_files(Path(root) / OLD)) if name.endswith('.py') and name.split('/')[0] not in SUBJECTS]


def _changed(copy, files, plan):
    """What differs between a copy and the source: a person changed the copy, or something wrote into it."""
    there = {name: said[1:] for name, said in _files(copy).items()}
    wanted = {name: files[source][1:] for name, source in plan.items()}
    return sorted(name for name in set(there) | set(wanted) if there.get(name) != wanted.get(name))


def boot(root=ROOT):
    """The flat copy for this state of the source; made when it is not there."""
    root = Path(root).resolve()
    if root in _ready:
        return _ready[root]
    for _ in range(5):
        files = _files(root / OLD)
        plan = _plan(None, files)
        state = hashlib.sha256(repr([(name, source, files[source][1:]) for name, source in plan.items()]).encode()).hexdigest()[:12]
        copy = root / 'migration' / (FLAT + state)
        if not copy.is_dir():
            side = root / 'migration' / ('%s%s.making-%d' % (FLAT, state, os.getpid()))
            shutil.rmtree(side, ignore_errors=True)
            try:
                _copy(files, plan, side)
            except FileNotFoundError:      # a file was moved while we copied
                shutil.rmtree(side, ignore_errors=True)
                continue
            if _files(root / OLD) != files:      # somebody saved a file meanwhile: that is another state
                shutil.rmtree(side, ignore_errors=True)
                continue
            _name(side, copy)
            _clear(root, copy)
        wrong = _changed(copy, files, plan)
        if wrong:
            raise RuntimeError('The flat copy was changed (%s). Change the real file, %s, and delete the folder %s: it is made again.'
                               % (', '.join(wrong[:3]), root / OLD / plan.get(wrong[0], wrong[0]), copy))
        os.utime(copy)
        _ready[root] = copy
        _real_names()
        return copy
    raise RuntimeError('The shared files change all the time: no flat copy could be made')


def _name(side, copy):
    """The finished side folder gets its name. Another test may have been first; then ours is not needed."""
    for wait in (.05, .1, .2, .4, .8, 1.6, 0):
        try:
            os.rename(side, copy)
            return
        except OSError:
            if copy.is_dir():
                shutil.rmtree(side, ignore_errors=True)
                return
            if not wait:
                raise
            time.sleep(wait)      # a virus scanner holds a new folder for a moment


def _clear(root, keep):
    for old in (root / 'migration').glob(FLAT + '*'):
        try:
            if old != keep and time.time() - old.stat().st_mtime > KEEP_SECONDS:
                shutil.rmtree(old, ignore_errors=True)
        except OSError:
            pass      # another test cleared it


def __getattr__(name):      # BOOT and LIB are made only for who asks
    if name == 'BOOT':
        return boot()
    if name == 'LIB':
        return boot() / 'resources/lib'
    raise AttributeError(name)


def path(name, root=ROOT):
    """A path as the repository says it, or below migration ('migration/bundled-bootstrap/live.py', 'bundled-bootstrap/live.py', 'migration/windows/ui'): the flat copy for a shared file, else
    the file itself."""
    name = str(name).replace('\\', '/')
    for start in (OLD, OLD.split('/')[1]):
        if name == start or name.startswith(start + '/'):
            return boot(root) / name[len(start) + 1:]
    if not (Path(root) / name).exists() and (Path(root) / 'migration' / name).exists():
        return Path(root) / 'migration' / name
    return Path(root) / name


def name_of(where, root=ROOT):
    """The name path() takes, for a file of the flat copy, the source or any other place in the repository."""
    said = Path(where).resolve().relative_to(Path(root).resolve()).as_posix()
    parts = said.split('/')
    if len(parts) > 2 and parts[0] == 'migration' and parts[1].startswith(FLAT):
        return OLD + '/' + '/'.join(parts[2:])
    return OLD + '/' + place(said[len(OLD) + 1:]) if said.startswith(OLD + '/') else said


def walk(folder='migration', suffix='.py', root=ROOT):
    """[(name, file)] of every file below, each shared file once: its real file, with the name path() takes. For checks that read all of the source."""
    found = []
    for where, folders, files in os.walk(Path(root) / folder):
        folders[:] = sorted(f for f in folders if f != '__pycache__' and not f.startswith(FLAT))
        found += [(name_of(Path(where) / f, root), Path(where) / f) for f in files if f.endswith(suffix)]
    return sorted(found)


def find(name, root=ROOT):
    """The real source file of 'own_play', 'own_play.py', 'cast.py' beside ('./cast.py') or any path into a flat copy."""
    said = str(name).replace('\\', '/')
    cut = re.search(re.escape(FLAT) + r'[0-9a-f]+/(.+)', said)
    said = cut.group(1) if cut else said
    plan = _plan(Path(root) / OLD)
    beside = said.startswith('./')
    said = said[2:] if beside else said
    tries = [said] if beside or cut or '/' in said else ['resources/lib/' + said, said]
    for one in tries + [t + '.py' for t in tries]:
        if one in plan:
            return Path(root) / OLD / plan[one]
    raise FileNotFoundError('No shared file %s' % name)


def real(text):
    """Text with every path into a flat copy turned into the real file."""
    def said(match):
        try:
            return str(find(match.group(0).replace('\\\\', '/')))
        except (OSError, ValueError):
            return match.group(0)
    return re.sub(r'(?:[A-Za-z]:)?[^\s"\'<>|:]*' + re.escape(FLAT) + r'[0-9a-f]+[\\/][^\s"\'<>|:,)]+', said, text)


def _real_names():
    """A failed test names the real file, so nobody opens the copy."""
    import unittest.result as result
    kind = result.TestResult
    if getattr(kind, '_shared_files', False):
        return
    inner, shown = kind._exc_info_to_string, sys.excepthook
    kind._shared_files = True
    kind._exc_info_to_string = lambda self, *a: real(inner(self, *a))

    def hook(*error):
        if sys.excepthook is not hook or shown is not sys.__excepthook__:
            return shown(*error)
        import traceback
        sys.stderr.write(real(''.join(traceback.format_exception(*error))))
    sys.excepthook = hook


if __name__ == '__main__':
    for asked in sys.argv[1:]:
        print(find(asked))
    if not sys.argv[1:]:
        print(boot())
