"""The Trakt page (Version 1.1, board docs/design/trakt-page-mockups.html, approved by the owner 2026-12-22, opened by the signed-in Trakt row in Accounts > Watch history): the account and
"In use . last sync 1 min ago" (or "Paused . Simkl is in use" with a Use Trakt switch), four switches (Mark what I watch, Resume points, Import watched history, Trakt lists on Home),
Sync now and Sign out. Built like the Simkl page (simkl_page_ui.py): this is the words and the rules; the layout is IOSTrakt.xml (phone: settings_page.py, Windows:
migration/windows/ui/traktpage.py) and trakt_page.py is the window. Plain Python: Kodi, the sheets and script.trakt's Addon object are injected.

The three sync switches are script.trakt's own settings (named once in watch_history_pause: MARK, RESUME, IMPORT), written only through its Addon object. While Trakt is paused (Simkl in use)
they show and edit the SAVED copy in watch-history-paused.json, not the live flags. "Trakt lists on Home" is the app's own flag (trakt_settings.home_lists): trakt_rows.py hides or shows
TMDb Helper's Trakt rows, and no TMDb Helper setting is ever changed."""
import time

import trakt_settings
import watch_history_pause as pause
from reimagined_words import t

ADDON = pause.ADDON
ROWS = 7
SWITCHES = (('mark', 'Mark what I watch', 'Films and episodes, when they finish', 'check.png', 'FF30D158'),
            ('resume', 'Resume points', 'Pick up where you stopped, on any device', 'clock-rotate-left.png', 'FF0A84FF'),
            ('import', 'Import watched history', 'Ticks in Kodi from Trakt', 'download.png', 'FF5E5CE6'),
            ('home_lists', 'Trakt lists on Home', 'Watchlist, Up next, Recommended', 'list.png', 'FFFF9F0A'))
USE, SYNC_NOW, SIGN_OUT = 1, 6, 7      # row 1 is the Use Trakt switch (shown only while Trakt is paused); rows 2-5 are SWITCHES
SYNC_ACTION = 'RunScript(script.trakt,action=sync)'      # script.trakt's own "sync now" (script.py: action "sync" -> manualSync)
SIGN_OUT_LINE = 'Kodi stops marking what you watch on Trakt. Your Trakt account and Simkl are not changed.'


def addon():
    """script.trakt's Addon object, or None when it cannot be had (not installed, host tests)."""
    try:
        import xbmcaddon
        return xbmcaddon.Addon(ADDON)
    except Exception:
        return None


def trakt_signed(addon_=None):
    """True when script.trakt holds a sign-in (its `authorization` setting is not empty)."""
    addon_ = addon_ or addon()
    try:
        return bool(str(addon_.getSetting('authorization')).strip())
    except Exception:
        return False


def simkl_signed(profile):
    try:
        import more_token
        return bool(more_token.has('simkl', profile))
    except Exception:
        return False


def account_name(addon_=None):
    addon_ = addon_ or addon()
    try:
        return str(addon_.getSetting('user') or '')
    except Exception:
        return ''


def use_of(profile, trakt=None, simkl=None):
    """'trakt', 'simkl', 'off' or '' (watch_history_choice.resolve). Trakt is signed in on this page unless `trakt` says otherwise."""
    import watch_history_choice as wc
    return wc.resolve(profile, True if trakt is None else trakt, simkl_signed(profile) if simkl is None else simkl)


def get(profile, key, addon_=None):
    """A switch's state. 'home_lists' is the app's own flag; the others come from script.trakt (the saved copy while paused). Off when nothing can be read."""
    try:
        if key == 'home_lists':
            return bool(trakt_settings.get(profile, key))
        return pause.read_switch(profile, key, addon_ or addon())
    except Exception:
        return False


def flip(profile, key, addon_=None):
    """A switch was pressed. Returns the new state (the old one when it cannot be saved)."""
    addon_ = addon_ or addon()
    now = get(profile, key, addon_)
    try:
        if key == 'home_lists':
            saved = trakt_settings.set(profile, key, not now)
        else:
            if addon_ is None and not pause.is_paused(profile):
                return now
            saved = pause.write_switch(profile, key, not now, addon_)
    except Exception:
        return now
    return get(profile, key, addon_) if saved else now


def ago(then, now=None):
    """'just now', '2 min ago', '3 h ago', '4 days ago'; '' when there was no sync."""
    if not then:
        return ''
    seconds = max(0, int((time.time() if now is None else now) - float(then)))
    if seconds < 60:
        return t('just now')
    if seconds < 3600:
        return t('%d min ago') % (seconds // 60)
    if seconds < 86400:
        return t('%d h ago') % (seconds // 3600)
    days = seconds // 86400
    return (t('%d day ago') if days == 1 else t('%d days ago')) % days


def props(profile, now=None, addon_=None, name=None, use=None):
    """Window properties: card.name / card.line / card.state ('on' | 'paused'), sync.head, and for row n (1-7) row.n.name / sub / kind (switch | chevron | danger) / on ('on' | 'off', a switch) /
    dim ('true' when it does nothing now) / tint / icon / show (row 1 only: 'true' while Trakt is paused, the only time Use Trakt is there)."""
    addon_ = addon_ or addon()
    name = account_name(addon_) if name is None else name
    use = use_of(profile) if use is None else use
    mine = use == 'trakt'
    then = trakt_settings.last_sync(profile)
    if mine:
        line = t('In use \u00b7 last sync %s') % ago(then, now) if then else t('In use')
    else:
        line = t('Paused \u00b7 Simkl is in use') if use == 'simkl' else t('Paused')
    out = {'card.name': name or t('Trakt'), 'card.line': line, 'card.state': 'on' if mine else 'paused',
           'sync.head': t('Sync') if mine else t('Sync \u00b7 when in use')}
    rows = [(t('Use Trakt'), t('Pauses Simkl') if use == 'simkl' else t('Turn on to mark and sync what you watch.'), 'switch', 'on' if mine else 'off', 'FF30D158', 'check.png', '')]
    for key, title, sub, icon, tint in SWITCHES:
        rows.append((t(title), t(sub), 'switch', 'on' if get(profile, key, addon_) else 'off', tint, icon, ''))
    rows.append((t('Sync now'), t('Check Trakt for anything new.') if mine else t('Available while Trakt is in use.'), 'chevron', '', 'FF0A84FF', 'arrows-rotate.png', '' if mine else 'true'))
    rows.append((t('Sign out'), t('Removes Trakt only. Simkl is untouched.'), 'danger', '', 'FF4A2523', 'xmark.png', ''))
    for n, (title, sub, kind, on, tint, icon, dimmed) in enumerate(rows, 1):
        out.update({'row.%d.name' % n: title, 'row.%d.sub' % n: sub, 'row.%d.kind' % n: kind, 'row.%d.on' % n: on, 'row.%d.dim' % n: dimmed, 'row.%d.tint' % n: tint, 'row.%d.icon' % n: icon})
    out['row.1.show'] = '' if mine else 'true'
    return out


def sign_out_spec():
    """The app's confirm sheet (the same one Simkl and Premiumize cloud use): a red Sign out row and Cancel."""
    return {'heading': t('Sign out of Trakt?'), 'sub': t(SIGN_OUT_LINE), 'rows': [{'label': t('Sign out'), 'detail': '', 'danger': True}], 'button': t('Cancel'), 'capsule': True}


def sync_now(profile, notify, run=None, use=None):
    """Sync now was pressed: asks script.trakt for its own sync. Only while Trakt is in use. Returns True when it was asked."""
    use = use_of(profile) if use is None else use
    if use != 'trakt':
        return False
    try:
        if run is None:
            import xbmc
            run = xbmc.executebuiltin
        run(SYNC_ACTION)
    except Exception:
        notify('problem', t("Couldn't start the sync"), t('Try again in a moment.'))
        return False
    trakt_settings.mark_synced(profile)
    notify('info', t('Syncing with Trakt'), t('It runs in the background.'))
    return True


def sign_out(profile, notify, addon_=None):
    """Signs out of Trakt and nothing else (Simkl stays): Trakt's saved flags come back first when it was paused, then the sign-in is cleared through script.trakt's own settings
    (`authorization` and `user`, the two its own sign-in writes; it has no sign-out action). Returns True when Trakt is signed out."""
    addon_ = addon_ or addon()
    try:
        if pause.is_paused(profile):
            pause.restore(profile, addon_)
        addon_.setSetting('authorization', '')
        addon_.setSetting('user', '')
        signed_out = not trakt_signed(addon_)
    except Exception:
        signed_out = False
    if not signed_out:
        notify('problem', t("Couldn't sign out of Trakt"), t('Try again in a moment.'))
        return False
    notify('info', t('Signed out of Trakt'), t('Simkl is untouched.'))
    return True


def tap(n, profile, choose, notify, addon_=None, run=None, trakt=None, simkl=None):
    """A row was pressed. Returns 'close' when the page should close (signed out), else ''."""
    if n == USE:
        import watch_history_choice as wc
        wc.tap(profile, wc.TRAKT, True if trakt is None else trakt, simkl_signed(profile) if simkl is None else simkl)
    elif 2 <= n <= len(SWITCHES) + 1:
        flip(profile, SWITCHES[n - 2][0], addon_)
    elif n == SYNC_NOW:
        sync_now(profile, notify, run)
    elif n == SIGN_OUT:
        if choose(sign_out_spec()) == 0 and sign_out(profile, notify, addon_):
            return 'close'
    return ''
