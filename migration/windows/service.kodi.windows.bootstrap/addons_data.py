"""What the Windows add-on pages (Version 1.2 Set 1) show, read only through Kodi's own APIs. Compatible with Kodi's embedded Python 3.8.

Kodi's JSON-RPC refuses addons:// folders (Files.GetDirectory answers "Invalid params", seen on the test copy 2026-12-22), so "my add-ons" are every installed add-on
from Addons.GetAddons except Kodi's own (hidden_ids: the official list of them, saved when the package is built) and libraries. Name, version, icon, on/off and type
come from Addons.GetAddons too. Kodi gives no per-add-on update flag this way, so "Update ready" is not set yet; the update count is System.AddonUpdateCount.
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


# Sir, beta 3: "My add-ons" said 0. Kodi's system/addon-manifest.xml also names every add-on this program ships (windows_initialize.py adds them, so Kodi trusts them),
# so it cannot tell which are Kodi's own. The package build saves the official list, as it was before ours went in, in this file next to the add-on.
OFFICIAL = 'kodi_addons.txt'
SHOWN = ('repository.xbmc.org',)                               # named in the official list, but a repository people use: listed
# Parts of this program that are no add-ons to a person: its two services, the watch options page and what the skin draws with.
PARTS = ('service.kodi.ios.bootstrap', 'service.kodi.windows.bootstrap', 'plugin.video.kodi.ios.watch', 'kodi.resource', 'plugin.program.autocompletion',
         'resource.font.robotocjksc', 'resource.images.arctic.splash', 'resource.images.arctic.weather', 'resource.images.studios.coloured',
         'resource.images.weathericons.white', 'script.embuary.helper', 'script.image.resource.select', 'script.skinshortcuts', 'script.skinvariables', 'script.texturemaker')
# Every Kodi has these; they stay hidden when the saved list cannot be read.
KODI = ('audioencoder.kodi.', 'game.controller.', 'kodi.binary.', 'metadata.common.', 'xbmc.')


def is_part(ident, official=()):
    """True for an add-on My add-ons leaves out: Kodi's own, a library, or a part of this program."""
    if ident in SHOWN:
        return False
    return ident in PARTS or ident in official or ident.startswith(KODI + ('script.module.',))


def system_ids(text):
    """The add-ons an addon-manifest.xml names (the build reads Kodi's official one with it)."""
    import re
    return set(re.findall(r'<addon[^>]*>\s*([^<\s]+)\s*</addon>', text or ''))


def installed_ids(kodi, system=()):
    """Every installed add-on that is not one of Kodi's system add-ons (JSON-RPC refuses addons:// folders, live check 2026-12-22)."""
    found = rpc(kodi, 'Addons.GetAddons', {'installed': True, 'enabled': 'all'}).get('addons') or []
    return {a.get('addonid') for a in found if a.get('addonid') and not is_part(a.get('addonid'), set(system))}


def outdated_ids(kodi):
    """Kodi gives no per-add-on update flag over JSON-RPC and refuses addons://outdated/; the count is System.AddonUpdateCount (addons_home.py).
    Empty until a way to tell which add-on has the update is found."""
    return set()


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


def addons(kodi, system=()):
    """My add-ons, sorted by name: [{id, name, version, icon, enabled, category, update}]."""
    mine = installed_ids(kodi, system)
    found = rpc(kodi, 'Addons.GetAddons', {'installed': True, 'enabled': 'all', 'properties': PROPERTIES}).get('addons') or []
    contents = {}
    for kodi_content, key in CONTENT:
        for a in rpc(kodi, 'Addons.GetAddons', {'installed': True, 'enabled': 'all', 'content': kodi_content}).get('addons') or []:
            contents.setdefault(a.get('addonid'), key)
    waiting = outdated_ids(kodi)
    out = []
    for a in found:
        ident = a.get('addonid') or ''
        if ident not in mine or a.get('type') in LIBRARY_TYPES:
            continue
        key = category(a.get('type') or '', contents.get(ident))
        out.append({'id': ident, 'folder': 'addons://user/%s/' % FOLDERS.get(key, 'all'), 'name': a.get('name') or ident, 'version': a.get('version') or '', 'icon': a.get('thumbnail') or '',
                    'enabled': bool(a.get('enabled')), 'category': key, 'update': ident in waiting, 'installed': True})
    return sorted(out, key=lambda a: (a['name'].lower(), a['id']))


def available(kodi, have=()):
    """Add-ons the repositories on this PC offer that are not installed (Addons.GetAddons with installed: false), same shape as addons() with
    'installed': False and a folder of Kodi's "all repositories" list. Add-ons the user already has, system add-ons' libraries and the like are left out.
    Read only on a search (a repository list can hold hundreds, so it is not read for My add-ons). ValueError when Kodi gives no answer."""
    have = set(have)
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


def system_from_kodi():
    """Kodi's own add-ons, from the list the build saved. Without it only the fixed names are hidden: too many are better than none."""
    import os
    try:
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), OFFICIAL), encoding='utf-8') as handle:
            return set(handle.read().split())
    except (OSError, ValueError):
        return set()


def repositories(kodi):
    return rpc(kodi, 'Addons.GetAddons', {'type': 'xbmc.addon.repository', 'enabled': True}).get('addons') or []
