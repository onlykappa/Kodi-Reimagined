"""The Watch history menu (Version 1.1, board docs/design/simkl-mockups.html, screen 4): the first-run / Finish setting up step "Watch history" ("Trakt or Simkl, or both") opens this small
menu with both services, each with its own Sign in. It is the app's choice sheet (the same grouped rows with a green tick or a white capsule that the Add a service sheet uses). Neither is
required: Done is always there, and a service that is already signed in opens its own page instead of signing in again. Plain Python: the sheet and the openers are injected."""
from reimagined_words import t
TRAKT_SIGN_IN = 'RunScript(script.trakt,action=auth_info)'
TRAKT_MANAGE = 'RunScript(service.kodi.ios.bootstrap,trakt_page)'
SIMKL_SIGN_IN = 'RunScript(service.kodi.ios.bootstrap,simkl_signin_page)'
SIMKL_MANAGE = 'RunScript(service.kodi.ios.bootstrap,simkl_page)'
SERVICES = (('trakt', 'Trakt', 'FFED1C24', 'circle-check.png', TRAKT_SIGN_IN, TRAKT_MANAGE),
            ('simkl', 'Simkl', 'FF636366', 'tv.png', SIMKL_SIGN_IN, SIMKL_MANAGE))


def spec(signed, names=None, use=''):
    """The sheet. signed: {'trakt': bool, 'simkl': bool}; names: {'simkl': 'user_a'} (an account to name under a signed-in row); use: the service in use ('trakt', 'simkl', '' or 'off'):
    one at a time (owner rule 2026-12-22), the other signed-in one reads Paused."""
    names = names or {}
    rows = []
    for key, name, tint, glyph, _, _ in SERVICES:
        on = bool(signed.get(key))
        detail = (names.get(key) or t('Signed in')) if on else t('Not signed in')
        if on and use:
            detail += ' \u00b7 In use' if use == key else ' \u00b7 Paused'
        rows.append({'label': name, 'detail': detail, 'tint': tint, 'glyph': glyph, 'logo': key, 'status': 'ok' if on else 'add'})
    return {'heading': t('Watch history'), 'sub': t('Marks what you watch and keeps your place. Pick one \u00b7 you can switch later.'), 'rows': rows, 'button': t('Done'), 'capsule': True}


def done(signed):
    """The first-run step is done when either service is signed in."""
    return bool(signed.get('trakt') or signed.get('simkl'))


def run(choose, go, read, names=None, use=''):
    """Shows the menu until Done or until a sign-in worked: the page behind it then has the green check. Cancelled, or back from a service's own page: the menu again, with
    the state of now. read() -> {'trakt': bool, 'simkl': bool}; go(action) runs the service's page and returns when it is done (False: nothing came; its own notice says why).
    Returns the keys opened, in order."""
    opened = []
    for _ in range(12):      # a few sign-ins in one visit; never an endless loop
        signed = read()
        picked = choose(spec(signed, names() if callable(names) else names, use() if callable(use) else use))
        if not isinstance(picked, int) or not 0 <= picked < len(SERVICES):
            break
        key, _, _, _, sign_in, manage = SERVICES[picked]
        opened.append(key)
        came = go(manage if signed.get(key) else sign_in)
        if came is False or not signed.get(key) and read().get(key):
            break
    return opened
