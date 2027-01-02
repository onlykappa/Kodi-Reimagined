"""Does a Windows test copy really hold a version? Compares every shared program file and the addon.xml of our three add-ons, in seconds. Reads only.

  python scripts/check_test_copy.py C:/Kodi-Test/my-copy 8c40942b

Exit 0: the copy is that version. Exit 1: the names of the files that are old or missing; what was tested on that copy does not count."""
import io
from pathlib import Path
import subprocess
import sys
import tarfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import shared_files
import windows_addon_xml

BASE = 'migration/bundled-bootstrap/'
ADDON = 'addons/service.kodi.ios.bootstrap'
WINDOWS_OWN = {'resources/lib/app_state.py', 'resources/lib/native_open.py', 'resources/lib/library_page.py'}      # Windows lays its own over these or writes its sizes into them


def plain(data):
    return data.replace(b'\r\n', b'\n')


def compare(copy, version, root=shared_files.ROOT):
    """(how many are the same, the old ones, the missing ones)"""
    addons, copy = Path(copy) / 'addons', Path(copy) / ADDON
    packed = subprocess.run(['git', 'archive', version, BASE], cwd=str(root), capture_output=True, check=True).stdout
    same, old, missing = 0, [], []
    with tarfile.open(fileobj=io.BytesIO(packed)) as files:
        for member in files:
            if not member.isfile() or not member.name.endswith('.py'):
                continue
            name = shared_files.place(member.name[len(BASE):])
            there = copy / name
            if not there.is_file():
                missing.append(name)
            elif plain(there.read_bytes()) == plain(files.extractfile(member).read()):
                same += 1
            elif name not in WINDOWS_OWN:
                old.append(name)
    for addon, path in windows_addon_xml.SOURCES.items():
        source, there = subprocess.run(['git', 'show', '%s:%s' % (version, path)], cwd=str(root), capture_output=True), addons / addon / 'addon.xml'
        if source.returncode:
            continue
        name = addon + '/addon.xml'
        if not there.is_file():
            missing.append(name)
            continue
        try:
            ours = windows_addon_xml.wanted(addon, source.stdout, there.read_bytes()) == there.read_bytes()
        except ValueError:
            ours = False
        if ours:
            same += 1
        else:
            old.append(name)
    return same, old, missing


if __name__ == '__main__':
    same, old, missing = compare(*sys.argv[1:3])
    print('%d files are %s' % (same, sys.argv[2]))
    for word, names in (('OLD', old), ('MISSING', missing)):
        for name in names:
            print('%s: %s' % (word, name))
    sys.exit(1 if old or missing or not same else 0)
