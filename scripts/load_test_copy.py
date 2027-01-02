"""Make a Windows test copy that holds one commit's code, from a test copy that holds another's. No build, no packing, and Kodi is not started.

  python scripts/load_test_copy.py --source C:/.../chat15 --holds e85697ef --dest C:/.../live15 --commit HEAD

The source copy is only read. The destination must not exist yet; with --update instead of --source, the destination is a copy made before, which holds
`--holds`, and it is brought up in place (its profile is left alone; close that copy's Kodi first). Add-on files are matched to repository files by their content at `--holds`; each gets the
content it has at `--commit`, new files of the same folders come in, files that are gone at `--commit` go, the pages the build writes into the skin are
written again where their module changed (Home and the Live page always, with every step the build has for them), the package's own file list (windows-manifest.json) is brought up to date, and the copy's own start check is
run outside Kodi. Not done: what only the build puts together (the Chrome reader's files). Sir's own Kodi (a folder named U13) is refused."""
import argparse
import collections
import contextlib
import hashlib
import importlib
import importlib.util
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import shared_files
import windows_addon_xml

OWN = ('u13',)      # folders that are Sir's own Kodi: never read, never written


def refused(path):
    return any(part.lower() in OWN for part in Path(path).resolve().parts)


def git(repo, *args):
    return subprocess.run(['git', '-C', str(repo), '-c', 'core.quotepath=false'] + list(args), capture_output=True, check=True).stdout


def in_app(path):
    """A shared file goes by its place in the app: the source is sorted by subject, and a move is no change (shared_files.py)."""
    start = shared_files.OLD + '/'
    return start + shared_files.place(path[len(start):]) if path.startswith(start) else path


def tree(repo, rev):
    out = git(repo, 'ls-tree', '-r', rev).decode('utf-8')
    return {in_app(line.split('\t', 1)[1]): line.split()[2] for line in out.splitlines() if line}


def blob_id(data):
    return hashlib.sha1(b'blob %d\0' % len(data) + data).hexdigest()


def plan(addons, old, new):
    """-> ({copy file: repo path at the new commit}, [copy files to remove]). `old`, `new`: {repo path: blob} at the two commits."""
    by_blob = collections.defaultdict(list)
    for path, sha in old.items():
        if not path.startswith('scripts/'):
            by_blob[sha].append(path)
    write, gone, folders = {}, [], collections.defaultdict(collections.Counter)
    for file in addons.rglob('*'):
        if not file.is_file() or '__pycache__' in file.parts:
            continue
        data = file.read_bytes()
        paths = by_blob.get(blob_id(data)) or by_blob.get(blob_id(data.replace(b'\r\n', b'\n'))) or []
        paths = [p for p in paths if p.rsplit('/', 1)[-1] == file.name]
        if not paths:
            continue
        # the same content in two places of the repository: the one whose folders agree with the copy's longest
        here = file.relative_to(addons).parts
        path = max(paths, key=lambda p: sum(1 for a, b in zip(reversed(p.split('/')), reversed(here)) if a == b))
        folders[path.rsplit('/', 1)[0]][file.parent] += 1
        if path not in new:
            gone.append(file)
        elif new[path] != old[path]:
            write[file] = path
    for path in new:                  # new files of a folder the copy holds
        if path in old or path.startswith('scripts/') or '/' not in path:
            continue
        folder, name = path.rsplit('/', 1)
        for target, count in folders.get(folder, {}).items():
            if count >= 2 or len(folders[folder]) == 1:
                write.setdefault(target / name, path)
    return write, gone


REPLACED = {'resources/lib/app_state.py': 'migration/windows/app_state.py', 'resources/lib/native_open.py': 'migration/windows/native_open.py'}      # the build puts another file there
OURS = {shared_files.OLD + '/': 'service.kodi.ios.bootstrap', 'migration/windows/service.kodi.windows.bootstrap/': 'service.kodi.windows.bootstrap',
        'migration/import-overlays/plugin.video.kodi.ios.watch/': 'plugin.video.kodi.ios.watch'}      # source folder: our add-on in the copy
NUMBERED = 'addon.xml'      # the build writes it: the source's text as the build changes it, with the copy's own version number (windows_addon_xml.py)
MARK = '# Windows desktop (ui/'      # ends a line the build changed in a shared file (library_page.py); the copy's own line stays


def with_build_lines(source, held):
    """`source` (bytes) with the lines the build had changed in the copy's file `held`."""
    lines = source.decode('utf-8').replace('\r\n', '\n').split('\n')
    for line in held.decode('utf-8').replace('\r\n', '\n').split('\n'):
        if MARK in line:
            name = line.split('=')[0]
            lines = [line if l.startswith(name + '=') else l for l in lines]
    return '\n'.join(lines).encode('utf-8')


def compare(addons, old, new, read):
    """After loading: every file of our three add-ons against the copy; read(blob) -> its content. -> ({copy file: what it should hold}, [names that need a real build]).
    A copy built between two commits holds files plan() cannot match; they stayed old without a word (2026-12-30: simkl_api, hosted_sources, library_page and four more)."""
    differ, build = {}, []
    for path, sha in new.items():
        start = next((s for s in OURS if path.startswith(s)), None)
        if start is None:
            continue
        place = path[len(start):]
        file = addons / OURS[start] / place
        if place == NUMBERED:
            try:
                held = file.read_bytes()
                wanted = windows_addon_xml.wanted(OURS[start], read(sha), held)
                if wanted != held:
                    differ[file] = wanted
            except (OSError, ValueError):      # none in the copy, so no version number either, or one that is no XML
                build.append('%s/%s' % (OURS[start], place))
            continue
        sha = new.get(REPLACED.get(place), sha)
        held = file.read_bytes() if file.is_file() else None
        if held is not None and sha in (blob_id(held), blob_id(held.replace(b'\r\n', b'\n'))):
            continue
        wanted = read(sha)
        if held is not None and MARK.encode() in held:
            wanted = with_build_lines(wanted, held)
            if wanted == held.replace(b'\r\n', b'\n'):
                continue
        differ[file] = wanted
    return differ, build


def _show_text(module, skin):      # show.py patches MyVideoNav once; on a copy that has the page, only its include file can be written again
    (skin / '1080i/Includes_WindowsShow.xml').write_text(module.variables(), encoding='utf-8')
    page, source = skin / '1080i/MyVideoNav.xml', getattr(module, 'CHIP_SOURCE', '')
    old = '<content target="videos">$INFO[Container.FolderPath]</content>'      # and the address of its season chips (2026-12-31: a change timed twice on a copy that never got it)
    if source and page.is_file():
        text = page.read_text(encoding='utf-8')
        if text.count(old) == 1:
            page.write_text(text.replace(old, '<content target="videos">$VAR[%s]</content>' % source), encoding='utf-8')


def _reimagined_rows(module, skin):      # the rows of Settings > Reimagined settings stand in a shared list; Settings.xml itself has parts of later build steps and stays
    (skin / '1080i' / module.TOOLS_FILE).write_text(module.reimagined_xml(), encoding='utf-8')


AGAIN = {'show': _show_text}
ROWS = {'reimagined_settings.py': ('settings', _reimagined_rows)}      # a shared list that changed -> the page that draws it (a new row in Help was in no copy, 2026-12-30)
# Pages that many steps of the build draw on: such a page is built anew from its first step, with every step that touches it, in the build's order (windows_apply_ui.py). One step
# alone left Home without its bell and its way to it, and could not write the Live page at all (2026-12-31). -> {page: ((module, function), ...)}
CHAINS = {
    'Home.xml': (('home', 'install'), ('wheel', 'install'), ('header', 'install'), ('screenshape', 'fill_height'), ('dpad', 'install'), ('dpad', 'install_focus'), ('capsule', 'install'),
                 ('scrollbars', 'install'), ('tapcircle', 'install'), ('tvpill', 'install'), ('screenshape', 'fill_height'), ('reimagined_wordsui', 'translate_skin')),
    'IOSLive.xml': (('headers', 'install'), ('wide', 'install'), ('wide', 'install_bars'), ('livetabs', 'install'), ('liveshell', 'install'), ('wheel', 'install'),
                    ('screenshape', 'fill_height'), ('screenshape', 'fill_pages'), ('dpad', 'install'), ('dpad', 'install_focus'), ('focusring', 'install'), ('capsule', 'install'),
                    ('scrollbars', 'install'), ('tapcircle', 'install'), ('tvpill', 'install'), ('screenshape', 'fill_height'), ('reimagined_wordsui', 'translate_skin'))}
CHAINED = {'header': 'Home.xml', 'livetabs': 'IOSLive.xml', 'liveshell': 'IOSLive.xml'}      # steps that write nothing but their one page (and its pictures)
LAST = ('tvpill', 'focusring', 'tapcircle')      # the build's last steps on finished pages; each leaves a page that has its part alone


def _first_live(skin, room):
    """The Live page as the shared builder draws it, in its Windows column, and the neighbours the wide step looks at."""
    import shared_files as theirs
    sys.path.insert(0, str(theirs.LIB))
    column, live_page, portrait = (importlib.import_module(n) for n in ('column', 'live_page', 'portrait'))
    page = next(data for name, data in live_page.files(portrait).items() if name.endswith('IOSLive.xml')).decode('utf-8')
    (room / 'portrait/IOSLive.xml').write_text(page, encoding='utf-8')
    (room / '1080i/IOSLive.xml').write_text(column.wrap(page, **(column.PAGES.get('IOSLive.xml') or {})), encoding='utf-8')
    for file in (skin / 'portrait').glob('IOS[SF]*.xml'):
        (room / '1080i' / file.name).write_text(column.wrap(file.read_text(encoding='utf-8')), encoding='utf-8')


def _shared_home(skin, room):
    """The phone's Home as the shared list of rows of this version draws it: the PC's Home takes its rows from that page. The copy's own is the package's, with the rows of its day
    (2026-12-31: two rows left the list and stayed in every copy)."""
    import shared_files as theirs
    if not hasattr(theirs, 'LIB'):
        return
    sys.path.insert(0, str(theirs.LIB))
    portrait = importlib.import_module('portrait')
    rows, original = Path(theirs.__file__).resolve().parents[1] / 'migration/ios/userdata/addon_data/script.skinvariables', skin / 'windows-original-Home.xml'
    if not rows.is_dir() or not original.is_file():
        return
    with tempfile.TemporaryDirectory() as folder:
        plain, profile = Path(folder) / 'skin', Path(folder) / 'profile'
        (plain / '1080i').mkdir(parents=True)
        shutil.copyfile(original, plain / '1080i/Home.xml')
        shutil.copytree(rows, profile / 'addon_data/script.skinvariables')
        page = portrait.hub_files(plain, profile, {})['Home.xml'].decode('utf-8')
    group = re.compile(r'<control type="group" id="3900">')
    held = (room / 'portrait/Home.xml').read_text(encoding='utf-8')
    (room / 'portrait/Home.xml').write_text(_swapped(held, page, group), encoding='utf-8')


def _swapped(held, page, start):
    """`held` with the one group that begins with `start` taken from `page`."""
    def part(text):
        begin, deep = start.search(text).start(), 0
        for tag in re.compile(r'<control\b[^>]*?(/?)>|</control>').finditer(text, begin):
            deep += -1 if tag[0] == '</control>' else 0 if tag[1] else 1
            if deep == 0:
                return begin, tag.end()
        raise ValueError('a group without an end')
    a, b = part(held)
    c, d = part(page)
    return held[:a] + page[c:d] + held[b:]


def _first_home(skin, room):
    _shared_home(skin, room)
    for file in (skin / '1080i').glob('*.xml'):
        if file.name in ('Home.xml', 'Font.xml', 'Pointer.xml') or file.name.startswith(('Includes', 'Variables', 'script-')):
            shutil.copyfile(file, room / '1080i' / file.name)


FIRST = {'Home.xml': _first_home, 'IOSLive.xml': _first_live}


def rebuilt(skin, page):
    """The finished `page` and the pictures its steps drew, built in a room of its own: nothing in the copy changes here. -> ({file under the skin: bytes})."""
    with tempfile.TemporaryDirectory() as folder:
        room = Path(folder) / 'skin'
        (room / '1080i').mkdir(parents=True)
        (room / 'portrait').mkdir()
        for part in ('portrait/Home.xml', 'addon.xml'):
            if (skin / part).is_file():
                shutil.copyfile(skin / part, room / part)
        if (skin / 'extras/portrait').is_dir():
            shutil.copytree(skin / 'extras/portrait', room / 'extras/portrait')
        FIRST[page](skin, room)
        for name, step in CHAINS[page]:
            with contextlib.redirect_stdout(io.StringIO()):
                getattr(importlib.import_module(name), step)(room)
            if (name, step) == ('wide', 'install_bars'):      # only that step looks at the neighbours; the keyboard step would work through them all
                for file in (room / '1080i').glob('IOS*.xml'):
                    if file.name != page:
                        file.unlink()
        out = {'1080i/' + page: (room / '1080i' / page).read_bytes()}
        for file in (room / 'extras').rglob('*') if (room / 'extras').is_dir() else ():
            place = file.relative_to(room).as_posix()
            if file.is_file() and not ((skin / place).is_file() and (skin / place).read_bytes() == file.read_bytes()):
                out[place] = file.read_bytes()
        return out


# The build's closing steps on every page of ours, in its order. A page written again came without them: no white ring on the power menu, the sign-ins and 60 more pages of every
# test copy (2026-12-31); and the keyboard step run on a finished page drops the TV pill's mark, so the page got a second pill.
CLOSING = (('dpad', 'install'), ('dpad', 'install_focus'), ('focusring', 'install'), ('capsule', 'install'), ('scrollbars', 'install'), ('tapcircle', 'install'), ('tvpill', 'install'))
PILL_MARK = '<!-- kodi-windows-tv-pill -->'
PILL = re.compile('(?:%s)?' % re.escape(PILL_MARK) + r'<control type="group">\s*<visible>!String\.IsEmpty\(Window\(Home\)\.Property\(kw\.tv\.state\)\)</visible>\s*<right>48</right>')


def without_pill(text, keep=0):
    """The page without its TV pill(s), also one that lost its mark: the closing steps put one in again. `keep`: how many of the last ones stay."""
    for found in reversed(list(PILL.finditer(text))[:-keep or None]):
        deep = 0
        for tag in re.compile(r'<control\b[^>]*?(/?)>|</control>').finditer(text, found.start()):
            deep += -1 if tag[0] == '</control>' else 0 if tag[1] else 1
            if deep == 0:
                text = text[:found.start()] + text[tag.end():]
                break
        else:
            raise ValueError('a TV pill without an end')
    return text


def closed(skin):
    """Our pages as the closing steps leave them, made in a room of their own. -> {file under the skin: bytes} for what is really different, not only written differently."""
    import xml.etree.ElementTree as ET
    with tempfile.TemporaryDirectory() as folder:
        room, before = Path(folder) / 'skin', {}
        (room / '1080i').mkdir(parents=True)
        for file in (skin / '1080i').glob('IOS*.xml'):
            before[file.name] = file.read_bytes().decode('utf-8')
            (room / '1080i' / file.name).write_bytes(without_pill(before[file.name]).encode('utf-8'))
        if (skin / 'extras/portrait').is_dir():
            shutil.copytree(skin / 'extras/portrait', room / 'extras/portrait')
        else:
            (room / 'extras/portrait').mkdir(parents=True)
        for name, step in CLOSING:
            with contextlib.redirect_stdout(io.StringIO()):
                getattr(importlib.import_module(name), step)(room)
        out = {}
        for file in (room / '1080i').glob('IOS*.xml'):
            now = file.read_bytes().decode('utf-8')
            was = before.get(file.name)
            if was is None or (was != now and (len(PILL.findall(was)) != 1 or PILL_MARK not in was or ET.canonicalize(was, strip_text=True) != ET.canonicalize(now, strip_text=True))):
                out['1080i/' + file.name] = now.encode('utf-8')
        for file in (skin / '1080i').glob('*.xml'):      # Kodi's own pages keep what they have, but never two pills
            text = file.read_bytes().decode('utf-8') if file.name not in before else ''
            if len(PILL.findall(text)) > 1:
                out['1080i/' + file.name] = without_pill(text, 1).encode('utf-8')
        for file in (room / 'extras/portrait').glob('*.png'):
            place = 'extras/portrait/' + file.name
            if not (skin / place).is_file() or (skin / place).read_bytes() != file.read_bytes():
                out[place] = file.read_bytes()
        return out


class Spoils(Exception):
    """A step that changes a finished page more each time it runs."""


def written_again(install, skin):
    """Run a build step on the copy's finished pages, and once more: the second run must change nothing. Else, or when the step stops, every page is as before and the error goes on.
    The film grid shrank its posters with every load, and nobody was told (2026-12-31); the steps wide and liveedit would do the like."""
    pages = skin / '1080i'
    read = lambda: {f: f.read_bytes() for f in pages.glob('*.xml')}
    held = read()
    try:
        install(skin)
        once = read()
        install(skin)
        twice = read()
        grown = sorted(f.name for f in twice if twice[f] != once.get(f))
        if grown:
            raise Spoils(', '.join(grown[:3]))
    except Exception:
        for file in pages.glob('*.xml'):
            if file not in held:
                file.unlink()
        for file, data in held.items():
            if not file.is_file() or file.read_bytes() != data:
                file.write_bytes(data)
        raise


def screens(repo, home, commit, old, new):
    """The pages the build writes into the skin (migration/windows/ui, install(skin)) whose module changed are written again, with the commit's own code.
    A page that cannot be written a second time gets its AGAIN step; without one it is named in `failed`. -> (module names, skin files that changed, failed)."""
    changed = sorted(p.rsplit('/', 1)[-1][:-3] for p in new if p.startswith('migration/windows/ui/') and p.endswith('.py') and old.get(p) != new[p])
    skin = home / 'addons/skin.arctic.fuse.3'
    if not skin.is_dir():
        return [], [], []
    before = {f: f.stat().st_mtime_ns for f in skin.rglob('*') if f.is_file()}
    done, failed = [], []
    sys.dont_write_bytecode = True
    with tempfile.TemporaryDirectory() as folder:
        with tarfile.open(fileobj=io.BytesIO(git(repo, 'archive', commit, 'migration', *[p for p in new if p == 'scripts/shared_files.py']))) as packed:
            packed.extractall(folder, filter='data')
        path, ours = sys.path[:], sys.modules.pop('shared_files')      # the pages take the commit's own helper, not this checkout's
        loaded = set(sys.modules)
        sys.path[:0] = [str(Path(folder) / 'migration/windows/ui'), str(Path(folder) / 'scripts')]
        try:
            built, closing = {}, all('migration/windows/ui/%s.py' % name in new for name, _ in CLOSING)
            for page, steps in CHAINS.items():      # always, not only when a step changed: a copy that an earlier loader left unfinished is made whole
                if not (skin / '1080i' / page).is_file() or any('migration/windows/ui/%s.py' % name not in new for name, _ in steps):
                    continue
                try:
                    built[page] = rebuilt(skin, page)
                except Exception as error:      # noqa: BLE001
                    failed.append('%s (%s: %s)' % (page, type(error).__name__, error))
            for name in changed:
                if CHAINED.get(name) in built or (closing and name in {n for n, _ in CLOSING}):
                    continue
                module = importlib.import_module(name)
                if not hasattr(module, 'install'):
                    continue
                try:
                    written_again(module.install, skin)
                    done.append(name)
                except Spoils as error:
                    failed.append('%s (left out: every run changes its page more: %s)' % (name, error))
                except Exception as error:      # noqa: BLE001
                    if name in AGAIN:
                        AGAIN[name](module, skin)
                        done.append(name + ' (its text only)')
                    else:
                        failed.append('%s (%s)' % (name, type(error).__name__))
            for name, (page, draw) in ROWS.items():
                if page not in done and any(path.rsplit('/', 1)[-1] == name and old.get(path) != sha for path, sha in new.items()):
                    draw(importlib.import_module(page), skin)
                    done.append(page + ' (its rows)')
            for page, files in built.items():      # after home.install above, which writes the bare page
                for place, data in files.items():
                    file = skin / place
                    if not file.is_file() or file.read_bytes().replace(b'\r\n', b'\n') != data.replace(b'\r\n', b'\n'):
                        file.parent.mkdir(parents=True, exist_ok=True)
                        file.write_bytes(data)
                        if place.endswith(page):
                            done.append(page + ' (all its steps)')
            if closing:
                try:
                    late = closed(skin)
                    for place, data in late.items():
                        (skin / place).parent.mkdir(parents=True, exist_ok=True)
                        (skin / place).write_bytes(data)
                    if late:
                        done.append('the closing steps on %d pages' % sum(p.endswith('.xml') for p in late))
                except Exception as error:      # noqa: BLE001
                    failed.append('closing steps (%s: %s)' % (type(error).__name__, error))
            for name in LAST if done else ():
                if 'migration/windows/ui/%s.py' % name in new:
                    importlib.import_module(name).install(skin)
            if 'migration/windows/ui/tabbar.py' in new:      # the hub pages written again brought the phone's bar along the bottom back (tester, 2026-12-31)
                if importlib.import_module('tabbar').install(skin):
                    done.append('tabbar')
            if 'migration/windows/ui/screenshape.py' in new:      # the build's last step on every page: on a 16:10 or 3:2 screen it reaches the foot (a finished page stays as it is)
                shape = importlib.import_module('screenshape')
                shape.fill_height(skin)
                shape.fill_pages(skin)
            if 'migration/windows/ui/reimagined_wordsui.py' in new:      # after everything, as in the build: the pages' own words come from the word lists (they stayed English, 2026-12-30)
                importlib.import_module('reimagined_wordsui').translate_skin(skin)
        finally:
            sys.path[:] = path
            for name in set(sys.modules) - loaded:
                del sys.modules[name]
            sys.modules['shared_files'] = ours
    return done, [f for f in skin.rglob('*') if f.is_file() and before.get(f) != f.stat().st_mtime_ns], failed


def manifest_up_to_date(home, written, gone):
    """The list the build made, brought up to the files laid over it (the app checks every code file against it at each start)."""
    path = home / 'windows-manifest.json'
    data = json.loads(path.read_text(encoding='utf-8'))
    files = data['files']
    listed_at = path.stat().st_mtime      # a file changed since the list was last written is hashed again, also after a run that stopped half way
    written = list(written) + [home / name for name in files if (home / name).is_file() and (home / name).stat().st_mtime > listed_at]
    for file in gone:
        files.pop(file.relative_to(home).as_posix(), None)
    for file in written:
        files[file.relative_to(home).as_posix()] = hashlib.sha256(file.read_bytes()).hexdigest()
    for name in list(files):
        if not (home / name).is_file():
            files.pop(name)
    data['revision'] = hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest()
    path.write_text(json.dumps(data, sort_keys=True), encoding='utf-8')


def own_check(home):
    """The copy's OWN start check (initialize), outside Kodi, with a throwaway profile. -> '' or what failed."""
    boot = home / 'addons/service.kodi.windows.bootstrap'
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(boot))
    try:
        spec = importlib.util.spec_from_file_location('copy_service', boot / 'service.py')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        with tempfile.TemporaryDirectory() as profile:
            module.initialize(home, Path(profile), lambda addon: True, hash_files=True)
        return ''
    except Exception as error:      # noqa: BLE001
        return '%s: %s' % (type(error).__name__, error)
    finally:
        sys.path.remove(str(boot))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, default=Path(__file__).resolve().parent.parent)
    parser.add_argument('--source', type=Path)
    parser.add_argument('--update', action='store_true', help='bring the existing destination up to --commit')
    parser.add_argument('--holds', required=True, help='the commit whose code the source copy holds')
    parser.add_argument('--dest', type=Path, required=True)
    parser.add_argument('--commit', default='HEAD')
    args = parser.parse_args()
    if bool(args.source) == args.update:
        parser.error('give either --source or --update')
    if refused(args.dest) or (args.source and refused(args.source)):
        parser.error("Sir's own Kodi is never touched")
    if args.dest.exists() != args.update:
        parser.error('the destination is missing' if args.update else 'the destination exists already')
    if not ((args.dest if args.update else args.source) / 'windows-manifest.json').is_file():
        parser.error('not a test copy')
    home = args.dest.resolve()
    if not args.update:
        shutil.copytree(args.source, home, ignore=shutil.ignore_patterns('__pycache__', '*.log'))
    old, new = tree(args.repo, args.holds), tree(args.repo, args.commit)
    write, gone = plan(home / 'addons', old, new)
    for file, path in write.items():
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(git(args.repo, 'cat-file', 'blob', new[path]))
    for file in gone:
        os.remove(file)
    read = lambda sha: git(args.repo, 'cat-file', 'blob', sha)
    whole, build = compare(home / 'addons', old, new, read)
    for file, data in whole.items():
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(data)
    pages, skin_files, unwritten = screens(args.repo, home, args.commit, old, new)
    manifest_up_to_date(home, list(write) + list(whole) + skin_files, gone)
    print('written %d, removed %d' % (len(write), len(gone)))
    print('pages written into the skin: %s (%d skin files)' % (', '.join(pages) or 'none', len(skin_files)))
    if whole:
        print('not matched, taken whole from the source: %s' % ', '.join(sorted(f.name for f in whole)))
    differ = sorted(f.name for f in compare(home / 'addons', old, new, read)[0])
    if differ or build:
        print('STOP, do not test this copy. Differs from the source: %s. Needs a real build: %s' % (', '.join(differ) or 'none', ', '.join(build) or 'none'))
        return 1
    failed = own_check(home)
    print('own start check: %s' % (failed or 'passed'))
    shared = [n for n in ('portrait', 'navigation') if {v for q, v in old.items() if q.endswith('/%s.py' % n)} != {v for q, v in new.items() if q.endswith('/%s.py' % n)}]
    if shared:      # only the build runs these over the skin: a look at this copy says nothing about them
        print('OLD in the skin, changed in the code (only a build writes it): %s' % ', '.join(shared))
    if unwritten:
        print('NOT written into the skin: %s' % ', '.join(unwritten))
    return 1 if failed or unwritten else 0


if __name__ == '__main__':
    raise SystemExit(main())
