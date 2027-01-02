"""Gathers what the Settings setup card needs (setup_items.py) from the running app: AllDebrid, Google Drive, Trakt, iOS notification permission.
Everything reads local state only; no network. The rig can force states with the Home property KodiIOS.SetupSample ("drive:attention,trakt:done")."""
import accounts
import setup_items
from reimagined_words import english, t

SAMPLE = 'KodiIOS.SetupSample'
SNOOZED = 'KodiIOS.SetupSnoozed'      # keys the person chose "Remind me later" for; a window property, so it lasts until the app is closed
VALID = (setup_items.TODO, setup_items.DONE, setup_items.ATTENTION, setup_items.SUBSCRIBE, setup_items.UNKNOWN)


def sample_states(text):
    """{'drive': 'attention', ...} from "drive:attention,trakt:done"; unknown keys and states are ignored."""
    out = {}
    for part in str(text or '').replace(';', ',').split(','):
        key, _, state = part.strip().partition(':')
        if key in [i[0] for i in setup_items.items()] and state in VALID:
            out[key] = state
    return out


def snoozed(text):
    return {k for k in str(text or '').split(',') if k}


def snooze(text, key):
    return ','.join(sorted(snoozed(text) | {key}))


HELPER_TRAKT = 'script.module.tmdbhelper.sync.trakt'


def trakt_state(xbmc, xbmcaddon):
    """(signed in to Trakt through any of Trakt, Elementum or TMDb Helper, one of those add-ons is installed). Local state only."""
    def reader(addon):
        try:
            a = xbmcaddon.Addon(addon)
        except Exception:
            return lambda key: ''

        def get(key):
            try:
                return a.getSetting(key)
            except Exception:
                return ''
        return get
    by_key = {s['key']: s for s in list(accounts.SERVICES) + list(accounts.TRAKT_HELPERS)}
    trakt = present = False
    for key in ('trakt', 'elementum', 'tmdb'):
        service = by_key.get(key)
        if service is None:
            continue
        if xbmc.getCondVisibility('System.HasAddon(%s)' % service['addon']):
            present = True
            read = reader(service['addon'])
            if key == 'tmdb' and xbmc.getCondVisibility('System.HasAddon(%s)' % HELPER_TRAKT):
                moved = reader(HELPER_TRAKT)       # it keeps the sign-in since TMDb Helper 6.22; until it took it over, TMDb Helper's own setting still counts
                if moved('credentials_migrated') == 'true':
                    read = lambda key, moved=moved: moved('token') if key == 'trakt_token' else ''  # noqa: E731
            if accounts.status(service, True, read)['signed']:
                trakt = True
    return trakt, present


def simkl_ready():
    """True when this build can sign in to Simkl (a client id is set), so the Watch history step is worth offering even without the Trakt add-on."""
    try:
        import simkl_api
        return bool(simkl_api.client_id())
    except Exception:
        return False


def gather(xbmc, xbmcgui, xbmcaddon, xbmcvfs, drive_accounts, own_signed):
    """{key: state} for setup_items.ITEMS. drive_accounts() and own_signed() are the same readers the Accounts page uses."""
    home = xbmcgui.Window(10000)

    drive = 'none'
    accts = drive_accounts()
    if accts:
        drive = 'refused' if accounts.refused(home.getProperty('KodiIOS.DriveSignedOut'), accts) else 'signed'
    trakt, present = trakt_state(xbmc, xbmcaddon)
    import native_notify
    states = setup_items.states_from(bool(own_signed('alldebrid') or own_signed('torbox') or own_signed('realdebrid') or own_signed('premiumize')), drive, trakt, native_notify.status(), installed_trakt=present,
                                     alldebrid_refused=bool(alldebrid_refused(xbmcvfs)), alldebrid_unpaid=alldebrid_unpaid(xbmcvfs),
                                     simkl_signed=bool(own_signed('simkl')), simkl_ready=simkl_ready())
    if setup_items.on_windows():   # the PC's two extra steps, read the way its Set up Kodi sheet reads them (onboarding.py)
        profile = xbmcvfs.translatePath('special://profile/addon_data/service.kodi.ios.bootstrap/')
        states.update(windows_states(profile))
    states.update(sample_states(home.getProperty(SAMPLE)))
    return states


def windows_states(profile):
    """{'home': done once the home network is saved, 'subtitles': done once a subtitle key is saved, else left out}."""
    out = {}
    try:
        import vpn_check
        out['home'] = setup_items.DONE if vpn_check.load_home(profile.rstrip('/\\'))[0] else setup_items.TODO
    except Exception:
        out['home'] = setup_items.TODO
    try:
        import subtitle_sources
        if any(subtitle_sources.load_keys(profile).values()):      # without a key subtitles still come, so it is never left to do
            out['subtitles'] = setup_items.DONE
    except Exception:
        pass
    return out


def alldebrid_was_paid(xbmcvfs):
    try:
        import json
        import os
        import debrid_account
        import source_health
        path = os.path.join(xbmcvfs.translatePath('special://profile/addon_data/service.kodi.ios.bootstrap/'), source_health.NAME)
        with open(path, encoding='utf-8') as handle:
            return debrid_account.was_paid(json.load(handle))
    except Exception:
        return False


def alldebrid_unpaid(xbmcvfs):
    """True when AllDebrid said the signed-in account has no active subscription (the shared source-health file)."""
    try:
        import json
        import os
        import debrid_account
        import source_health
        path = os.path.join(xbmcvfs.translatePath('special://profile/addon_data/service.kodi.ios.bootstrap/'), source_health.NAME)
        with open(path, encoding='utf-8') as handle:
            return debrid_account.unpaid(json.load(handle))
    except Exception:
        return False


def alldebrid_refused(xbmcvfs):
    """The AUTH code AllDebrid last refused the saved sign-in with (the shared source-health file), else ''."""
    try:
        import json
        import os
        import debrid_account
        import source_health
        path = os.path.join(xbmcvfs.translatePath('special://profile/addon_data/service.kodi.ios.bootstrap/'), source_health.NAME)
        with open(path, encoding='utf-8') as handle:
            return debrid_account.auth_problem(json.load(handle))
    except Exception:
        return ''


def _health_data(xbmcvfs):
    import json
    import os
    import source_health
    path = os.path.join(xbmcvfs.translatePath('special://profile/addon_data/service.kodi.ios.bootstrap/'), source_health.NAME)
    with open(path, encoding='utf-8') as handle:
        return json.load(handle)


def torbox_refused(xbmcvfs):
    """The code TorBox last refused the saved key with (the shared source-health file), else ''."""
    try:
        import torbox_account
        return torbox_account.auth_problem(_health_data(xbmcvfs))
    except Exception:
        return ''


def torbox_unpaid(xbmcvfs):
    """True when TorBox said the signed-in account is on the free plan."""
    try:
        import torbox_account
        return torbox_account.unpaid(_health_data(xbmcvfs))
    except Exception:
        return False


def debrid_advice_now(xbmcvfs):
    """The banner debrid_advice suggests right now, or None."""
    try:
        import debrid_advice
        return debrid_advice.advise(_health_data(xbmcvfs), {'alldebrid': own_signed('alldebrid'), 'torbox': own_signed('torbox')})
    except Exception:
        return None


def verify_torbox(request=None, log=None):
    """Ask TorBox once whether it still accepts the saved key (torbox_account.verify), like verify_alldebrid."""
    try:
        import torbox_account
        import torbox_token
        token = torbox_token.get()
        if not token:
            return False
        answer = torbox_account.verify(token, torbox_account.shared_health(), *([request] if request else []))
        if log:
            log('TorBox check: %s%s' % (torbox_account.verify.last or ('accepted' if answer else 'no answer'), (', subscription ' + torbox_account.verify.account) if answer and torbox_account.verify.account else ''))
        return answer
    except Exception as error:
        if log:
            log('TorBox check: failed (%s)' % type(error).__name__)
        return False


def verify_alldebrid(request=None, log=None):
    """Ask AllDebrid once whether it still accepts the saved key (debrid_account.verify); what it says reaches the setup card and Accounts through the shared source-health file."""
    try:
        import debrid_account
        import debrid_token
        token = debrid_token.get()
        if not token:
            if log:
                log('AllDebrid check: no key saved')
            return None
        answer = debrid_account.verify(token, debrid_account.shared_health(), **({'request': request} if request else {}))
        if log:
            log('AllDebrid check: %s%s' % (debrid_account.verify.last or ('accepted' if answer else 'no answer'), (', subscription ' + debrid_account.verify.account) if answer and debrid_account.verify.account else ''))
        return answer
    except Exception as error:
        if log:
            log('AllDebrid check: failed (%s)' % type(error).__name__)
        return None


def drive_accounts(xbmcaddon, xbmcvfs):
    try:
        import pinned_addons
        pinned_addons.use_clouddrive(xbmcaddon, xbmcvfs)
        from clouddrive.common.account import AccountManager
        store = AccountManager(xbmcvfs.translatePath(xbmcaddon.Addon('plugin.googledrive').getAddonInfo('profile')))
        return list((store.get_accounts() or {}).values())
    except Exception:
        return []


def own_signed(key):
    try:
        if key == 'torbox':
            import torbox_token
            return torbox_token.has()
        if key in ('realdebrid', 'premiumize', 'simkl'):    # Version 1.1: the app's own sign-in file (more_token)
            import more_token
            return more_token.has(key)
        import debrid_token
        return debrid_token.has()
    except Exception:
        return False


def loop(xbmc, xbmcgui, xbmcaddon, xbmcvfs, monitor, time_source=None):
    """Keeps the KodiIOS.Setup* Home properties current: every 3 s, every second while a DONE row counts down. Returns when Kodi closes."""
    import time
    clock = time_source or time.monotonic
    home = xbmcgui.Window(10000)
    if home.getProperty('KodiIOS.SetupLoop'):   # one loop only (the service, or the rig's setup_open loop)
        return
    home.setProperty('KodiIOS.SetupLoop', 'true')
    tracker = setup_items.Tracker()
    shown = {}
    import setup_banner
    banner_done = False
    verify_at = clock() + 15   # AllDebrid is asked once soon after start, then every half hour
    while True:
        if clock() >= verify_at:
            verify_at = clock() + 1800
            verify_alldebrid(log=lambda text: xbmc.log('Kodi iOS ' + text, xbmc.LOGINFO))
            verify_torbox(log=lambda text: xbmc.log('Kodi iOS ' + text, xbmc.LOGINFO))
        try:
            states = gather(xbmc, xbmcgui, xbmcaddon, xbmcvfs, lambda: drive_accounts(xbmcaddon, xbmcvfs), own_signed)
            props = tracker.update(states, clock(), snoozed(home.getProperty(SNOOZED)))
            if not banner_done and props.get('KodiIOS.SetupV'):   # once per app start: the first look at the card
                banner_done = True
                import time as _time
                profile = xbmcvfs.translatePath('special://profile/addon_data/service.kodi.ios.bootstrap/')
                if _time.time() >= setup_banner.hidden_until(profile):
                    rows = [{'key': props['KodiIOS.Setup.%d.key' % n], 'kind': props['KodiIOS.Setup.%d.kind' % n], 'action': props['KodiIOS.Setup.%d.action' % n], 'tag': props['KodiIOS.Setup.%d.tag' % n]}
                            for n in range(1, setup_items.max_rows() + 1) if props.get('KodiIOS.Setup.%d.kind' % n)]
                    chosen = setup_banner.pick(rows)
                    if chosen is None:     # nothing needs the person again: suggest the other debrid service when the one they use is not working
                        chosen = debrid_advice_now(xbmcvfs)
                    if chosen and chosen['key'] == 'alldebrid' and english(chosen['title']).startswith('Your AllDebrid') and not alldebrid_was_paid(xbmcvfs):
                        chosen.update(title=t('AllDebrid needs a subscription'), sub=t('Without one, Kodi uses torrents. Use a VPN.'))   # a free account, not an ended trial
                    props.update(setup_banner.properties(chosen))
            for key, value in props.items():
                if shown.get(key) != value:
                    home.setProperty(key, value)
                    shown[key] = value
        except Exception as error:
            xbmc.log('Kodi iOS setup card: %s' % type(error).__name__, xbmc.LOGWARNING)
        if monitor.waitForAbort(1 if tracker.waiting() else 3):
            return
