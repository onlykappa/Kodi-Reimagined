"""The free providers are checked once by themselves after a new install and after an update (Sir, 2026-12-27), so Settings > Providers shows how they are doing.

One round per build, remembered in the app's data folder (provider-autocheck.json), so neither a crash nor an install over the same build starts it again: a
provider is written down as done before it is asked. Gently: one provider at a time through the same check the page's button uses (its rules hold: off stays off,
a resting site is not asked), a gap between two, and only while Home has been left alone and nothing plays, searches or downloads. While a VPN is on, the providers
known to refuse one are left for a later quiet moment. One that is not asked (a debrid service is signed in) or that is resting is not written off: it is asked
when the sign-in changes, or the wait ends, or at the next update. No page, no message. Python 3.8; `ops` is everything that touches Kodi."""
import json
import os
from pathlib import Path

FILE = 'provider-autocheck.json'
REFUSE_A_VPN = ('111477',)      # its site answers a VPN, hosting or datacenter address with its ban page (2026-12-26)
FIRST_WAIT = 180                # seconds after start before the first look
GAP = 60                        # seconds between two looks, so between two providers
IDLE = 120                      # seconds without a key or the mouse


def build_of(root):
    """'236-2af276af' from our build.json, '' when it cannot be told (then nothing is checked)."""
    try:
        info = json.loads((Path(root) / 'addons' / 'service.kodi.windows.bootstrap' / 'build.json').read_text(encoding='utf-8'))
        return '%s-%s' % (info['build'], info.get('commit') or '')
    except (OSError, ValueError, KeyError, TypeError):
        return ''


def _saved(profile, build):
    try:
        with open(os.path.join(profile, FILE), encoding='utf-8') as handle:
            data = json.load(handle)
        return data if data['build'] == build else {}
    except (OSError, ValueError, KeyError, TypeError):
        return {}


def asked(profile, build):
    """The providers this build's round is finished with."""
    done = _saved(profile, build).get('done')
    return [str(k) for k in done] if isinstance(done, list) else []


def passed(profile, build):
    """{provider: the sign-in state under which it was not asked}."""
    held = _saved(profile, build).get('passed')
    return dict(held) if isinstance(held, dict) else {}


def remember(profile, build, done, held):
    os.makedirs(profile, exist_ok=True)
    where = os.path.join(profile, FILE)
    with open(where + '.tmp', 'w', encoding='utf-8') as handle:
        json.dump({'build': build, 'done': done, 'passed': held}, handle)
    os.replace(where + '.tmp', where)


def step(ops, profile, build):
    """One look. -> 'finished' when nothing is left for this build, '' when nothing was sent, else the key that was asked."""
    done, held = asked(profile, build), passed(profile, build)
    left = [key for key in ops.keys() if key not in done]
    if not left:
        return 'finished'
    account = ops.account()
    left = [key for key in left if held.get(key) != account and not ops.resting(key)]
    if not left or not ops.quiet():
        return ''
    vpn = ops.vpn_on()
    for key in left:
        if vpn and key in REFUSE_A_VPN:
            continue
        held.pop(key, None)
        remember(profile, build, done + [key], held)      # first: a crash in the middle does not ask again
        if ops.check(key):
            return key
        held[key] = account                               # nothing was sent: not finished with it
        remember(profile, build, done, held)
        return ''
    return ''


class Ops(object):
    def __init__(self, xbmc, xbmcgui, profile, log):
        self.xbmc, self.home, self.profile, self.log = xbmc, xbmcgui.Window(10000), profile, log

    def keys(self):
        import hosted_providers
        return hosted_providers.KEYS

    def quiet(self):
        """Set-up is over, Home has been left alone, and nothing plays, searches or downloads."""
        import exit_page
        import hosted_transport
        import stream_wait
        return bool(not hosted_transport.setting_up(self.home, str(Path(self.profile).parents[1]))
                    and self.xbmc.getCondVisibility('Window.IsActive(home) + System.IdleTime(%d) + !Player.HasMedia' % IDLE)
                    and not stream_wait.waiting(self.xbmc, self.home)
                    and not exit_page.transfers(self.home))

    def vpn_on(self):
        import hosted_vpn
        return hosted_vpn.Ops(self.log).vpn_on()

    def account(self):
        import free_http
        return free_http.literal_sign_in(self.profile)

    def resting(self, key):
        import hosted_providers
        return bool(hosted_providers.waiting(hosted_providers.load(self.profile).get(key, {})))

    def check(self, key):
        """-> False when nothing was sent."""
        import hosted_providers
        why, record = hosted_providers.check(self.profile, key)
        self.log('Kodi Windows providers: %s checked by itself: %s' % (key, 'not asked' if why else record.get('state') or 'no result'))
        return not why


def run(xbmc, xbmcgui, monitor, root, profile, log):
    """`profile` is the app's data folder (addon_data/service.kodi.ios.bootstrap)."""
    build = build_of(root)
    if not build or monitor.waitForAbort(FIRST_WAIT):
        return
    ops = Ops(xbmc, xbmcgui, str(profile), log)
    while True:
        try:
            if step(ops, str(profile), build) == 'finished':
                return
        except Exception as error:      # noqa: BLE001 - a check nobody asked for never breaks anything
            log('Kodi Windows providers: own check stopped (%s)' % type(error).__name__)
            return
        if monitor.waitForAbort(GAP):
            return
