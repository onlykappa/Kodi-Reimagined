"""Windows: the P2P cards that are not part of the P2P page (board v1.2/settings-14-p2p-mockups.html, screens 6 and 7). Words only and one choice; the windows are
peer_window's. show, run, ok and name can be given by tests."""
import os

import p2p_switch
from reimagined_words import t

HEADINGS = {True: 'P2P must be turned on to stream', False: 'P2P must be turned on to download'}      # board settings-17
NOT_SIGNED, SWITCHED_OFF = 'You are not signed in to a debrid service.', 'Your debrid service is switched off.'
ASK = ' P2P streams straight from other people. Turn it on?'
VPN_ROW = ('Use a VPN', 'Without one, others can see your internet address.')
SERVICES_PAGE = 'RunScript(service.kodi.ios.bootstrap,debrid_choose_page)'
P2P_PAGE = 'RunScript(service.kodi.ios.bootstrap,p2p_page)'


def _show(mode, props):
    import peer_window
    return peer_window.info(mode, props)


def _run(action):
    import xbmc
    xbmc.executebuiltin(action)


def _ok(heading, body):
    import xbmcgui
    xbmcgui.Dialog().ok(heading, body)


def card(tone, heading, body, buttons, rows=(), icon='triangle-exclamation.png'):
    props = {'pe.tone': tone, 'pe.icon': 'special://skin/extras/icons/' + icon, 'pe.heading': heading, 'pe.body': body}
    for n, (name, text) in enumerate(rows, 1):
        props['pe.r%d' % n], props['pe.r%d.sub' % n] = name, text
    for n, label in enumerate(buttons, 1):
        props['pe.b%d' % n] = label
    return props


def _signed():
    import debrid_pick
    return bool(debrid_pick.services(keys=False, choose=False))


def blocked(stream=False, show=_show, run=_run, ok=_ok, name=p2p_switch.debrid_name, signed=_signed, turn_on=lambda: p2p_switch.write(True)):
    """Stream or Download reached the gate while P2P may not run. With a debrid service in use one line says nothing was started; else the card of board
    settings-17. Only its Turn on P2P button flips the switch, and that starts nothing: it opens the P2P page. Not now and Back change nothing."""
    try:
        service = name()
    except Exception:
        service = ''
    if service:
        ok(t('Nothing was started'), t('P2P stays off while %s is in use. Pick another version.') % service)
        return
    try:
        has = signed()
    except Exception:
        has = False
    heading = t(HEADINGS[bool(stream)])
    body = t(SWITCHED_OFF if has else NOT_SIGNED) + ' ' + t(ASK.strip())
    answer = show('rows', card('amber', heading, body, [t('Turn on P2P'), t('Open Debrid services') if has else t('Sign in to a debrid service'), t('Not now')], ((t(VPN_ROW[0]), t(VPN_ROW[1])),)))
    if answer is None:
        ok(heading, body)
    elif answer == 1:
        turn_on()
        run(P2P_PAGE)
    elif answer == 2:
        run(SERVICES_PAGE)


# ---- the last resort (board v1.2/settings-19): debrid, then a hosted file, and nothing was found ----------------------------------------------------------------

LAST_RESORT = 'This stream is not available with a hosted file'
P2P_NEEDED = 'P2P needs to be turned on'
SERVICES = {'debrid': ('AllDebrid', 'alldebrid'), 'torbox': ('TorBox', 'torbox'), 'realdebrid': ('Real-Debrid', 'realdebrid'), 'premiumize': ('Premiumize', 'premiumize')}
LOGO = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'resources', 'logos', 'brand_%s.png')      # this add-on's own, wherever it is installed
SWITCH_OFF_PAGE = 'RunScript(service.kodi.ios.bootstrap,p2p_page,switchoff)'


class Last(object):
    """What the last-resort card asks of the app. Tests give their own."""
    def state(self):
        return p2p_switch.state()

    def signed(self):
        """The ids of every signed-in debrid service, switched on or not."""
        import debrid_pick
        return [s.name for s in debrid_pick.services(keys=False, choose=False) if s.name in SERVICES]

    def current(self):
        """The id of the debrid service in use, '' when none is."""
        import debrid_pick
        for service in debrid_pick.services(keys=False):
            return service.name
        return ''

    def use(self, service):
        import debrid_choice
        return debrid_choice.write(service)

    def remember(self, values):
        import p2p_waiting
        p2p_waiting.remember(values)

    def line(self, text):
        """What the next card says under Finding sources."""
        import stream_quality
        import xbmcgui
        xbmcgui.Window(10000).setProperty(stream_quality.CARD_LINE, text)

    def run(self, action):
        _run(action)

    def sheet(self, values):
        """A card of its own, for a play that had none."""
        import own_play
        import stream_quality
        art, meta = own_play.page_art(values, cached_only=True)
        sheet = stream_quality.Sheet([], str(values.get('title') or ''), stream_quality.sub_line(values), art, meta=meta)
        poster = str(art.get('poster') or '')
        if not poster or poster.startswith('http'):      # no saved picture yet: the card opens now, the picture follows
            own_play.art_later(sheet, values)
        return sheet


def ask_stream(values, sheet, ready, confirm, ops=None, done=lambda: None, shown=lambda: None):
    """Board p2p-ask-01, screen 1: no hosted file, P2P is on, and nothing has been sent -> 'yes', 'always' (and the switch Ask before streaming goes off), 'services', 'vpn', 'no'.
    ready(): is the VPN confirmed right now? confirm(): the VPN message of settings-19 screen 5A -> confirmed now? "P2P is ready" is never said without one of them.
    done answers Kodi and shown says a card of ours did; both only before the Debrid services page opens."""
    import p2p_ask
    ops = ops or Last()
    if sheet.cancelled():
        return 'no'
    if not (ready() or confirm()):
        return 'vpn'
    try:
        signed = ops.signed()
    except Exception:
        signed = []
    answer = sheet.message(t('No hosted file found'), t('You can stream with P2P instead.'),
                           [t('Stream with P2P'), t('Stream and don\u2019t ask again'), t('Debrid services') if signed else t('Sign in to a debrid service'), t('Not now')],
                           size='p', ready=t('P2P is ready'))
    if answer in (1, 2):
        if answer == 2:
            p2p_ask.write(False)
        p2p_ask.yes(values)
        sheet.search_again(t('Through P2P'))
        return 'yes' if answer == 1 else 'always'
    if answer == 3:
        shown()
        done()
        ops.run(SERVICES_PAGE)
        return 'services'
    return 'no'


def ended(kind, why):
    """Did this pipeline result (Result.kind, Result.why) end with nothing to play? Not a cancel, not a play, not P2P finding nobody, not a fault of the app."""
    if why in ('no_peers', 'error'):
        return False
    return kind in ('none', 'failed') or (kind == 'no_service' and why in ('slow_fetch', 'only_uncached', 'service_refused', 'vpn_blocked'))


def nothing_found(values, sheet, done, ops, shown=lambda: None):
    """Screen 5B: the approved No sources found words, on the quality card."""
    import p2p_waiting
    done()
    own = sheet is None
    if own:
        sheet = ops.sheet(values)
    try:
        shown()
        if sheet.message(t('No sources found'), t('Nothing matched this title right now. Try again later.'), [t('Try again'), t('Close')]) == 1:
            ops.run('PlayMedia(%s)' % p2p_waiting.url(dict(values)))
    finally:
        if own:
            sheet.close()
    return True


VPN_HEADS = ('Turn on your VPN', 'One step left')


class OnCard(object):
    """peer_window.info for a stream's VPN question (screen 5A): those two messages stand on the quality card; every other card, or a run with no quality card, is the
    pop-up as before. close() when the question is answered."""
    def __init__(self, popup, again=None):
        self.popup, self.again, self.sheet = popup, again, None

    def __call__(self, mode, props):
        heading = props.get('pe.heading', '')
        if heading in [t(x) for x in VPN_HEADS]:
            if self.sheet is None:
                if self.again is None:
                    import stream_quality
                    self.again = stream_quality.again
                self.sheet = self.again()
            if self.sheet is not None:
                answer = self.sheet.message(heading, props.get('pe.body', ''), [x for x in (props.get('pe.b1'), props.get('pe.b2')) if x])
                if answer != 1:
                    self.close()
                return answer
        self.close()
        return self.popup(mode, props)

    def close(self):
        if self.sheet is not None:
            self.sheet.close()
            self.sheet = None


def last_resort(values, result, sheet=None, done=lambda: None, ops=None, debrid_only=False, shown=lambda: None):
    """Nothing was found with debrid or as a hosted file: the quality card says so and offers the next step -> True (`done` answered Kodi first). False, with nothing done,
    when it does not apply: the result did not end with nothing, or the person cancelled. With P2P on the card only says No sources found, with Try again and Close.
    shown: called once our card is there to carry the answer (held_back.py then closes Kodi's own box); not called when no card opens.
    values: own_play.params() of the request. result: own_pipeline.Result. sheet: the open quality card (stream_quality.Sheet), or None. debrid_only: only when a debrid
    service is in use (the branch without hosted files, where the other cases still take the torrent route)."""
    ops = ops or Last()
    why = str(getattr(result, 'why', '') or '')
    if sheet is not None and sheet.cancelled():
        return False
    if ops.state() == p2p_switch.ON:      # P2P followed by itself and found nothing too (screen 5B): no second offer
        if result.kind != 'none':
            return False
        return nothing_found(values, sheet, done, ops, shown)
    if not ended(result.kind, why):
        return False
    if debrid_only and not ops.current():
        return False
    import p2p_waiting
    done()
    values = dict(values)
    ops.remember(values)
    signed, current = ops.signed(), ops.current()
    tried = [x for x in str(values.get('tried') or '').split(',') if x in SERVICES]
    if current and current not in tried:
        tried.append(current)
    others = [x for x in SERVICES if x in signed and x not in tried]
    own = sheet is None
    if own:
        sheet = ops.sheet(values)
    name = lambda x: SERVICES[x][0]
    try:
        shown()
        while True:
            no_p2p = getattr(result, 'empty', False)      # not one torrent was found: P2P has nothing to play either
            phone = not p2p_switch.windows()      # approved board mobile-02: the same card, and no P2P choice anywhere
            if current:      # debrid is on: P2P needs it off first
                body = t('Nothing was found with %s or as a hosted file.') % ', '.join(name(x) for x in tried)
                if not phone and (others or not no_p2p):
                    body += ' ' + (t('You can try %s.') % name(others[0]) if len(others) == 1 else t('You can try another debrid service.') if others else t('P2P is the last way.'))
                first = [('one', t('Try %s') % name(others[0]))] if len(others) == 1 else [('list', t('Try another debrid service'))] if others else []
                choices = first + ([] if phone or no_p2p else [('off', t('Switch off debrid and use P2P'))]) + [('close', t('Not now'))]
            else:
                body = t('Pick another stream.') if phone else t('No hosted file was found. Turn on P2P to stream with it. A VPN is needed.')
                choices = ([] if phone else [('p2p', t('Open P2P settings'))]) + [('services', t('Debrid services') if signed else t('Sign in to a debrid service')), ('close', t('Not now'))]
            labels = [label for _, label in choices]
            if current:
                answer = sheet.message(t(LAST_RESORT), body, labels, **({} if phone else {'ring': len(labels)}))      # board windows-17: a card that leads to P2P starts on Not now
            elif phone:
                answer = sheet.message(t('No hosted file found'), body, labels)
            else:
                answer = sheet.message(t(P2P_NEEDED), body, labels, size='p', ring=len(labels))      # board p2p-ask-01, screen 2
            action = choices[answer - 1][0] if 0 < answer <= len(choices) else 'close'
            picked = others[0] if action == 'one' else ''
            if action == 'list':
                row = sheet.service_list(t('Try another debrid service'), t('%s found nothing') % name(current), [(name(x), LOGO % SERVICES[x][1]) for x in others[:3]], t('Cancel'))
                if not row:
                    if sheet.cancelled():
                        break
                    continue
                picked = others[row - 1]
            if picked:
                if ops.use(picked):
                    ops.line(t('%s is now in use') % name(picked))
                    sheet.search_again(t('%s is now in use') % name(picked))
                    sheet.expect_card()
                    ops.run('PlayMedia(%s)' % p2p_waiting.url(dict(values, tried=','.join(tried), no_hosted='1')))
                    sheet.wait_for_card()      # this card stays until the new one covers it
            elif action == 'off':
                ops.run(SWITCH_OFF_PAGE)
            elif action == 'p2p':
                ops.run(P2P_PAGE)
            elif action == 'services':
                ops.run(SERVICES_PAGE)
            break
    finally:
        if own:
            sheet.close()
    return True
