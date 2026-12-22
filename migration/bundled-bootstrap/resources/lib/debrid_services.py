"""The Debrid services menu (Version 1.1, owner-approved board docs/design/debrid-services-mockups.html, 2026-12-22): one menu of four services, AllDebrid, TorBox, Real-Debrid and
Premiumize, opened from the first-run tile and from Accounts. One service is in use at a time (DEC-103): the choice is the word in debrid_choice's file. Rules:
the first service signed in becomes the one in use, a later sign-in never switches it, Use switches it after one question, and signing out of the one in use while another
is signed in asks which to use next. Plain Python: the sheets and every action are injected, so each rule is tested without Kodi. Streams through Real-Debrid and Premiumize
arrive in Version 1.1 step 5b; until then, when one of them is in use, Kodi uses peers and the menu says so."""
import debrid_choice as dc

ORDER = ('alldebrid', 'torbox', 'realdebrid', 'premiumize')
NAME = {'alldebrid': 'AllDebrid', 'torbox': 'TorBox', 'realdebrid': 'Real-Debrid', 'premiumize': 'Premiumize'}
WORD = {'alldebrid': dc.ALLDEBRID, 'torbox': dc.TORBOX, 'realdebrid': dc.REALDEBRID, 'premiumize': dc.PREMIUMIZE}   # the word saved in debrid_use.json
LOOK = {'alldebrid': ('FFE8A317', 'cloud-arrow-down.png'), 'torbox': ('FF3FB950', 'box.png'), 'realdebrid': ('FF5E5CE6', 'bolt.png'), 'premiumize': ('FFFF375F', 'star.png')}
LINE = {'alldebrid': 'Faster, higher-quality sources', 'torbox': 'Cached links and downloads', 'realdebrid': 'Cached links and fast downloads', 'premiumize': 'Cached links and cloud storage'}
LATER = ()      # Version 1.1 step 5b: Real-Debrid and Premiumize stream and download like the other two, nothing is left for later
LATER_TEXT = '%s streams arrive in the next update. Until then Kodi uses peers.'


def signed_keys(signed):
    """The keys signed in, in menu order. `signed` is {key: bool}."""
    return [k for k in ORDER if signed.get(k)]


def active(signed, saved):
    """The key in use: the saved word when that service is signed in; with none saved for a signed-in service, the first signed in; None when nothing is signed in or
    the person turned everything off (saved 'off')."""
    keys = signed_keys(signed)
    if not keys:
        return None
    if saved == dc.OFF and len(keys) > 1:      # one service signed in is always in use, as in V1 (DEC-103)
        return None
    for k in keys:
        if WORD[k] == saved:
            return k
    return keys[0]


def after_sign_in(key, signed_before, profile=None):
    """The first sign-in becomes the one in use. A later one never switches it. Returns True when it was written."""
    if signed_keys(signed_before):
        return False
    return dc.write(WORD[key], profile)


def menu_spec(signed, saved, details=None):
    """The menu sheet. `details` is {key: 'account · expires ...'} for signed-in services."""
    details = details or {}
    now = active(signed, saved)
    rows = []
    for key in ORDER:
        tint, glyph = LOOK[key]
        if signed.get(key):
            row = {'label': NAME[key], 'detail': details.get(key) or 'Signed in', 'tint': tint, 'glyph': glyph, 'status': 'ok'}
            if key == now:
                row['tag'] = 'IN USE'
                row['tag_kind'] = 'best'
            else:
                row['detail'] = (row['detail'] + ' · tap to use or sign out') if len(row['detail']) < 20 else row['detail']
        else:
            row = {'label': NAME[key], 'detail': LINE[key], 'tint': tint, 'glyph': glyph, 'status': 'add'}
        rows.append(row)
    if not signed_keys(signed):
        sub = 'Sign in to one service to start. When you add more, you choose which one Kodi uses.'
    elif now in LATER:
        sub = LATER_TEXT % NAME[now]
    else:
        sub = 'Kodi uses one service at a time. Tap a signed-in one to use it. Nothing switches by itself.'
    return {'heading': 'Debrid services', 'sub': sub, 'rows': rows, 'button': 'Done', 'capsule': True}


def service_spec(key, signed, saved, detail=''):
    """A signed-in service's page: who it is, Use (when it is not the one in use) and a red Sign out."""
    tint, glyph = LOOK[key]
    now = active(signed, saved)
    rows = []
    if key != now:
        rows.append({'label': 'Use %s' % NAME[key], 'detail': ('Kodi uses %s now' % NAME[now]) if now else 'Kodi uses none now', 'primary': True})
    rows.append({'label': 'Sign out', 'detail': 'Removes the key from this device. Nothing in your %s account is deleted.' % NAME[key], 'danger': True, 'tint': 'FF4A2523', 'glyph': 'xmark.png'})
    return {'heading': NAME[key], 'sub': detail, 'chip': 'Signed in' + (' · In use' if key == now else ''), 'chip_kind': 'good', 'tile_tint': tint, 'tile_glyph': glyph,
            'rows': rows, 'button': 'Done'}


def use_spec(key, signed, saved):
    now = active(signed, saved)
    body = 'Kodi will use %s for streams and downloads.' % NAME[key]
    if now:
        body += ' %s stays signed in and is not used until you choose it again.' % NAME[now]
    if key in LATER:
        body += ' ' + LATER_TEXT % NAME[key]
    return {'heading': 'Use %s?' % NAME[key], 'sub': body, 'rows': [{'label': 'Use %s' % NAME[key], 'detail': '', 'primary': True}], 'button': 'Not now', 'capsule': True}


def next_spec(key, others):
    """Asked when the service in use is signed out while others are signed in: which one next, or none."""
    rows = [{'label': 'Use %s' % NAME[o], 'detail': '', 'primary': n == 0} for n, o in enumerate(others)]
    rows.append({'label': 'Sign out and use none', 'detail': '', 'danger': True})
    return {'heading': 'Sign out of %s?' % NAME[key], 'sub': '%s is the one Kodi uses. Choose what Kodi uses next.' % NAME[key], 'rows': rows, 'button': 'Cancel', 'capsule': True}


def run(choose, ops, profile=None):
    """Show the menu until Done. `ops` gives: signed() -> {key: bool}; details() -> {key: text}; sign_in(key) (opens that service's code page and returns when it is done);
    sign_out(key); notify(kind, title, text). The saved choice is read and written through debrid_choice (`profile` for host tests)."""
    while True:
        signed = ops.signed()
        saved = dc.read(profile) or dc.DEFAULT
        picked = choose(menu_spec(signed, saved, ops.details()))
        if not isinstance(picked, int) or not 0 <= picked < len(ORDER):
            return
        key = ORDER[picked]
        if not signed.get(key):
            ops.sign_in(key)
            now_signed = ops.signed()
            if now_signed.get(key):
                after_sign_in(key, signed, profile)
            continue
        service(choose, ops, key, profile)


def service(choose, ops, key, profile=None):
    signed = ops.signed()
    saved = dc.read(profile) or dc.DEFAULT
    now = active(signed, saved)
    spec = service_spec(key, signed, saved, ops.details().get(key, ''))
    picked = choose(spec)
    if not isinstance(picked, int) or not 0 <= picked < len(spec['rows']):
        return
    label = spec['rows'][picked]['label']
    if label.startswith('Use '):
        if choose(use_spec(key, signed, saved)) == 0:
            dc.write(WORD[key], profile)
            ops.notify('info', '%s is in use' % NAME[key], LATER_TEXT % NAME[key] if key in LATER else 'Streams and downloads use it now.')
        return
    others = [k for k in signed_keys(signed) if k != key]
    if key == now and others:
        pick = choose(next_spec(key, others))
        if not isinstance(pick, int) or not 0 <= pick <= len(others):
            return
        ops.sign_out(key)
        dc.write(WORD[others[pick]] if pick < len(others) else dc.OFF, profile)
        return
    ops.sign_out(key)
    if key == now and not others:
        dc.write(dc.DEFAULT, profile)      # nothing signed in: back to the plain default
