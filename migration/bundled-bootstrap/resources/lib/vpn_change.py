"""The VPN was switched after the download engine opened its connections (owner log 13e6cf75, iPhone 7, 2026-12-09).
The engine started at 17:45:11 on plain Wi-Fi (its first address seen: the home connection), the VPN came on 18 s later (a second address seen: the VPN's), and two
torrents then waited the full 60 s for metadata with no connection line at all. The engine cannot be restarted inside the running app (the Go runtime starts once per
process, elementum_engine.restart), so the person is told to reopen the app. Names only; one notice per change."""
from reimagined_words import t
KIND = {'tunnel': 'on', 'direct': 'off'}


def changed(at_start, now):
    """True when the engine started with the VPN in one known state and it is now in the other."""
    return at_start in KIND and now in KIND and at_start != now


def words(now):
    if now == 'tunnel':
        return t('VPN switched on'), t('Close Kodi and open it again so downloads and streams can find peers.')
    return t('VPN switched off'), t('Close Kodi and open it again so downloads and streams use the new connection.')


def step(at_start, now, told, notify, log):
    """-> the state already told about (so the same change is not announced every few seconds)."""
    if not changed(at_start, now):
        return None                 # back to how it started (or unknown): a later flip is announced again
    if told == now:
        return told
    title, text = words(now)
    log('vpn change: engine started with the VPN %s, now %s; asking for a reopen' % (KIND[at_start], KIND[now]))
    try:
        notify(title, text)
    except Exception:
        pass
    return now
