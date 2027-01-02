"""What one emulator round does (android-rig.yml): which emulators run, and the name under which the finished app's files are kept.

  android_round.py key      a hash of everything the app is made from; the same app is put together once, however many rounds test it"""
import hashlib
import re
import subprocess
import sys

# These change how the app is tested or packed, not its files.
APART = re.compile(r'\.github/|docs/(?!iphone-import\.md)|reports/|scripts/test_|scripts/android_(?:rig|package|round|slow)\.py$|scripts/android_clips\.sh$|migration/android/(?:kodi|probe|private-build)/')
LINE = re.compile(r'^Emulators:(.*)$', re.M)


def chosen(jobs, only='', message=''):
    """The jobs asked for by hand, or by a line "Emulators: name, name" in the pushed commit's message. Neither: none. "all" must be said."""
    asked = only or ','.join(LINE.findall(message or ''))
    names = [name.strip() for name in asked.split(',') if name.strip()]
    if names == ['all']:
        return [job for job in jobs if job.get('command') != 'film']      # its taps are in the play jobs too
    unknown = sorted(set(names) - {job['name'] for job in jobs})
    if unknown:
        raise SystemExit('No such emulator: %s. There are: %s' % (', '.join(unknown), ', '.join(job['name'] for job in jobs)))
    return [job for job in jobs if job['name'] in names]


def key(listing):
    """listing: the lines of `git ls-tree -r HEAD`."""
    kept = [line for line in listing.splitlines() if not APART.match(line.split('\t', 1)[1])]
    return hashlib.sha256('\n'.join(sorted(kept)).encode()).hexdigest()[:16]


if __name__ == '__main__' and sys.argv[1:] == ['key']:
    print(key(subprocess.run(['git', 'ls-tree', '-r', 'HEAD'], check=True, capture_output=True, text=True, encoding='utf-8').stdout))
