"""Windows only: the cards of the VPN home-network check (board 40 Design/windows-p2p-board/vpn-home-network.png, owner 2026-12-19). Pure flow; vpn_check does the reading.

question()  the stream question with a real answer (cards D, E, F): True to go on. Cancel is the first button, so the default, wherever the VPN is not confirmed.
learn()     cards A (learn the home network), B (saved), C (the VPN still looks on / the check failed): once on a fresh install, and from "Set up".
addresses() cards G and H: the saved home address next to what peers would see now, on screen only (never logged).
`show(mode, props)` is peer_window.info (-> 1..3 the pill, 4 the link, 0 back, None unavailable); `read` and `net` are vpn_check's readers, so tests need no Windows.
"""
import time

import engine_net
import vpn_check as vc
from reimagined_words import t, day_month

TONE = {True: 'ok', False: 'bad', None: 'unk'}
ICONS = 'special://skin/extras/icons/'
ICON = {'green': 'arrow-up-arrow-down.png', 'amber': 'triangle-exclamation.png', 'red': 'triangle-exclamation.png', 'blue': 'house.png'}


def _checks(props, checks):
    for n, (words, ok) in enumerate(checks[:3], 1):
        props['pe.c%d' % n], props['pe.c%d.k' % n] = words, TONE[ok]
    return props


def _card(tone, heading, body, buttons, note='', note_tone='', checks=(), link='', icon=''):
    props = {'pe.tone': tone, 'pe.icon': ICONS + (icon or ICON[tone]), 'pe.heading': heading, 'pe.body': body, 'pe.note': note, 'pe.note.tone': note_tone or tone, 'pe.link': link}
    for n, label in enumerate(buttons, 1):
        props['pe.b%d' % n] = label
    return _checks(props, list(checks))


def _engine_binding():
    try:
        import xbmcaddon
        return vc.engine_binding(xbmcaddon.Addon('plugin.video.elementum').getSetting)
    except Exception:
        return ''


def _write_engine(key, value):
    import xbmcaddon
    xbmcaddon.Addon('plugin.video.elementum').setSetting(key, value)


def reading(profile, table_fn=None, address_fn=None, binding_fn=None, write_fn=None):
    """One look at the PC now -> vc.assess(). When the VPN is on (adapter in use, address not home) and the peer engine is not bound to it, the engine is bound to the VPN adapter first
    (owner, 2026-12-19), unless the person bound it to something else themselves; a binding the app made earlier moves to a new VPN adapter."""
    home, _ = vc.load_home(profile)
    table = (table_fn or vc.adapters)()
    address = (address_fn or vc.public_address)()
    binding = (binding_fn or _engine_binding)()
    found = vc.assess(home, address, table, binding)
    # A VPN adapter carries the traffic but the home network is not saved yet (or the address check failed): the engine is still tied to the VPN, so a stream the person starts anyway
    # does not leave on another adapter (PC 2026-12-19: that stream ran with the engine listening on 0.0.0.0).
    if found['state'] in (vc.UNBOUND, vc.UNSAVED, vc.CANNOT) and found.get('vpn') and found['adapter'] and (not binding.strip() or binding.strip() in (vc.bound_by_app(profile), engine_net.LOCKED_BINDING)):
        try:
            if vc.bind_engine(write_fn or _write_engine, found['adapter']):
                vc.note_bound(profile, found['adapter'])
                found = dict(vc.assess(home, address, table, found['adapter']), vpn=True) if found['state'] == vc.UNBOUND else found
        except Exception as error:
            __import__('quiet').note('bind engine', error)
    return found


def learn(profile, show, table_fn=None, address_fn=None):
    """Cards A, B, C. -> True when the home network is saved."""
    while True:
        answer = show('info', _card('blue', t('Learn your home network'), t('Turn your VPN off for a moment. The app saves your home internet address, so before streaming from peers it can check that a VPN is hiding it.'),
                                    [t('My VPN is off'), t('Later')], note=t('Saved on this PC only. One address check online.'), note_tone='blue'))
        if answer != 1:
            return False
        state, detail = vc.learn(profile, (table_fn or vc.adapters)(), (address_fn or vc.public_address)())
        if state == 'saved':
            show('info', _card('green', t('Home network saved'), t('You can turn your VPN back on now.'), [t('Done')], icon='check.png', checks=[(t('Home address saved'), True), (t('No VPN adapter in use'), True)]))
            return True
        words = (t('The PC still sends its traffic through a VPN adapter (%s), so this is not your home address.') % detail) if state == 'still_on' else t('The PC could not check its internet address. Is it online?')
        again = show('info', _card('amber', t('Your VPN still looks on') if state == 'still_on' else t('The check did not work'), words, [t('Try again'), t('Later')],
                                   note=t('Turn the VPN off, wait a few seconds, then try again. If you skip it, you are asked next time.'), note_tone='amber'))
        if again != 1:
            return False


def addresses(profile, show, read=reading, **kw):
    """Cards G and H. -> 'forgot' when the home network was forgotten, else ''."""
    while True:
        found = read(profile, **kw)
        saved = vc.load_home(profile)
        when = day_month(time.localtime(saved[1])) if saved[1] else ''
        same = bool(found['home']) and found['home'] == found['now']
        props = _card('red' if same else 'green', t('Your addresses'), t('Checked just now.'), [t('Close'), t('Check again'), t('Forget home network')] if not same else [t('Close'), t('Check again')],
                      note=(t('Same address: peers would see your home address. Turn your VPN on.') if same else t('Different addresses: your home address is hidden.')), note_tone='red' if same else 'green',
                      checks=[found['checks'][-1]] if found['checks'] else [], icon='arrow-right-arrow-left.png')
        props.update({'pe.a1.label': t('Home (saved %s)') % when if when else t('Home'), 'pe.a1.value': found['home'] or t('Not saved'), 'pe.a1.sub': t('Your internet provider'),
                      'pe.a2.label': t('Peers would see now'), 'pe.a2.value': found['now'] or t('Could not check'), 'pe.a2.sub': (t('Same as home') if same else ('VPN · ' + found['adapter']) if found['adapter'] else '')})
        answer = show('addr', props)
        if answer == 2:
            continue
        if answer == 3 and not same:
            vc.forget_home(profile)
            return 'forgot'
        return ''


def question(profile, show, read=reading, stream=True, **kw):
    """Before peers are used (board v1.2/settings-14-p2p-mockups.html, screens 5, 9 and 11). -> True when the VPN is confirmed: no card at all. Otherwise one card says nothing
    was sent and offers Check again (or the home-network scan) and Cancel; there is no way to go on without a confirmed VPN. None when no card could be shown (the caller then
    starts nothing). Stream and download ask the same way (`stream` is kept for the callers)."""
    while True:
        found = read(profile, **kw)
        state = found['state']
        if state == vc.ON:
            return True
        if state == vc.UNSAVED:
            props = _card('amber', t('One step left'), t('Scan your home network so the app can confirm your VPN.'), [t('Scan home network'), t('Cancel')],
                          note=t('Nothing has been sent.'), note_tone='amber', checks=found['checks'])
        else:
            why = {vc.OFF: t('Your home address would be seen.'), vc.UNBOUND: t('P2P is not tied to your VPN, so your home address could be seen.')}
            props = _card('red', t('Turn on your VPN'), t('Nothing has been sent.') + ' ' + why.get(state, t('The app could not check your address.')), [t('Check again'), t('Cancel')], checks=found['checks'])
        answer = show('info', props)
        if answer is None:
            return None
        if answer != 1:
            return False
        if state == vc.UNSAVED:
            learn(profile, show)


ASKED = 'home-network-asked.json'
ASK_EVERY = 24 * 3600


def profile():
    import xbmcvfs
    return xbmcvfs.translatePath('special://profile/addon_data/service.kodi.ios.bootstrap')


def due(profile_dir, now=None):
    """True when the learn card should be offered on its own: nothing saved, and not asked in the last day (Later is answered, not nagged)."""
    import json
    import os
    if vc.load_home(profile_dir)[0]:
        return False
    try:
        with open(os.path.join(profile_dir, ASKED), encoding='utf-8') as handle:
            return (now or time.time()) - float(json.load(handle).get('at') or 0) >= ASK_EVERY
    except Exception:
        return True


def first_start(profile_dir, show, now=None):
    """The learn card on a fresh install (and again only while nothing is saved, at most once a day). -> True when it was shown."""
    import json
    import os
    if not due(profile_dir, now):
        return False
    os.makedirs(profile_dir, exist_ok=True)
    with open(os.path.join(profile_dir, ASKED), 'w', encoding='utf-8') as handle:
        json.dump({'at': now or time.time()}, handle)
    learn(profile_dir, show)
    return True
