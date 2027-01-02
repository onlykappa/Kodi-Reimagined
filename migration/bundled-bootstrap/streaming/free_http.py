"""The one eligibility check for the free HTTP pathway (4KHDHub, the Internet Archive, Pixeldrain known links, and any file host added to it later).

The pathway runs ONLY when no debrid service is signed in AND the P2P state can be told. With P2P off it is the whole route (own_play: no torrent search, card or prompt); with P2P on (Sir, 2026-12-25) the hosted files are tried FIRST and the P2P route follows by itself when none is found. When a debrid service is signed in, or either state cannot be told,
nothing of the pathway runs: no search, no link resolving, no file check, no picker candidate, no fallback. The debrid and P2P pathways themselves are never touched by this module.
Not for unrelated playback that merely uses HTTP (One Pace, hosted playback of a saved link, subtitles, posters).

Absent is not failed: where the P2P feature does not exist (no p2p_switch module, or no saved choice) P2P is off. Where it exists but its state cannot be read, the answer is
UNKNOWN and the pathway is skipped. The same for the debrid state. Words only (`why`), never an address. No setting, no setup. Python 3.8."""
import json
import os
import threading

OK, EXCLUDED, UNKNOWN = 'eligible', 'excluded', 'unknown'


def p2p_state(profile=None):
    """'off' | 'on' | 'unknown'. A missing P2P feature, or no saved choice, is 'off'; a feature that is there but cannot be read is 'unknown'."""
    try:
        import p2p_switch
    except ImportError:
        return 'off'      # the P2P feature is not in this build: nothing can turn it on
    except Exception:       # noqa: BLE001 - a feature that fails to load is a failed read, not an absent one
        return 'unknown'
    try:
        where = p2p_switch.path(profile)
        if where and os.path.exists(where):
            with open(where, encoding='utf-8') as handle:      # the switch's own file; its on() reads a broken file as off, which this check must not
                saved = json.load(handle)
            if not isinstance(saved, dict) or not isinstance(saved.get('on'), bool):
                return 'unknown'
        return 'on' if p2p_switch.on(profile) else 'off'
    except Exception:       # noqa: BLE001
        return 'unknown'


def debrid_state(profile=None, has_debrid=None):
    """'signed_in' | 'signed_out' | 'unknown'. A caller that already holds the account state (own_play: the pool) passes it; otherwise the account store is asked."""
    if has_debrid is not None:
        return 'signed_in' if has_debrid else 'signed_out'
    try:
        import debrid_pick
        return 'signed_in' if debrid_pick.signed_in(profile) else 'signed_out'
    except Exception:       # noqa: BLE001
        return 'unknown'


def check(profile=None, has_debrid=None):
    """-> (state, why). OK for debrid signed out and a readable P2P state (off: the free route alone; on: hosted first, then P2P: see route())."""
    debrid = debrid_state(profile, has_debrid)
    if debrid == 'unknown':
        return UNKNOWN, 'debrid state unknown'
    if debrid == 'signed_in':
        return EXCLUDED, 'a debrid service is signed in'
    p2p = p2p_state(profile)
    if p2p == 'unknown':
        return UNKNOWN, 'P2P state unknown'
    return OK, ('P2P on: hosted files first' if p2p == 'on' else '')


def route(profile=None, has_debrid=None):
    """'free' (hosted files only: debrid signed out, P2P off), 'hosted_first' (debrid signed out, P2P on: hosted files, then the P2P route by itself) or '' (not this pathway)."""
    if check(profile, has_debrid)[0] != OK:
        return ''
    return 'hosted_first' if p2p_state(profile) == 'on' else 'free'


def after_debrid(profile=None, debrid_on=True):
    """-> (state, why) for the LATE entry (Sir, 2026-12-25, board settings-19): debrid is on and has really ended with nothing (own_play decides that from the pipeline's result, never
    before it), so the hosted files may be tried as the next step. OK only for debrid on (a switched-off service is the ordinary signed-out case, route() above) and a readable P2P state.
    Debrid that delivers never reaches this: nothing is asked of any site then."""
    if not debrid_on:
        return EXCLUDED, 'debrid is not on: the usual route applies'
    if p2p_state(profile) == 'unknown':
        return UNKNOWN, 'P2P state unknown'
    return OK, 'after debrid had nothing'


def eligible(profile=None, has_debrid=None):
    return check(profile, has_debrid)[0] == OK


# ---- the stricter check for the outside fallback server alone (stremio_source.py) -------------------------------------------------------

KEY_FILES = ('alldebrid.token', 'torbox.token', 'realdebrid.token', 'premiumize.token')      # where the four services keep a sign-in (debrid_token, torbox_token, more_token)
UMBRELLA_WAIT = 2.0


def data_folder(profile=None):
    """The app's own data folder, where the P2P switch and the sign-ins are saved ('' outside Kodi). `profile`: a test's folder. NOT the Kodi profile root."""
    if profile is not None:
        return str(profile)
    try:
        import xbmcvfs
        return xbmcvfs.translatePath('special://profile/addon_data/service.kodi.ios.bootstrap/')
    except Exception:       # noqa: BLE001
        return ''


def _umbrella_sign_in(wait=None):
    """'signed_in' | 'signed_out' | 'unknown': does Umbrella hold an AllDebrid or TorBox key. Kodi's settings call can block, so no answer in time is 'unknown'."""
    try:
        import xbmc
        import xbmcaddon
    except ImportError:
        return 'signed_out'      # no Kodi: there is no Umbrella
    box = {}

    def read():
        try:
            found = False
            if xbmc.getCondVisibility('System.HasAddon(plugin.video.umbrella)'):
                addon = xbmcaddon.Addon('plugin.video.umbrella')
                found = any((addon.getSetting(name) or '').strip() for name in ('alldebridtoken', 'torboxtoken'))
            box['answer'] = 'signed_in' if found else 'signed_out'
        except Exception:       # noqa: BLE001
            pass
    worker = threading.Thread(target=read, daemon=True)
    worker.start()
    worker.join(UMBRELLA_WAIT if wait is None else wait)
    return box.get('answer', 'unknown')


def literal_sign_in(profile=None):
    """'signed_in' | 'signed_out' | 'unknown', for the outside servers. All services switched off on the Accounts page counts as signed out, as it does for the free route (own_play):
    before, that route ran but its second source was never asked (iPhone log 59ac4a3a, 2026-12-29). The account modules read an unreadable key as no key, so "signed out" is believed
    only when every key file is absent, empty or read as a sign-in that is off, and Umbrella answered. A switch that cannot be read counts as on. No key ever goes to these servers."""
    try:
        import debrid_choice
        import debrid_pick
        off = debrid_choice.read(profile) == debrid_choice.OFF
        known = {s.name for s in debrid_pick.services(profile, keys=False, choose=False)}
        if known and not off:
            return 'signed_in'
        folder = data_folder(profile)
        for name in KEY_FILES if folder else ():
            if {'alldebrid.token': 'debrid'}.get(name, name.split('.')[0]) in known:
                continue      # signed in, and off
            try:
                with open(os.path.join(folder, name), 'rb') as handle:
                    if handle.read(64).strip():
                        return 'unknown'      # something is saved there that was not read as a sign-in
            except FileNotFoundError:
                continue
        umbrella = _umbrella_sign_in()
        return 'signed_out' if off and umbrella == 'signed_in' else umbrella      # its key is used through the same switch
    except Exception:       # noqa: BLE001
        return 'unknown'


def fallback_check(profile=None):
    """-> (state, why) for the outside fallback server alone (Sir, 2026-12-25: "Run only when no debrid service is signed in AND P2P is off"). Unlike check(), P2P on is excluded.
    All services switched off counts as signed out (literal_sign_in). Anything that cannot be read: not asked."""
    signed = literal_sign_in(profile)
    if signed == 'signed_in':
        return EXCLUDED, 'a debrid service is signed in'
    if signed != 'signed_out':
        return UNKNOWN, 'debrid sign-in cannot be told'
    p2p = p2p_state(profile)
    if p2p == 'on':
        return EXCLUDED, 'P2P is on'
    if p2p != 'off':
        return UNKNOWN, 'P2P state cannot be told'
    return OK, ''


def http_only_check(profile=None, after_debrid=False):
    """-> (state, why) for the outside servers that only ever name plain web files (Sootio with its HTTP sources, 111477): Sir, 2026-12-30, "hosted files needs to use all http
    sources", in place of the two decisions of 2026-12-25. P2P on or off makes no difference to them. `after_debrid`: a debrid service was asked and really had nothing (own_play decides
    that). A P2P state that cannot be read still means: not asked. No key ever goes to these servers."""
    if not after_debrid:
        signed = literal_sign_in(profile)
        if signed == 'signed_in':
            return EXCLUDED, 'a debrid service is signed in'
        if signed != 'signed_out':
            return UNKNOWN, 'debrid sign-in cannot be told'
    if p2p_state(profile) == 'unknown':
        return UNKNOWN, 'P2P state cannot be told'
    return OK, ''


def allowed(gate=None, profile=None, has_debrid=None):
    """For a direct entry point: an explicit True / False from a caller that already ran the check, else the check itself."""
    return bool(gate) if gate is not None else eligible(profile, has_debrid)
