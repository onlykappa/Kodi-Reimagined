"""Our changes to the add-ons that update themselves, written into the package (service.kodi.windows.bootstrap/fixpacks/<id>.json, read by addon_selfupdate.py).

save()   while the payload is built: the archive exactly as its maker published it, next to the payload.
write()  when the package is put together, after everything was changed: maker's archive against our finished files. A change that cannot be written down stops the build,
         and so does a pack that does not give our own files back when it is put into the version it was made from."""
import importlib.util
import json
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BOOT = ROOT / 'migration/windows/service.kodi.windows.bootstrap'
MAKERS = ('makers', 'provider-inputs')


def module(name):
    if str(BOOT) not in sys.path:
        sys.path.insert(0, str(BOOT))
    spec = importlib.util.spec_from_file_location(name, str(BOOT / (name + '.py')))
    found = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(found)
    return found


def save(output, ident, data):
    if ident in module('addon_selfupdate').IDS:
        folder = Path(output) / 'makers'
        folder.mkdir(exist_ok=True)
        (folder / (ident + '.zip')).write_bytes(data)


def ours(folder):
    return {p.relative_to(folder).as_posix(): p.read_bytes() for p in Path(folder).rglob('*') if p.is_file() and '__pycache__' not in p.parts and p.suffix not in ('.pyc', '.pyo')}


def same(a, b):
    """The same add-on: byte for byte, or the same lines."""
    pack = module('addon_fixpack')
    return set(a) == set(b) and all(a[p] == b[p] or pack.lines(a[p]) is not None and pack.lines(a[p]) == pack.lines(b[p]) for p in a if p != 'addon.xml')


def write(addons, source, target):
    """-> the ids written."""
    update, pack = module('addon_selfupdate'), module('addon_fixpack')
    archives = {p.stem: p for name in MAKERS for p in (Path(source) / name).glob('*.zip') if p.stem in update.IDS}
    done = []
    if not archives:
        return done                                                    # a test's stand-in package
    missing = [i for i in update.IDS if i not in archives or not (Path(addons) / i / 'addon.xml').is_file()]
    if missing:
        raise ValueError('These update themselves but are not in the package: ' + ', '.join(missing))
    Path(target).mkdir(parents=True, exist_ok=True)
    for ident in update.IDS:
        with zipfile.ZipFile(archives[ident]) as z:
            theirs = next(n for n in z.namelist() if n.count('/') == 1 and n.endswith('/addon.xml'))
            version = update.ET.fromstring(z.read(theirs)).get('version')
        before = update.unzip(archives[ident].read_bytes(), ident, version)
        after = ours(Path(addons) / ident)
        try:
            made = pack.make(before, after)
            again = pack.fit(made, before)
        except pack.Unfit as error:
            raise ValueError('%s: our changes cannot be written down: %s' % (ident, error))
        if not same(again, after):
            raise ValueError('%s: the list of our changes does not give our own files back' % ident)
        (Path(target) / (ident + '.json')).write_text(json.dumps(made, ensure_ascii=False, sort_keys=True), encoding='utf-8')
        done.append(ident)
    return done
