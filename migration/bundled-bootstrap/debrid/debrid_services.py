"""The Debrid services page (Version 1.1, owner-approved board docs/design/debrid-services-mockups.html): one page of four services, AllDebrid, TorBox, Real-Debrid and
Premiumize, opened from the first-run tile and from the Debrid services row in Accounts. One service is in use at a time (DEC-103) and each signed-in row has an on/off switch:
turning one on turns the others off, turning the one in use off means none is in use (Kodi then streams from peers, as V1 does with no debrid). The first service signed in
becomes the one in use and a later sign-in never switches it. Plain Python: Kodi, the sign-in pages and every sheet are injected, so each rule is tested without Kodi."""
import debrid_choice as dc
from reimagined_words import t

ORDER = ('alldebrid', 'torbox', 'realdebrid', 'premiumize')
NAME = {'alldebrid': 'AllDebrid', 'torbox': 'TorBox', 'realdebrid': 'Real-Debrid', 'premiumize': 'Premiumize'}
WORD = {'alldebrid': dc.ALLDEBRID, 'torbox': dc.TORBOX, 'realdebrid': dc.REALDEBRID, 'premiumize': dc.PREMIUMIZE}   # the word saved in debrid_use.json
LOOK = {'alldebrid': ('FFE8A317', 'cloud-arrow-down.png'), 'torbox': ('FF3FB950', 'box.png'), 'realdebrid': ('FF5E5CE6', 'bolt.png'), 'premiumize': ('FFFF375F', 'star.png')}
LINE = {'alldebrid': 'Faster, higher-quality sources', 'torbox': 'Cached links and downloads', 'realdebrid': 'Cached links and fast downloads', 'premiumize': 'Cached links and cloud storage'}


def signed_keys(signed):
    """The keys signed in, in menu order. `signed` is {key: bool}."""
    return [k for k in ORDER if signed.get(k)]


def active(signed, saved):
    """The key in use: the saved word when that service is signed in; with none saved for a signed-in service, the first signed in; None when nothing is signed in or
    the person turned the switch off (saved 'off': Kodi then uses no debrid service, even with only one signed in)."""
    keys = signed_keys(signed)
    if not keys or saved == dc.OFF:
        return None
    for k in keys:
        if WORD[k] == saved:
            return k
    return keys[0]


def toggle(key, signed, saved):
    """The word to save after the switch of `key` is flipped. A service that is not signed in has no switch (the word stays). Turning the one in use off saves 'off';
    turning any other on saves its word, which is what turns the one before it off."""
    if not signed.get(key):
        return saved
    return dc.OFF if active(signed, saved) == key else WORD[key]


def after_sign_in(key, signed_before, profile=None):
    """The first sign-in becomes the one in use. A later one never switches it. Returns True when it was written."""
    if signed_keys(signed_before):
        return False
    return dc.write(WORD[key], profile)


def service_spec(key, signed, saved, detail=''):
    """A signed-in service's sheet: who it is and a red Sign out. (The on/off switch on its row replaces the old Use button.)"""
    tint, glyph = LOOK[key]
    now = active(signed, saved)
    rows = [{'label': t('Sign out'), 'detail': t('Removes the key from this device. Nothing in your %s account is deleted.') % NAME[key], 'danger': True, 'tint': 'FF4A2523', 'glyph': 'xmark.png'}]
    return {'heading': NAME[key], 'sub': detail, 'chip': t('Signed in') + (t(' \u00b7 In use') if key == now else ''), 'chip_kind': 'good', 'tile_tint': tint, 'tile_glyph': glyph,
            'rows': rows, 'button': t('Done')}


def next_spec(key, others):
    """Asked when the service in use is signed out while others are signed in: which one next, or none."""
    rows = [{'label': t('Use %s') % NAME[o], 'detail': '', 'primary': n == 0} for n, o in enumerate(others)]
    rows.append({'label': t('Sign out and use none'), 'detail': '', 'danger': True})
    return {'heading': t('Sign out of %s?') % NAME[key], 'sub': t('%s is the one Kodi uses. Choose what Kodi uses next.') % NAME[key], 'rows': rows, 'button': t('Cancel'), 'capsule': True}


# --- what the pages show -------------------------------------------------------------------------------------------------------------------------------------

def status_of(key, signed, now):
    """(word, tone) of one row: 'In use' (ok), 'Signed in' (grey), 'Not signed in' (dim)."""
    if not signed.get(key):
        return t('Not signed in'), 'dim'
    return (t('In use'), 'ok') if key == now else (t('Signed in'), 'grey')


def account_line(signed, saved):
    """(text, tone) on the right of the Accounts row: the service in use by name, 'None in use' when signed in but switched off, 'Not signed in'."""
    now = active(signed, saved)
    if now:
        return t('%s in use') % NAME[now], 'ok'
    if signed_keys(signed):
        return t('None in use'), 'grey'
    return t('Not signed in'), 'dim'


def note(signed, saved):
    """The line under the list."""
    if not signed_keys(signed):
        return t('Sign in to one service to start. Most people only use one at a time.')
    if active(signed, saved):
        return t('One service is on at a time. Turning one on turns the others off. The one that is on streams and downloads.')
    return t('None is on, so Kodi streams from peers and downloads need a service. Turn one on to use it.')


def page_props(signed, saved, details=None):
    """Window properties of IOSDebridServices.xml for service n (1-4, ORDER): svc.n.name / sub / status / tone / tint / icon / switch (on | off | '' = none) / signin ('true' when
    not signed in) and `note`."""
    details = details or {}
    now = active(signed, saved)
    props = {'note': note(signed, saved)}
    for n, key in enumerate(ORDER, 1):
        tint, glyph = LOOK[key]
        word, tone = status_of(key, signed, now)
        on = bool(signed.get(key))
        props.update({'svc.%d.name' % n: NAME[key], 'svc.%d.sub' % n: (details.get(key) or t('Signed in')) if on else t(LINE[key]), 'svc.%d.status' % n: word, 'svc.%d.tone' % n: tone,
                      'svc.%d.tint' % n: tint, 'svc.%d.icon' % n: glyph, 'svc.%d.logo' % n: 'brand_%s.png' % key, 'svc.%d.switch' % n: ('on' if key == now else 'off') if on else '', 'svc.%d.signin' % n: '' if on else 'true'})
    return props


def accounts_props(signed, saved):
    """Window properties of the Accounts row: debrid.line (the grey line under the name), debrid.status and debrid.tone."""
    text, tone = account_line(signed, saved)
    return {'debrid.line': ', '.join(NAME[k] for k in ORDER), 'debrid.status': text, 'debrid.tone': tone}


class Page(object):
    """What the page does. `choose(spec)` shows a sheet and returns the row picked (an int) or None; `ops` gives signed() -> {key: bool}; details() -> {key: text};
    sign_in(key) (opens that service's code page and returns when it is done); sign_out(key); notify(kind, title, text). The saved choice is read and written through
    debrid_choice (`profile` for host tests)."""

    def __init__(self, choose, ops, profile=None):
        self.choose, self.ops, self.profile = choose, ops, profile

    def saved(self):
        return dc.read(self.profile) or dc.DEFAULT

    def props(self):
        return page_props(self.ops.signed(), self.saved(), self.ops.details())

    def tap_switch(self, n):
        """The switch of row n (1-4) was pressed. Returns True when the choice changed."""
        key = ORDER[n - 1]
        signed, saved = self.ops.signed(), self.saved()
        if not signed.get(key):
            return False
        word = toggle(key, signed, saved)
        dc.write(word, self.profile)
        now = active(signed, word)
        self.ops.notify('info', t('%s is on') % NAME[now] if now else t('No service is on'), t('Streams and downloads use it now.') if now else t('Kodi streams from peers until you turn one on.'))
        return True

    def tap_row(self, n):
        """Row n was pressed: sign in when it is not signed in, otherwise its own sheet (account, Sign out)."""
        key = ORDER[n - 1]
        signed = self.ops.signed()
        if not signed.get(key):
            self.ops.sign_in(key)
            if self.ops.signed().get(key):
                after_sign_in(key, signed, self.profile)
            return
        self.service(key)

    def service(self, key):
        signed, saved = self.ops.signed(), self.saved()
        spec = service_spec(key, signed, saved, self.ops.details().get(key, ''))
        if self.choose(spec) != 0:
            return
        self.sign_out_flow(key)

    def sign_out_flow(self, key):
        """Sign `key` out. When it is the one in use and others are signed in, first ask which one is used next. Returns True when it was signed out."""
        signed, saved = self.ops.signed(), self.saved()
        now = active(signed, saved)
        others = [k for k in signed_keys(signed) if k != key]
        if key == now and others:
            pick = self.choose(next_spec(key, others))
            if not isinstance(pick, int) or not 0 <= pick <= len(others):
                return False
            self.ops.sign_out(key)
            dc.write(WORD[others[pick]] if pick < len(others) else dc.OFF, self.profile)
            return True
        self.ops.sign_out(key)
        if not others:
            dc.write(dc.DEFAULT, self.profile)      # nothing signed in: back to the plain default
        return True
