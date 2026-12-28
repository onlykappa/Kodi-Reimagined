"""What the Windows add-on pages (Version 1.2 Set 1) show, read only through Kodi's own APIs. Compatible with Kodi's embedded Python 3.8.

Kodi's JSON-RPC refuses addons:// folders (Files.GetDirectory answers "Invalid params", seen on the test copy 2026-12-22), so "my add-ons" are every installed add-on
from Addons.GetAddons except everything this program brings (SHIPPED, saved when the package is built) and libraries. Name, version, icon, on/off and type
come from Addons.GetAddons too. Kodi gives no per-add-on update flag this way: windows_updates.py reads its update list.
Nothing here reads or writes Kodi's add-on database.
Pure helpers take an object with executeJSONRPC (xbmc itself, or a test fake).
"""
import json

LIBRARY_TYPES = ('xbmc.python.module',)                        # libraries other add-ons need: not listed as add-ons of their own
# The categories of board 2, top to bottom (key, name). All comes first.
CATEGORIES = (('all', 'All'), ('video', 'Video'), ('music', 'Music'), ('programs', 'Programs'), ('services', 'Services'), ('skins', 'Skins'),
              ('subtitles', 'Subtitles'), ('info', 'Film and show info'), ('repos', 'Repositories'), ('other', 'Other'))
NAMES = dict(CATEGORIES)
CONTENT = (('video', 'video'), ('audio', 'music'), ('executable', 'programs'))   # Kodi's "content" of a plugin or script, first match wins
PROPERTIES = ['name', 'version', 'thumbnail', 'enabled']       # installed add-ons only: their pictures are files on this PC
# Never thumbnail or fanart for add-ons that are not installed: Kodi asks the web for each of those pictures, one after the other, before it answers (AddonsOperations.cpp
# FillDetails). Sir, 2026-12-23: Search add-ons stayed blank for minutes. `path` is the zip's address; the picture lies next to it (pictures()).
OFFERED_PROPERTIES = ['name', 'version', 'path']


def rpc(kodi, method, params):
    raw = kodi.executeJSONRPC(json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params}))
    try:
        return json.loads(raw).get('result') or {}
    except ValueError:
        return {}


FOLDERS = {'video': 'xbmc.addon.video', 'music': 'xbmc.addon.audio', 'programs': 'xbmc.addon.executable', 'services': 'xbmc.service', 'skins': 'xbmc.gui.skin',
           'subtitles': 'xbmc.subtitle.module', 'info': 'category.infoproviders', 'repos': 'xbmc.addon.repository', 'other': 'all'}


# My add-ons, the update list and their counts hold only what the person installed (Sir, 2026-12-23: "a fresh startup should show 0 addons installed ... and 0 updates").
# The package build writes the names of everything it brings, Kodi's own add-ons too, in this file next to the add-on (windows_initialize.save_shipped).
SHIPPED = 'shipped_addons.txt'
KEPT_FILE = 'kept_addons.txt'                                  # written by the build: every add-on that keeps our version (windows_kept.py)
# Settings > Reimagined settings > Pre-integrated add-ons (board addon-windows-06): ours with fixes, always on, updated with the app. The page's order.
# Sir, 2026-12-23: only real add-ons that are built in and set up; the debrid services and Simkl are part of the app itself (Accounts), the stream sites have Providers.
INTEGRATED = ('plugin.video.elementum', 'script.elementum.burst', 'plugin.googledrive', 'plugin.video.themoviedb.helper', 'script.trakt',
              'plugin.video.pov', 'plugin.video.prism', 'plugin.video.otaku',
              'plugin.video.youtube')
INTEGRATED_NAMES = {'plugin.video.elementum': 'Elementum', 'script.elementum.burst': 'Elementum Burst', 'plugin.googledrive': 'Google Drive',
                    'plugin.video.themoviedb.helper': 'TMDb Helper', 'script.trakt': 'Trakt', 'plugin.video.pov': 'POV', 'plugin.video.prism': 'Prism',
                    'plugin.video.otaku': 'Otaku', 'plugin.video.youtube': 'YouTube'}
# The parts that go with them; people never open these.
# YouTube is Kodi's own unaltered copy and stays updatable (trailers break when YouTube changes; a newer version is the fix), so it is not kept.
UPDATABLE = ('plugin.video.youtube',)
KEPT = tuple(i for i in INTEGRATED if i not in UPDATABLE) + ('script.module.clouddrive.common', 'script.module.jurialmunkey', 'skin.arctic.fuse.3',
                                                        # the parts that update themselves along with one of the above (addon_selfupdate.FEEDS)
                                                        'context.otaku', 'context.prism', 'script.module.tmdbhelper.sync.trakt')
# Everything whose page has no Remove or Disable.
BUILT_IN = KEPT + UPDATABLE


def updatable():
    """Built in and not kept: the person may update it (Sir, 2026-12-23: "allow an update button for youtube"). Ours that we changed are kept, and an
    online copy would wipe the changes; what Kodi's makers published unaltered (YouTube, its player part) is not."""
    ours = kept()
    return tuple(i for i in INTEGRATED + ('inputstream.adaptive',) if i not in ours)


# Known without the file, should it ever be unreadable: our own parts and what every Kodi has.
OURS = KEPT + UPDATABLE + ('inputstream.adaptive',
               'service.kodi.ios.bootstrap', 'service.kodi.windows.bootstrap', 'plugin.video.kodi.ios.watch', 'repository.xbmc.org', 'repository.elementumorg')
KODI = ('audioencoder.kodi.', 'game.controller.', 'kodi.', 'metadata.common.', 'xbmc.')


def is_part(ident, shipped=()):
    """True for an add-on that is not the person's own: it came with this program, or it is one of Kodi's libraries."""
    return ident in OURS or ident in shipped or ident.startswith(KODI + ('script.module.',))


def _names(name):
    import os
    try:
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), name), encoding='utf-8') as handle:
            return set(handle.read().split())
    except (OSError, ValueError):
        return set()


def shipped():
    """Everything this package brought. Without the file only the fixed names are left out: too many are better than none."""
    return _names(SHIPPED)


def kept():
    return _names(KEPT_FILE) | set(KEPT)


def plain_version(version):
    """The version people know: without the "1:" that keeps our copy in place, and without our own "+ios.1"."""
    return (version or '').split(':')[-1].split('+ios')[0]


def installed_ids(kodi, system=()):
    """Every installed add-on that is the person's own (JSON-RPC refuses addons:// folders, live check 2026-12-22)."""
    found = rpc(kodi, 'Addons.GetAddons', {'installed': True, 'enabled': 'all'}).get('addons') or []
    return {a.get('addonid') for a in found if a.get('addonid') and not is_part(a.get('addonid'), set(system))}


def category(kind, content):
    """Board 2's category for an add-on's main type (and, for plugins and scripts, Kodi's content)."""
    if kind == 'xbmc.gui.skin':
        return 'skins'
    if kind == 'xbmc.service':
        return 'services'
    if kind == 'xbmc.subtitle.module':
        return 'subtitles'
    if kind.startswith('xbmc.metadata.scraper'):
        return 'info'
    if kind == 'xbmc.addon.repository':
        return 'repos'
    if kind in ('xbmc.python.pluginsource', 'xbmc.python.script'):
        return content or 'other'
    return 'other'


def addons(kodi, system=(), waiting=()):
    """My add-ons, sorted by name: [{id, name, version, icon, enabled, category, update}]. waiting: the add-ons with an update."""
    mine = installed_ids(kodi, system)
    found = rpc(kodi, 'Addons.GetAddons', {'installed': True, 'enabled': 'all', 'properties': PROPERTIES}).get('addons') or []
    contents = {}
    for kodi_content, key in CONTENT:
        for a in rpc(kodi, 'Addons.GetAddons', {'installed': True, 'enabled': 'all', 'content': kodi_content}).get('addons') or []:
            contents.setdefault(a.get('addonid'), key)
    out = []
    for a in found:
        ident = a.get('addonid') or ''
        if ident not in mine or a.get('type') in LIBRARY_TYPES:
            continue
        key = category(a.get('type') or '', contents.get(ident))
        out.append({'id': ident, 'folder': 'addons://user/%s/' % FOLDERS.get(key, 'all'), 'name': a.get('name') or ident, 'version': plain_version(a.get('version')), 'icon': a.get('thumbnail') or '',
                    'enabled': bool(a.get('enabled')), 'category': key, 'update': ident in waiting, 'installed': True})
    return sorted(out, key=lambda a: (a['name'].lower(), a['id']))


def available(kodi, have=()):
    """Add-ons the repositories on this PC offer that are not installed (Addons.GetAddons with installed: false), same shape as addons() with
    'installed': False and a folder of Kodi's "all repositories" list. Add-ons the user already has, system add-ons' libraries and the like are left out.
    Read only on a search (a repository list can hold hundreds, so it is not read for My add-ons). ValueError when Kodi gives no answer."""
    have = set(have) | set(OURS)
    answer = rpc(kodi, 'Addons.GetAddons', {'installed': False, 'enabled': 'all', 'properties': OFFERED_PROPERTIES})
    if not answer:
        raise ValueError('no answer')
    found = answer.get('addons') or []
    contents = {}
    for kodi_content, key in CONTENT:
        for a in rpc(kodi, 'Addons.GetAddons', {'installed': False, 'enabled': 'all', 'content': kodi_content}).get('addons') or []:
            contents.setdefault(a.get('addonid'), key)
    out, seen = [], set()
    for a in found:
        ident = a.get('addonid') or ''
        if not ident or ident in have or ident in seen or a.get('type') in LIBRARY_TYPES:
            continue
        seen.add(ident)
        key = category(a.get('type') or '', contents.get(ident))
        out.append({'id': ident, 'folder': 'addons://all/%s/' % FOLDERS.get(key, 'all'), 'name': a.get('name') or ident, 'version': a.get('version') or '',
                    'icon': '', 'pictures': pictures(a.get('path')), 'enabled': True, 'category': key, 'update': False, 'installed': False})
    return sorted(out, key=lambda a: (a['name'].lower(), a['id']))


def pictures(path):
    """Where a repository add-on's picture can be: next to its zip, in one of the two places Kodi add-ons keep it."""
    path = (path or '').partition('|')[0].partition('?')[0]
    folder = path.rpartition('/')[0]
    if not path.lower().startswith(('http://', 'https://')) or folder.count('/') < 3:
        return []
    return [folder + '/icon.png', folder + '/resources/icon.png']


def counts(items):
    out = {key: 0 for key, _ in CATEGORIES}
    for a in items:
        out[a['category']] = out.get(a['category'], 0) + 1
    out['all'] = len(items)
    return out


def in_category(items, key):
    return list(items) if key == 'all' else [a for a in items if a['category'] == key]


def search(items, text):
    """Add-ons whose name or id holds every word typed (any case)."""
    words = (text or '').lower().split()
    if not words:
        return []
    return [a for a in items if all(w in (a['name'] + ' ' + a['id']).lower() for w in words)]


def running(items):
    """Services that are on: they work in the background (Kodi's Running list is an addons:// folder JSON-RPC refuses)."""
    return [a for a in items if a['category'] == 'services' and a['enabled']]


def integrated(kodi):
    """The Pre-integrated add-ons, in the page's order: [{id, name, version, icon}]."""
    found = {a.get('addonid'): a for a in rpc(kodi, 'Addons.GetAddons', {'installed': True, 'enabled': 'all', 'properties': PROPERTIES}).get('addons') or []}
    return [{'id': i, 'name': INTEGRATED_NAMES[i], 'version': plain_version(found[i].get('version')), 'icon': found[i].get('thumbnail') or ''} for i in INTEGRATED if i in found]


def repositories(kodi):
    return rpc(kodi, 'Addons.GetAddons', {'type': 'xbmc.addon.repository', 'enabled': True}).get('addons') or []
