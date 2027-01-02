"""Every change we make to somebody else's add-on, in one list, and a try-on for a new version.

    python scripts/addon_fixes.py NEW.zip [MORE.zip ...]

unpacks the text files of the archives into a temporary folder, puts each of our fixes in and says which fit. Nothing of the add-on is run and nothing in the
project changes. A fix that depends on two add-ons (the Helper and its library) needs both archives. "Fits" means the places we change are still there, once; it
does not prove the new version works. The builds put the same functions in; what goes into which device stands in addon_repairs.py.
"""
import argparse
import sys
import tempfile
import zipfile
from pathlib import Path, PurePosixPath

sys.path.insert(0, str(Path(__file__).resolve().parent))
import addon_own_paths as paths
import addon_repairs as repairs
import build_customized_ipa as ipa
import build_import_review as review
import windows_payload as payload

HELPER, ELEMENTUM = 'plugin.video.themoviedb.helper', 'plugin.video.elementum'


def patch_helper(addons):
    """The changes the build makes while it unpacks TMDb Helper (build_import_review), here on files already unpacked."""
    folder = Path(addons) / HELPER
    files = {p.relative_to(addons).as_posix(): p.read_bytes() for p in folder.rglob('*') if p.is_file()}
    before = dict(files)
    review.patch_helper(files, HELPER)
    for name, data in files.items():
        if data != before.get(name):
            (Path(addons) / name).write_bytes(data)


# (function, the add-ons it changes, what it is for)
FIXES = (
    (ipa.patch_drive, ('script.module.clouddrive.common',), 'Google sign-in page, safe connections, time limits'),
    (ipa.patch_trakt, ('script.trakt',), "Trakt's sign-in as the app's own page"),
    (patch_helper, (HELPER,), 'downloaded copy first, no waits, watch choice'),
    (payload.add_showcache, (HELPER,), 'show pages from a saved listing'),
    *((r.function, r.addons, r.why) for r in repairs.REPAIRS),      # the ones every device needs
    (ipa.patch_burst, ('script.elementum.burst',), 'title check and searching card'),
    (payload.patch_file_pick, (ELEMENTUM,), "the app answers Elementum's questions"),
    (payload.patch_engine_hold, (ELEMENTUM,), 'engine off until P2P is on'),
) + tuple((fix, (ident,), 'finds its own files as a built-in add-on') for fix, ident in paths.ALL if fix.__name__ not in repairs.OWN_PATHS)
TEXT = ('.py', '.xml', '.po', '.txt', '.json')


def unpack(archive, folder):
    """The add-on's id. Only its text files, and only inside `folder`."""
    with zipfile.ZipFile(archive) as z:
        names = [n for n in z.namelist() if not n.endswith('/')]
        top = {PurePosixPath(n).parts[0] for n in names}
        if len(top) != 1 or any('..' in PurePosixPath(n).parts or '\\' in n or ':' in n or n.startswith('/') for n in names):
            raise ValueError('Not one plain add-on: %s' % Path(archive).name)
        for name in names:
            if name.endswith(TEXT):
                target = Path(folder) / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(z.read(name))
    return top.pop()


def try_on(archives, fixes=FIXES):
    """[(name of the fix, 'fits' | 'needs <add-on>' | why not)] for every fix that changes one of these add-ons."""
    found = []
    with tempfile.TemporaryDirectory() as folder:
        here = {unpack(a, folder) for a in archives}
        for fix, wants, _ in fixes:
            if not here & set(wants):
                continue
            missing = [w for w in wants if w not in here]
            if missing:
                found.append((fix.__name__, 'needs ' + ', '.join(missing)))
                continue
            try:
                fix(Path(folder))
                found.append((fix.__name__, 'fits'))
            except Exception as error:      # any refusal is an answer: a fix never guesses
                found.append((fix.__name__, 'DOES NOT FIT: %s' % (str(error) or type(error).__name__)))
    return found


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('archives', nargs='+', type=Path)
    why = {fix.__name__: text for fix, _, text in FIXES}
    answers = try_on(parser.parse_args(argv).archives)
    for name, answer in answers:
        print('%-26s %-46s %s' % (name, why[name], answer))
    if not answers:
        print('We change nothing in these add-ons.')
    return 0 if all(answer == 'fits' for _, answer in answers) else 1


if __name__ == '__main__':
    sys.exit(main())
