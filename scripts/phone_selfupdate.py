"""What the iPhone app needs so TMDb Helper can update itself (migration/bundled-bootstrap/resources/lib/phone_addon_updates.py): the PC's two rule files, and for each of the
three add-ons our changes written down against the archive its maker published (pinned in jurial-sources.json). A change that cannot be written down, or a list that does not
give our own files back, stops the build, as on Windows (windows_fixpacks.py)."""
import hashlib
import json
import shutil
from pathlib import Path

import windows_fixpacks

ROOT = Path(__file__).resolve().parents[1]
SOURCES = ROOT / 'migration/import-inputs/jurial-sources.json'
IDS = ('plugin.video.themoviedb.helper', 'script.module.jurialmunkey', 'script.module.tmdbhelper.sync.trakt')
RULES = ('addon_selfupdate.py', 'addon_fixpack.py',
         'addon_browse.py', 'addon_meta.py')      # the pages inside an outside add-on (phone_addon_pages.py) go by the PC's rules too


def maker(spec, get):
    data = get(spec['url'])
    if len(data) != spec['bytes'] or hashlib.sha1(b'blob %d\0' % len(data) + data).hexdigest() != spec['git_blob_sha']:
        raise ValueError('The maker archive of %s is not the pinned one' % spec['id'])
    return data


def write(addonroot, bootstrap, get=None, sources=None):
    """-> the ids written; nothing where the app does not carry TMDb Helper (a test's stand-in)."""
    addonroot, lib = Path(addonroot), Path(bootstrap) / 'resources/lib'
    if not (addonroot / IDS[0] / 'addon.xml').is_file():
        return []
    if get is None:
        from fetch_elementum_inputs import fetch as get
    sources = {s['id']: s for s in (sources or json.loads(SOURCES.read_text(encoding='utf-8')))}
    lib.mkdir(parents=True, exist_ok=True)
    for name in RULES:
        shutil.copy2(windows_fixpacks.BOOT / name, lib / name)
    update, pack = windows_fixpacks.module('addon_selfupdate'), windows_fixpacks.module('addon_fixpack')
    target = lib / 'fixpacks'
    target.mkdir(exist_ok=True)
    for ident in IDS:
        before = update.unzip(maker(sources[ident], get), ident, sources[ident]['version'])
        after = windows_fixpacks.ours(addonroot / ident)
        try:
            made = pack.make(before, after)
            again = pack.fit(made, before)
        except pack.Unfit as error:
            raise ValueError('%s: our changes cannot be written down: %s' % (ident, error))
        if not windows_fixpacks.same(again, pack._own_version(after)):      # fit() also lets the add-on read its version without our mark
            raise ValueError('%s: the list of our changes does not give our own files back' % ident)
        (target / (ident + '.json')).write_text(json.dumps(made, ensure_ascii=False, sort_keys=True), encoding='utf-8')
    return list(IDS)
