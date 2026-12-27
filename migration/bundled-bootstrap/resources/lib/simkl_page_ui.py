"""The Simkl page (Version 1.1, board docs/design/simkl-mockups.html, screen 3, opened from the Simkl row in Accounts when Simkl is signed in): the account and "Signed in . last sync 2 min ago",
four switches (Mark what I watch, Resume points, Import watched history, Simkl lists on Home), Sync now and Sign out. This is the words and the rules; the layout is IOSSimkl.xml (phone:
settings_page.py, Windows: migration/windows/ui/simklpage.py) and simkl_page.py is the window. Plain Python: Kodi and the sheets are injected.

The switches live in simkl_settings (written by the sync code): it is imported lazily, so this page still opens, with the defaults, when that module is missing."""
import time

import simkl_api
from reimagined_words import t

ROWS = 7
SWITCHES = (('mark', 'Mark what I watch', 'Films and episodes, when they finish', 'check.png', 'FF30D158'),
            ('resume', 'Resume points', 'Pick up where you stopped', 'clock-rotate-left.png', 'FF0A84FF'),
            ('import', 'Import watched history', 'Ticks in Kodi from Simkl', 'download.png', 'FF5E5CE6'),
            ('home_lists', 'Simkl lists on Home', 'Watching, Plan to watch', 'list.png', 'FFFF9F0A'))
DEFAULTS = {'mark': True, 'resume': True, 'import': True, 'home_lists': False}
USE, SYNC_NOW, SIGN_OUT = 1, 6, 7      # row 1 is the Use Simkl switch (Watch history is one at a time); rows 2-5 are SWITCHES
SIGN_OUT_LINE = 'Kodi stops marking what you watch on Simkl. Your Simkl account and Trakt are not changed.'


def settings():
    """simkl_settings, or None while that module is not there."""
    try:
        import simkl_settings
        return simkl_settings
    except Exception:
        return None


def get(profile, key, module=None):
    module = module or settings()
    try:
        return bool(module.get(profile, key)) if module is not None else DEFAULTS[key]
    except Exception:
        return DEFAULTS[key]


def flip(profile, key, module=None):
    """A switch was pressed. Returns the new state (the old one when the setting cannot be saved)."""
    module = module or settings()
    now = get(profile, key, module)
    if module is None:
        return now
    try:
        module.set(profile, key, not now)
    except Exception:
        return now
    return get(profile, key, module)


def ago(then, now=None):
    """'just now', '2 min ago', '3 h ago', '4 days ago'; 'Nothing yet' when there was no sync."""
    if not then:
        return t('Nothing yet')
    seconds = max(0, int((time.time() if now is None else now) - float(then)))
    if seconds < 60:
        return t('just now')
    if seconds < 3600:
        return t('%d min ago') % (seconds // 60)
    if seconds < 86400:
        return t('%d h ago') % (seconds // 3600)
    days = seconds // 86400
    return (t('%d day ago') if days == 1 else t('%d days ago')) % days


def last_sync(profile, module=None):
    module = module or settings()
    try:
        return float(module.last_sync(profile)) if module is not None else 0
    except Exception:
        return 0


def account_name(profile):
    try:
        import more_token
        return str(more_token.read(simkl_api.KEY, profile).get('account') or '')
    except Exception:
        return ''


def trakt_signed():
    """True when Trakt is signed in (any of the Trakt add-ons), asked of Kodi; False when it cannot be asked."""
    try:
        import xbmc
        import xbmcaddon
        import setup_state
        return bool(setup_state.trakt_state(xbmc, xbmcaddon)[0])
    except Exception:
        return False


def use_of(profile, trakt=None):
    """'simkl', 'trakt', 'off' or '' (watch_history_choice.resolve): which Watch history service is in use. Simkl is signed in on this page."""
    import watch_history_choice as wc
    return wc.resolve(profile, trakt_signed() if trakt is None else trakt, True)


def needs_sign_in(profile):
    """True while Simkl refused the saved sign-in and it could not be renewed: the card says 'Sign in again'."""
    try:
        import more_token
        return bool(more_token.read(simkl_api.KEY, profile).get('again'))
    except Exception:
        return False


def props(profile, now=None, module=None, name=None, use=None, again=None):
    """Window properties: card.name / card.line, and for row n (1-7) row.n.name / sub / kind (switch | chevron | danger) / on ('on' | 'off', a switch) / dim ('true' while Simkl is paused) /
    tint / icon. Row 1 is "Use Simkl"; the switches below it apply only while Simkl is in use. `use` is what use_of says."""
    module = module or settings()
    name = account_name(profile) if name is None else name
    use = use_of(profile) if use is None else use
    mine = use == 'simkl'
    again = needs_sign_in(profile) if again is None else again
    then = last_sync(profile, module)
    if mine:
        line = t('Signed in \u00b7 last sync %s') % ago(then, now) if then else t('Signed in \u00b7 Nothing yet')
    else:
        line = t('Paused \u00b7 Trakt is in use') if use == 'trakt' else t('Paused')
    if again:
        line = t('Sign in again \u00b7 Open Accounts')
    out = {'card.name': name or t('Simkl'), 'card.line': line}
    rows = [(t('Use Simkl'), t('In use') if mine else (t('Trakt is in use. Turn this on to switch.') if use == 'trakt' else t('Turn on to mark and sync what you watch.')),
             'switch', 'on' if mine else 'off', 'FF30D158', 'check.png', '')]
    dim = '' if mine else 'true'
    for key, title, sub, icon, tint in SWITCHES:
        rows.append((t(title), t(sub), 'switch', 'on' if get(profile, key, module) else 'off', tint, icon, dim))
    rows.append((t('Sync now'), t('Check Simkl for anything new.') if mine else t('Available while Simkl is in use.'), 'chevron', '', 'FF0A84FF', 'arrows-rotate.png', dim))
    rows.append((t('Sign out'), t('Removes Simkl only. Trakt is untouched.'), 'danger', '', 'FF4A2523', 'xmark.png', ''))
    for n, (title, sub, kind, on, tint, icon, dimmed) in enumerate(rows, 1):
        out.update({'row.%d.name' % n: title, 'row.%d.sub' % n: sub, 'row.%d.kind' % n: kind, 'row.%d.on' % n: on, 'row.%d.dim' % n: dimmed, 'row.%d.tint' % n: tint, 'row.%d.icon' % n: icon})
    return out


def sign_out_spec():
    """The app's confirm sheet (the same one Premiumize cloud uses): a red Sign out row and Cancel."""
    return {'heading': t('Sign out of Simkl?'), 'sub': t(SIGN_OUT_LINE), 'rows': [{'label': t('Sign out'), 'detail': '', 'danger': True}], 'button': t('Cancel'), 'capsule': True}


def sync_now(profile, notify, module=None):
    """Sync now was pressed: asks the sync code for a sync. Returns True when it was asked."""
    module = module or settings()
    if module is None:
        notify('problem', t('Simkl sync is not ready'), t('Try again after the next update.'))
        return False
    try:
        module.sync_now(profile)
    except Exception:
        notify('problem', t("Couldn't start the sync"), t('Try again in a moment.'))
        return False
    notify('info', t('Syncing with Simkl'), t('It runs in the background.'))
    return True


def sign_out(profile, notify, api=None):
    """Removes the Simkl sign-in and nothing else (Trakt stays). Returns True when Simkl is signed out."""
    api = api or simkl_api
    if not api.sign_out(profile):
        notify('problem', t("Couldn't sign out of Simkl"), t('Try again in a moment.'))
        return False
    try:      # Trakt was paused while Simkl was in use: its own switches come back as they were (watch_history_pause)
        import watch_history_pause
        watch_history_pause.apply(profile)
    except Exception:
        pass
    notify('info', t('Signed out of Simkl'), t('Trakt is untouched.'))
    return True


def tap(n, profile, choose, notify, module=None, api=None, trakt=None):
    """A row was pressed. Returns 'close' when the page should close (signed out), else ''."""
    if n == USE:
        import watch_history_choice as wc
        wc.tap(profile, wc.SIMKL, trakt_signed() if trakt is None else trakt, True)
    elif 2 <= n <= len(SWITCHES) + 1:
        flip(profile, SWITCHES[n - 2][0], module)
    elif n == SYNC_NOW:
        sync_now(profile, notify, module)
    elif n == SIGN_OUT:
        if choose(sign_out_spec()) == 0 and sign_out(profile, notify, api):
            return 'close'
    return ''
