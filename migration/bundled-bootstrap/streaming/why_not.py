"""When nothing plays, the quality card says the one reason, with at most two buttons (approved boards v1.5/mobile-17 for the phones, v1.5/windows-17 for the PC: the same reasons and words).

A reason is said only when the app is sure of it. When several are true the first of ORDER is said: no internet; (the VPN card, own_play's own); the sign-in; the service's own no; what
happened to the file; the service is switched off. Nothing sure: the caller goes on to the cards it already had ("nothing found"), or to unknown() when something was found and did not start.
"The service" is always the one the person is signed in to and uses, with its own name and logo."""
from reimagined_words import t

ORDER = ('offline', 'signin', 'says', 'pause', 'refused', 'fetching', 'packs', 'heavy', 'off')
SIGN_IN = {'debrid': ('AUTH_BAD_APIKEY', 'AUTH_MISSING_APIKEY'), 'torbox': ('BAD_TOKEN', 'NO_AUTH'), 'realdebrid': (8,), 'premiumize': ('authentication_failed',)}      # the saved sign-in itself is not accepted
SPENT = {'torbox': ('DAILY_BANDWIDTH_LIMIT_EXCEEDED',), 'realdebrid': (23,)}      # today's traffic is used up
# The service's own no about the account, whose words the service's module already has. Not here: a no about one file, a busy server, AllDebrid refusing a VPN (its own card).
ACCOUNT = {'debrid': ('MUST_BE_PREMIUM', 'MAGNET_MUST_BE_PREMIUM', 'FREE_TRIAL_LIMIT_REACHED', 'AUTH_USER_BANNED', 'ACCOUNT_INVALID', 'MAGNET_TOO_MANY_ACTIVE', 'MAGNET_TOO_MANY', 'LINK_TOO_MANY_DOWNLOADS'),
           'torbox': ('PLAN_RESTRICTED_FEATURE', 'MONTHLY_LIMIT', 'COOLDOWN_LIMIT', 'ACTIVE_LIMIT'), 'realdebrid': (9, 14, 15, 20, 21, 36),
           'premiumize': ('permission_denied', 'account_limit_reached', 'service_limit_reached')}
HOSTS = (('api.themoviedb.org', 443), ('1.1.1.1', 443))


def offline(connect=None, seconds=2.5):
    """Is there no internet at all? Only when two unrelated places cannot be reached. Connections are opened and closed; nothing is sent."""
    import socket
    for address in HOSTS:
        try:
            (connect or socket.create_connection)(address, seconds).close()
            return False
        except OSError:
            continue
    return True


def service_of(error):
    """The debrid service an error came from ('' when it is not one's own no)."""
    if type(error).__name__ != 'Problem' or getattr(error, 'code', None) is None:
        return ''
    return str(getattr(error, 'service', '') or '') or {'alldebrid': 'debrid', 'torbox': 'torbox'}.get(type(error).__module__.rpartition('.')[2], '')


def of_service(errors, current):
    """{'signin': service} / {'says': service, 'said': words} from what the services answered in this play. Only the service in use counts, and only its last no."""
    for error in reversed(list(errors or ())):
        service, code = service_of(error), getattr(error, 'code', None)
        if not service or (current and service != current):
            continue
        if code in SIGN_IN.get(service, ()):
            return {'signin': service}
        if code in SPENT.get(service, ()):
            return {'says': service, 'said': t('Today\u2019s traffic is used up. Try again tomorrow.')}
        if code in ACCOUNT.get(service, ()) and str(error):
            return {'says': service, 'said': str(error)}
    return {}


def of_file(stopped):
    """{'pause': minutes} / {'refused': True} from open_hosted's notes [(why, seconds)] about each file it tried. Any file that only asked for a pause is worth waiting for."""
    waits = [seconds for why, seconds in stopped or () if why == 'limited' and seconds > 0]
    if waits:
        return {'pause': max(1, int((min(waits) + 59) // 60))}
    if stopped and all(str(why).split(' ')[-1] in ('401', '403', '451') for why, _ in stopped):
        return {'refused': True}
    return {}


def first(facts):
    """The reason to say, or ''."""
    return next((key for key in ORDER if facts.get(key)), '')


def words(key, facts, others=(), names=None):
    """-> (heading, body, [(action, label)], the service whose logo stands on the card or ''). others: signed-in services that were not tried yet."""
    name = lambda service: (names or _names()).get(service, '')
    close = ('close', t('Close'))
    more = [('another', t('Try another'))] if others else []
    if key == 'offline':
        return t('No internet connection'), t('Check your connection, then try again.'), [('again', t('Try again')), close], ''
    if key == 'signin':
        return t('Sign in to %s again') % name(facts[key]), t('Your sign-in has run out.'), [('services', t('Debrid services')), close], facts[key]
    if key == 'says':
        return t('%s says no') % name(facts[key]), facts.get('said') or '', more + [close], facts[key]
    if key == 'pause':
        minutes = facts[key]
        return t('The site wants a short break'), t('Try again in about %d minutes.') % minutes if minutes > 1 else t('Try again in about a minute.'), more + [close], ''
    if key == 'refused':
        return t('The site won\u2019t give us the file'), t('It was found, but the site refused it.'), more + [close], ''
    if key == 'fetching':
        return (t('%s is still fetching it') % name(facts[key]), t('It isn\u2019t ready yet.'),
                [('wait', t('Keep waiting'))] + ([('choose', t('Try another'))] if facts.get('choices', 0) > 1 else [close]), facts[key])
    if key == 'packs':
        return t('Only whole seasons were found'), (t('A whole season can\u2019t be streamed, but you can download it.') if _pc() else t('Phones can\u2019t stream a whole season, but you can download it.')), [('download', t('Download')), close], ''
    if key == 'heavy':
        needs, have = facts[key]
        return t('This file is too big for your internet'), t('It needs about %d Mbit/s. You have about %d.') % (needs, have), [('choose', t('Play a smaller one')), close], ''
    if key == 'off':
        return t('Nothing found while %s is off') % name(facts[key]), t('Switch it on and it gets asked too.'), [('services', t('Debrid services')), close], facts[key]
    return t('It didn\u2019t start'), t('We don\u2019t know why.'), [('report', t('Report a problem')), close], ''


def _pc():
    import p2p_switch
    return p2p_switch.windows()


def _names():
    import p2p_cards
    return {key: value[0] for key, value in p2p_cards.SERVICES.items()}


def _logo(service):
    import p2p_cards
    return p2p_cards.LOGO % p2p_cards.SERVICES[service][1] if service in p2p_cards.SERVICES else ''


def of_play(result, errors, stopped, scans, ops, tried=()):
    """What is known for sure about a play that ended without a picture -> (facts, the signed-in services still to try)."""
    why, facts = str(getattr(result, 'why', '') or ''), {}
    signed, current = ops.signed(), ops.current()
    facts.update(of_service(errors, current))
    facts.update(of_file(stopped))
    if why == 'slow_fetch' and current:
        facts['fetching'], facts['choices'] = current, len(getattr(result, 'candidates', None) or ())
    if any(getattr(scan, 'outcome', None) and scan.outcome.get('only_packs') for scan in scans):      # filled by hosted_sources once ChatGPT's work is joined
        facts['packs'] = True
    if not current and signed and result.kind == 'none':
        facts['off'] = signed[0]
    return facts, [x for x in signed if x != current and x not in tried]


def say(key, facts, values, sheet, ops, done=lambda: None, shown=lambda: None, others=(), again=None):
    """Put the reason on the quality card (opened for it when there was none) and do what was tapped -> the action. done answers Kodi first; shown says a card of ours carries the answer.
    again: what Try again does instead of starting the stream anew (a download, a live channel)."""
    import p2p_waiting
    done()
    own = sheet is None
    if own:
        sheet = ops.sheet(values)
    try:
        shown()
        heading, body, choices, service = words(key, facts, others)
        answer = sheet.message(heading, body, [label for _, label in choices], logo=_logo(service))
        action = choices[answer - 1][0] if 0 < answer <= len(choices) else 'close'
        clean = {k: v for k, v in dict(values).items() if k not in ('wait_for', 'choose')}
        if action == 'services':
            ops.run('RunScript(service.kodi.ios.bootstrap,debrid_choose_page)')
        elif action == 'report':
            ops.run('RunScript(service.kodi.windows.bootstrap,report)' if _pc() else 'RunScript(service.kodi.ios.bootstrap,report_page)')
        elif action == 'again' and again is not None:
            again()
        elif action in ('again', 'wait', 'choose', 'another', 'download'):
            line = ''
            if action == 'wait' and facts.get('quality'):
                clean['wait_for'] = facts['quality']      # the same quality, without asking for it again
            elif action == 'choose':
                clean['choose'] = '1'      # the quality is asked, also where one is kept for the season
            elif action == 'another':
                if not ops.use(others[0]):
                    return 'close'
                line = t('%s is now in use') % _names()[others[0]]
                clean['tried'] = ','.join([x for x in str(clean.get('tried') or '').split(',') if x] + [x for x in [facts.get('says')] if x])
                ops.line(line)
            sheet.search_again(line)
            sheet.expect_card()
            ops.run('PlayMedia(%s)' % p2p_waiting.url({k: v for k, v in clean.items() if v not in ('', None)}))
            sheet.wait_for_card()      # this card stays until the new one covers it
        return action
    finally:
        if own:
            sheet.close()


# ---- live channels ----------------------------------------------------------------------------------------------------------------------------------------------

def live_reason(urls, net=offline, ask=None):
    """'offline', 'refused' (every address answered with a refusal) or ''."""
    if net():
        return 'offline'
    answers = [(ask or status)(url) for url in list(urls)[:3]]
    return 'refused' if answers and all(code in (401, 403, 451) for code in answers) else ''


def status(url, seconds=3):
    """The HTTP answer of a channel's address (0: none). Only the answer's first line is read."""
    import urllib.error
    import web_name
    address, _, extra = str(url).partition('|')
    if not address.startswith(('http://', 'https://')):
        return 0
    import urllib.parse
    headers = dict(urllib.parse.parse_qsl(extra))      # the list's own; without a name in it web_name puts ours
    try:
        with web_name.urlopen(web_name.request(address, headers=headers), timeout=seconds) as answer:
            return answer.status
    except urllib.error.HTTPError as error:
        return error.code
    except Exception:      # noqa: BLE001
        return 0


def live_words(key):
    if key == 'offline':
        return t('No internet connection'), t('Check your connection, then try again.')
    if key == 'refused':
        return t('The site refused this channel'), t('It won\u2019t give us the picture.')
    return t('This channel did not start'), t('Channels can be off air for a few minutes.')


def live(card, key, sheet_factory=None):
    """The same card for a channel that did not start, with its name and logo -> True for Try again."""
    if sheet_factory is None:
        import stream_quality
        sheet_factory = stream_quality.Sheet
    logo = str(card.get('logo') or '')
    sheet = sheet_factory([], str(card.get('label') or ''), t('Live'), {'poster': logo, 'fit': '1'} if logo else {}, verb='live')
    try:
        heading, body = live_words(key)
        return sheet.message(heading, body, [t('Try again'), t('Close')]) == 1
    finally:
        sheet.close()
