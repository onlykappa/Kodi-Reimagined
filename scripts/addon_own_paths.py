"""Built-in add-ons find their own files (Version 1.4; Sir, 2026-12-27: Prism's "Manage provider packages" did nothing).

A built-in add-on lives in the program's own add-ons folder; one that has updated itself lives in Kodi's (special://home/addons). Several add-ons build the path to themselves from
the second, so as built-in ones their windows, pictures, lists and packages were not found. Each such place now asks Kodi where the add-on is, which is right in both.

The build runs run() and then check(), which stops it when any packed add-on still reaches for itself under special://home/addons (a new version with a new place)."""
import re
from pathlib import Path

PRISM, POV = 'plugin.video.prism', 'plugin.video.pov'
HELPER, YOUTUBE = 'plugin.video.themoviedb.helper', 'plugin.video.youtube'


def own(ident):
    """Python source for "the folder of this add-on", without a slash at the end. `ident` is source too: a quoted id or a name in the file."""
    return "__import__('xbmcaddon').Addon(%s).getAddonInfo('path').rstrip('\\\\/')" % ident


def inside(ident, rest):
    return "%s + '%s'" % (own("'%s'" % ident), rest)


# add-on: (file, what its maker wrote, what stands there instead). Every place has to be there exactly once.
CHANGES = {
    PRISM: (
        ('resources/lib/modules/globals.py', 'self.ADDONS_PATH = tools.translate_path(os.path.join("special://home/", "addons/"))',
         'self.ADDONS_PATH = os.path.join(os.path.dirname(self.ADDON.getAddonInfo("path").rstrip("\\\\/")), "")'),
        ('resources/lib/modules/globals.py', 'self.ADDON_PATH = tools.translate_path(os.path.join("special://home/", f"addons/{self.ADDON_ID.lower()}"))',
         'self.ADDON_PATH = self.ADDON.getAddonInfo("path").rstrip("\\\\/")'),
        # its menu add-on holds icons and a database; switched off, Kodi does not answer for it: then the folder beside Prism's own
        ('resources/lib/modules/globals.py',
         'self.CONTEXT_ADDON_PATH = tools.translate_path(\n            os.path.join("special://home/addons/", self.CONTEXT_ADDON_ID)\n        )',
         'try:\n            context_path = xbmcaddon.Addon(self.CONTEXT_ADDON_ID).getAddonInfo("path")\n        except RuntimeError:\n'
         '            context_path = os.path.join(os.path.dirname(self.ADDON_PATH), self.CONTEXT_ADDON_ID)\n        self.CONTEXT_ADDON_PATH = context_path.rstrip("\\\\/")'),
    ),
    POV: (
        ('lib/pov/modules/control.py', "'special://home/addons/plugin.video.pov/lib/pov/'", inside(POV, '/lib/pov/')),
        ('resources/lib/indexers/pov_api.py', "files_path = 'special://home/addons/plugin.video.pov/lib/pov/'", 'files_path = ' + inside(POV, '/lib/pov/')),
        ('resources/lib/indexers/pov_api.py', "'special://home/addons/plugin.video.pov/lib/')", inside(POV, '/lib/') + ')'),
        ('resources/lib/menus/navigator.py', "'special://home/addons/%s/changelog.txt' % pov_istr", own('pov_istr') + " + '/changelog.txt'"),
        ('resources/lib/modules/entry.py', "'special://home/addons/%s/addon.xml' % kodi_utils.get_addoninfo('id')", inside(POV, '/addon.xml')),
        ('resources/lib/modules/entry.py', "'special://home/addons/%s/resources/unwanted.json' % kodi_utils.get_addoninfo('id')", inside(POV, '/resources/unwanted.json')),
        ('resources/lib/modules/kodi_utils.py', "'special://home/addons/plugin.video.pov/resources/lib/debrids/'", inside(POV, '/resources/lib/debrids/')),
        ('resources/lib/modules/kodi_utils.py', "'special://home/addons/plugin.video.pov/resources/skins/Default/media/'", inside(POV, '/resources/skins/Default/media/')),
        ('resources/lib/modules/kodi_utils.py', "'special://home/addons/plugin.video.pov/resources/settings.xml'", inside(POV, '/resources/settings.xml')),
        ('resources/lib/modules/kodi_utils.py', "'special://home/addons/%s/resources/settings.xml' % addon_ids", own('addon_ids') + " + '/resources/settings.xml'"),
        ('resources/lib/modules/kodi_utils.py', "'special://home/addons/plugin.video.pov/addon.xml'", inside(POV, '/addon.xml')),
        ('resources/lib/modules/meta_lists.py', "path = 'special://home/addons/%s/resources/networks.json'", "path = " + inside(POV, '/resources/networks.json')),
        ('resources/lib/modules/meta_lists.py', "open_file(path % get_addoninfo('id'))", 'open_file(path)'),
    ),
    # Not its bundled players (PLAYERS_BASEDIR_BUNDLED): players_dir.py keeps that folder empty, and reading the maker's players would change what Play offers.
    HELPER: (
        ('resources/tmdbhelper/lib/addon/consts.py', "PLAYERS_BASEDIR_TEMPLATES = 'special://home/addons/plugin.video.themoviedb.helper/resources/templates/'",
         'PLAYERS_BASEDIR_TEMPLATES = ' + inside(HELPER, '/resources/templates/')),
    ),
    YOUTUBE: (
        ('resources/lib/youtube_plugin/kodion/constants/__init__.py', "ADDON_PATH = 'special://home/addons/' + ADDON_ID", 'ADDON_PATH = ' + own('ADDON_ID')),
    ),
}

OURS = ('service.kodi.', 'plugin.video.kodi.ios.')

# Window files cannot ask anyone: (folder, old, new) per add-on whose windows name their own pictures.
SKINS = {}

# (add-on, part of the line): places that are meant to say special://home
MEANT = ((HELPER, 'PLAYERS_BASEDIR_BUNDLED ='),)


def change(addons, ident):
    """Puts one add-on's places right. ValueError when one is not there exactly once."""
    folder = Path(addons) / ident
    texts = {}
    for name, old, new in CHANGES[ident]:
        if name not in texts:
            texts[name] = (folder / name).read_bytes().decode('utf-8', 'surrogateescape')
        text = texts[name]
        if '\r\n' in text:
            old, new = old.replace('\n', '\r\n'), new.replace('\n', '\r\n')
        if text.count(old) != 1:
            raise ValueError('%s: %s changed (%d places like %r)' % (ident, name, text.count(old), old[:60]))
        texts[name] = text.replace(old, new)
    for name, text in texts.items():
        compile(text.lstrip('\ufeff'), name, 'exec')
        (folder / name).write_bytes(text.encode('utf-8', 'surrogateescape'))
    if ident in SKINS:
        place, old, new = SKINS[ident]
        for path in sorted((folder / place).rglob('*.xml')):
            data = path.read_bytes()
            if old.encode() in data:
                path.write_bytes(data.replace(old.encode(), new.encode()))


def paths_prism(addons):
    change(addons, PRISM)


def paths_pov(addons):
    change(addons, POV)


def paths_helper(addons):
    change(addons, HELPER)


def paths_youtube(addons):
    change(addons, YOUTUBE)


ALL = ((paths_prism, PRISM), (paths_pov, POV), (paths_helper, HELPER), (paths_youtube, YOUTUBE), )


def run(addons):
    for fix, _ident in ALL:
        if _ident in (PRISM, POV) and not (Path(addons) / _ident).exists():
            continue      # retired from Windows; still validate a copy if present
        fix(addons)


def reaches_for_itself(ident):
    """A line with this builds a path to add-on `ident` (or to "whoever I am") under Kodi's own add-ons folder."""
    name = re.escape(ident)
    return re.compile(r'''special://home/+(?:["']\s*,\s*f?["'])?addons/*(?:%s(?![\w.])|%%s|\{|["']\s*[+,])''' % name)


def left_over(addons):
    """[(add-on, file, line number)] of every packed add-on that still reaches for itself there."""
    found = []
    # ours look in both places themselves (source_match.py, addons_zip.py) and carry the phone's add-on files, which the PC does not run from there
    for folder in sorted(p for p in Path(addons).iterdir() if p.is_dir() and not p.name.startswith(OURS)):
        pattern = reaches_for_itself(folder.name)
        for path in sorted(folder.rglob('*')):
            if path.suffix not in ('.py', '.xml') or not path.is_file():
                continue
            for number, line in enumerate(path.read_text(encoding='utf-8', errors='replace').splitlines(), 1):
                if pattern.search(line) and not any(ident == folder.name and part in line for ident, part in MEANT):
                    found.append((folder.name, path.relative_to(folder).as_posix(), number))
    return found


def check(addons):
    found = left_over(addons)
    if found:
        raise ValueError('Built-in add-ons look for their own files under special://home/addons: ' + '; '.join('%s/%s:%d' % f for f in found))
