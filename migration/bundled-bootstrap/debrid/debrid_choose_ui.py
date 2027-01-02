"""The streaming-service choice (owner, 2026-12-04: "people have options ... TorBox for streaming or AllDebrid for a premium streaming experience").

One sheet, two rows, the app's own choice sheet (no new layout; the prettier version is a mockup for the owner first). Each row names the service, one plain line, and
says "Signed in" once it is. Tapping a row goes to that service's own sign-in sheet (or its sign-out sheet when already signed in). Plain Python: the sheet and
the page opener are injected, so every rule is tested without Kodi.
"""
from reimagined_words import t
SERVICES = (
    ('alldebrid', 'AllDebrid', 'Debrid service', 'RunScript(service.kodi.ios.bootstrap,debrid_signin_page)'),
    ('torbox', 'TorBox', 'Debrid service', 'RunScript(service.kodi.ios.bootstrap,torbox_signin_page)'),
)
LOOK = {'alldebrid': ('FFE8A317', 'cloud-arrow-down.png'), 'torbox': ('FF3FB950', 'box.png')}   # the tile each service wears (same as the Accounts page)


def spec(signed, advice=None):
    """The sheet. `signed` is {'alldebrid': bool, 'torbox': bool}; `advice` is debrid_advice.advise's answer, or None: the sheet then says plainly what is wrong ("AllDebrid is down right now. Sign in to TorBox to keep streaming.")."""
    rows = []
    for key, name, line, _ in SERVICES:
        detail = t('Signed in. Tap to manage it.') if signed.get(key) else t(line)
        tint, glyph = LOOK[key]
        rows.append({'label': name, 'detail': detail, 'tint': tint, 'glyph': glyph, 'logo': key, 'status': 'ok' if signed.get(key) else 'add'})
    sub = advice['title'] + '. ' + advice['sub'] if advice else t('Use one at a time. Two switches on Accounts choose which. Nothing switches by itself.')
    return {'heading': t('Add a service'), 'sub': sub, 'rows': rows, 'button': t('Not now'), 'capsule': True}


def run(choose, go, signed, advice=None):
    """Show the sheet; `go(action)` opens the chosen service's page. Returns the key chosen, or '' for Not now."""
    picked = choose(spec(signed, advice))
    if isinstance(picked, int) and 0 <= picked < len(SERVICES):
        key, _, _, action = SERVICES[picked]
        go(action[:-1] + ',manage)' if signed.get(key) else action)
        return key
    return ''
