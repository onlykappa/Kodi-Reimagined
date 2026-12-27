"""Download to Premiumize cloud (Version 1.1, board docs/design/download-routing-mockups.html): Premiumize fetches the torrent itself into My Files (transfer/create), so no byte passes
through this device and nothing is uploaded or removed here. A movie lands in `Kodi Downloads/Movies`, an episode in `Kodi Downloads/TV Shows/<show>`; the Library scan
(premiumize_library.py) lists it once the transfer has finished. Plain Python over more_stream's Premiumize client, so host tests pass a fake request."""
import urllib.parse

import more_stream
from reimagined_words import t

TOP = 'Kodi Downloads'
SECTION = {'movie': 'Movies', 'episode': 'TV Shows'}


def _folder(api, parent, name):
    """The id of the folder `name` inside `parent` (None is My Files itself), made when it is not there."""
    path = '/api/folder/list' + ('?id=' + urllib.parse.quote(str(parent), safe='') if parent else '')
    for item in api.call('GET', path).get('content') or []:
        if item.get('type') == 'folder' and str(item.get('name') or '') == name and item.get('id'):
            return str(item['id'])
    data = api.call('POST', '/api/folder/create', dict({'name': name}, **({'parent_id': parent} if parent else {})))
    return str(data.get('id') or '')


def target_folder(api, kind, show=''):
    """Kodi Downloads / Movies, or Kodi Downloads / TV Shows / <show>; '' when a folder could not be made (the transfer then goes to My Files itself)."""
    names = [TOP, SECTION.get(kind, 'Movies')] + ([show] if kind == 'episode' and show else [])
    parent = None
    for name in names:
        parent = _folder(api, parent, name)
        if not parent:
            return ''
    return parent


def send(profile, digest, kind, title='', request=None):
    """Hand the torrent to Premiumize. Returns {'status': 'sent', 'transfer': id, 'destination': 'premiumize'}; raises more_stream.Problem / Busy (full, signed out, offline)."""
    kwargs = {'request': request} if request else {}
    api = more_stream.Premiumize(profile, **kwargs)
    folder = ''
    try:
        folder = target_folder(api, kind, title)
    except (more_stream.Problem, more_stream.Busy):
        raise
    except Exception:
        folder = ''
    data = {'src': more_stream._magnet(digest)}
    if folder:
        data['folder_id'] = folder
    answer = api.call('POST', '/api/transfer/create', data)
    return {'status': 'sent', 'transfer': str(answer.get('id') or ''), 'destination': 'premiumize', 'folder': folder}


def say(error):
    """(title, text) for a send that failed, in plain words."""
    text = str(error)
    if 'space' in text.lower() or 'full' in text.lower() or 'limit' in text.lower():
        return t('Premiumize cloud is full'), t('Free some space on premiumize.me, then try again.')
    if isinstance(error, more_stream.Busy):
        return t("Can't reach Premiumize"), t('Check your connection and try again.')
    return t("Couldn't send to Premiumize cloud"), text or t('Try again in a moment.')
