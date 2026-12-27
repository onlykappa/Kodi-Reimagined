"""Which debrid service to suggest when the one the person uses is not working (owner, 2026-12-04: "if someone had alldebrid and it doesnt work the app can
recommend torbox or vice versa"). Plain Python over the shared source-health data (the `debrid` entry is AllDebrid, `torbox` is TorBox).

A service is in trouble when its saved key was refused, its account has no paid plan, or it failed several times in a row (the same threshold the app uses
to call debrid unavailable). A suggestion is made only when one service is in trouble and the other is not signed in at all: someone with both signed in
already has the fallback, and someone with neither is on the Set up page. Never invents a problem: no health entry, no advice.
"""
from reimagined_words import t
FAILS = 3
SERVICE_DOWN = ('offline', 'timeout', 'refused')
SERVICES = {
    'alldebrid': {'source': 'debrid', 'name': 'AllDebrid', 'action': 'RunScript(service.kodi.ios.bootstrap,debrid_signin_page)'},
    'torbox': {'source': 'torbox', 'name': 'TorBox', 'action': 'RunScript(service.kodi.ios.bootstrap,torbox_signin_page)'},
}
OTHER = {'alldebrid': 'torbox', 'torbox': 'alldebrid'}


def trouble(data, key):
    """Why `key` is in trouble ('refused', 'unpaid', 'down') or ''."""
    entry = ((data or {}).get(SERVICES[key]['source']) or {})
    if entry.get('auth'):
        return 'refused'
    if entry.get('premium') is False:
        return 'unpaid'
    if entry.get('fails', 0) >= FAILS and entry.get('kind') in SERVICE_DOWN:
        return 'down'
    return ''


REASON = {'refused': 'needs you to sign in again', 'unpaid': 'has no active subscription', 'down': 'is down right now'}


def advise(data, signed):
    """{'key', 'title', 'sub', 'action'} for the banner, or None. `signed` is {'alldebrid': bool, 'torbox': bool}."""
    for key in ('alldebrid', 'torbox'):
        if not signed.get(key):
            continue
        other = OTHER[key]
        why = trouble(data, key)
        if why and not signed.get(other):
            name, backup = SERVICES[key]['name'], SERVICES[other]['name']
            return {'key': other, 'title': '%s %s' % (name, t(REASON[why])), 'sub': t('Sign in to %s to keep streaming.') % backup,
                    'action': SERVICES[other]['action']}
    return None
