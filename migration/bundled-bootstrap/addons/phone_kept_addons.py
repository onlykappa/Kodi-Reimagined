"""The add-ons that come with the app on a phone (Settings > Reimagined settings > Pre-integrated add-ons, board v1.5/mobile-23 screens 5 and 6): the Windows list
(addons_data.INTEGRATED) without the two a phone does not carry."""
import json

# The page's order, and the names people know them by.
NAMES = {'plugin.googledrive': 'Google Drive', 'plugin.video.themoviedb.helper': 'TMDb Helper', 'script.trakt': 'Trakt', 'plugin.video.youtube': 'YouTube'}
ORDER = tuple(NAMES)
# YouTube is Kodi's own unaltered copy and may be updated by the person, as on Windows. The others keep our version: no switch, no Update, no Uninstall. With the parts that go with them.
LOCKED = tuple(i for i in ORDER if i != 'plugin.video.youtube') + ('script.module.clouddrive.common', 'script.module.jurialmunkey', 'script.module.tmdbhelper.sync.trakt', 'skin.arctic.fuse.3')


def rpc(xbmc, method, params):
    try:
        return json.loads(xbmc.executeJSONRPC(json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params}))).get('result') or {}
    except (ValueError, AttributeError):
        return {}


def plain_version(version):
    """1.6.8+ios.2 -> 1.6.8: the number people know."""
    return str(version or '').split('+')[0].split('~')[0]


def details(xbmc, ident):
    """Kodi's facts of one installed add-on, or {}."""
    return rpc(xbmc, 'Addons.GetAddonDetails', {'addonid': ident, 'properties': ['name', 'version', 'author', 'thumbnail', 'dependencies', 'enabled']}).get('addon') or {}


def needs(found):
    """The add-ons it needs, Kodi's own built-in parts left out."""
    return [d['addonid'] for d in found.get('dependencies') or [] if not str(d.get('addonid', '')).startswith(('xbmc.', 'kodi.'))]


def here(xbmc):
    """[{'id','name','version','author','icon','needs'}] of the ones on this phone, in the page's order."""
    out = []
    for ident in ORDER:
        found = details(xbmc, ident)
        if found.get('version'):
            out.append({'id': ident, 'name': NAMES[ident], 'version': plain_version(found['version']), 'author': found.get('author') or '', 'icon': found.get('thumbnail') or '', 'needs': needs(found)})
    return out
