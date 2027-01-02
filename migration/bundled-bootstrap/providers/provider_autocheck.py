"""The free providers are checked once by themselves after a new install and after an update (Sir, 2026-12-27), so Settings > Providers shows how they are doing.

One round per build, remembered in the app's data folder (provider-autocheck.json), so neither a crash nor an install over the same build starts it again: a
provider is written down as done before it is asked. Gently: one provider at a time through the same check the page's button uses (its rules hold: off stays off,
a resting site is not asked), a gap between two, and only while Home has been left alone and nothing plays, searches or downloads. While a VPN is on, the providers
known to refuse one are left for a later quiet moment. One that is not asked (a debrid service is signed in) or that is resting is not written off: it is asked
when the sign-in changes, or the wait ends, or at the next update. No page, no message. Python 3.8; `ops` is everything that touches Kodi. One loop for the PC and the phone (`phone` in Ops and run).

The same loop then stays on for the quiet repair (self_repair.py, part 4 of the repair system): under the same rules of when, never in a look that already asked."""
import json
import os
from pathlib import Path
from file_lock import replace as atomic_replace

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
    atomic_replace(where + '.tmp', where)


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
    def __init__(self, xbmc, xbmcgui, profile, log, phone=False):
        self.xbmc, self.home, self.profile, self.log, self.phone = xbmc, xbmcgui.Window(10000), profile, log, phone

    def keys(self):
        import hosted_providers
        return hosted_providers.KEYS

    def quiet(self):
        """Set-up is over, Home has been left alone, and nothing plays, searches or downloads."""
        import check_mark
        import hosted_transport
        if check_mark.running(self.home) or hosted_transport.setting_up(self.home, str(Path(self.profile).parents[1])):      # a check left running from the Providers page goes first
            return False
        if not self.xbmc.getCondVisibility('Window.IsActive(home) + System.IdleTime(%d) + !Player.HasMedia' % IDLE):
            return False
        if self.phone:      # a phone's search card is a dialog over Home; its transfers are what the bell counts
            return not (self.xbmc.getCondVisibility('System.HasActiveModalDialog') or self.home.getProperty('Notices.Active'))
        import exit_page
        import stream_wait
        return bool(not stream_wait.waiting(self.xbmc, self.home) and not exit_page.transfers(self.home))

    def vpn_on(self):
        import hosted_vpn
        return hosted_vpn.Ops(self.log, phone=self.phone).vpn_on()

    def account(self):
        import free_http
        return free_http.literal_sign_in(self.profile)

    def resting(self, key):
        import hosted_providers
        return bool(hosted_providers.waiting(hosted_providers.load(self.profile).get(key, {}))) or not hosted_providers.room_for_own_check(self.profile, key)

    def mend(self):
        import reader_rules
        import self_repair
        root = str(Path(self.profile).parents[1])
        if not getattr(self, 'recovered', False):
            self.recovered = True
            reader_rules.recover(self.profile)      # a rule test that hung Kodi last time is never run again
        if self.quiet():
            reader_rules.tick(self.profile, root, self.log)
        self_repair.step(root, self.quiet, self.log)

    def check(self, key):
        """-> False when nothing was sent."""
        import hosted_providers
        why, record = hosted_providers.check(self.profile, key)
        if not why:
            import check_verdict
            import provider_results      # a silent site is judged by what the others answered lately, like a check from the page
            record = provider_results.conclude(str(Path(self.profile).parents[1]), [('hosted', key)],
                                               log=lambda k, r: self.log(check_verdict.line(k, r))).get(('hosted', key)) or record
        self.log('Kodi providers: %s checked by itself: %s' % (key, 'not asked' if why else record.get('state') or 'no result'))
        return not why


def run(xbmc, xbmcgui, monitor, root, profile, log, build='', starter=''):
    """`profile` is the app's data folder (addon_data/service.kodi.ios.bootstrap). A phone gives its `build` and where the `starter` results are (its add-on is inside the app)."""
    try:      # the results that came with the build (provider_starter.py): only where there is nothing of our own
        import provider_starter
        provider_starter.take(os.path.normpath(os.path.join(str(profile), '..', '..')),
                              starter or str(Path(root) / 'addons' / 'service.kodi.ios.bootstrap' / provider_starter.FILE))
    except Exception as error:      # noqa: BLE001
        log('Kodi providers: starter results not read (%s)' % type(error).__name__)
    phone, build = bool(build), build or build_of(root)
    if not build or monitor.waitForAbort(FIRST_WAIT):
        return
    ops = Ops(xbmc, xbmcgui, str(profile), log, phone)
    finished = False
    while True:
        try:
            sent = '' if finished else step(ops, str(profile), build)
            finished = finished or sent == 'finished'
            if sent in ('', 'finished'):        # the round asked nothing in this look
                ops.mend()
        except Exception as error:      # noqa: BLE001 - a check nobody asked for never breaks anything
            log('Kodi providers: own check stopped (%s)' % type(error).__name__)
            return
        if monitor.waitForAbort(GAP):
            return
