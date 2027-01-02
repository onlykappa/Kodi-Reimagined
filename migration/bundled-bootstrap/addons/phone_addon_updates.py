"""The phone's part of the add-ons that update themselves (Version 1.5; Sir: the phone like 1.4). The rules are the PC's own file, addon_selfupdate.py, copied in by the build:
the maker's list once a day while nothing plays, the new version tried on a copy with our changes, one start on trial, and back to the app's own copy when it does not work.

Two things differ on a phone. Only TMDb Helper (with its two libraries) updates itself: the phones have no P2P, so there is no Burst. And the finished copy is moved in at the
next start, not when Kodi closes: a phone's Kodi is mostly swiped away, never closed."""
import json
import threading
import time
from pathlib import Path

ID = 'service.kodi.ios.bootstrap'
HELPER = 'plugin.video.themoviedb.helper'


def rules():
    """addon_selfupdate as the phone uses it, or None where the build did not put it (a desktop checkout)."""
    try:
        import addon_selfupdate as update
    except ImportError:
        return None
    update.FEEDS = tuple(feed for feed in update.FEEDS if feed['ids'][0] == HELPER)
    update.IDS = tuple(i for feed in update.FEEDS for i in feed['ids'])

    def rpc(xbmc, method, params):
        return json.loads(xbmc.executeJSONRPC(json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params}))).get('result') or {}
    update._rpc = rpc
    return update


def start(xbmc, xbmcvfs, profile, note):
    """First thing at a start, before the app's clean-up looks at Kodi's add-ons folder: a failed or overtaken version goes, a ready one comes in. -> the Updates, or None."""
    update = rules()
    if update is None:
        return None

    def have(ident):
        return (update._rpc(xbmc, 'Addons.GetAddonDetails', {'addonid': ident, 'properties': ['version', 'enabled']}).get('addon') or {}).get('version') or ''
    updates = update.Updates(xbmcvfs.translatePath('special://xbmc/'), xbmcvfs.translatePath('special://home/'), Path(profile) / 'addon_data' / ID, note, have)
    out = updates.settle()
    put = updates.put_in()
    if out or put:
        xbmc.executebuiltin('UpdateLocalAddons')
    return updates


def watch(xbmc, monitor, updates, profile):
    import diagnostics
    import notices
    from reimagined_words import t
    update = rules()

    def tell(result, entry):
        version = entry['versions'].get(HELPER, '').split(':')[-1]
        if result == 'good':
            notices.add(profile, 'update', t('Updated'), '%s %s' % (entry['name'], version))
        else:      # a problem: red in What happened lately. Its row has room for the add-on and the version; the card says the rest
            back = (t('The last working version is back: %s') % entry['from']).replace(': ', ':\u00a0')      # notice_help takes what stands before ": " for a video's name
            notices.add(profile, 'problem', t('Not updated'), '%s %s\n%s' % (entry['name'], version, back))
    began = time.monotonic()
    while not monitor.waitForAbort(60):
        try:
            if xbmc.Player().isPlaying():
                continue
            if updates.trials():
                update.judge(xbmc, updates, {}, tell)
            if time.monotonic() - began > update.FIRST and updates.due() and not update.never(xbmc):
                updates.look(stop=lambda: monitor.abortRequested() or xbmc.Player().isPlaying())
        except Exception as error:      # noqa: BLE001
            xbmc.log('Kodi iOS add-on updates: %s %s' % (type(error).__name__, diagnostics.error_text(error)), xbmc.LOGWARNING)


def run(xbmc, monitor, updates, profile):
    threading.Thread(target=watch, args=(xbmc, monitor, updates, profile), name='kodi-ios-addon-updates', daemon=True).start()
