"""What the person sees when signing in to Real-Debrid or Premiumize (Version 1.1): the twin of torbox_signin_ui.py, one module for both. Plain Python: the sheet, the closer and the
notices are injected, so every rule is tested without Kodi. The code sheet is the same one AllDebrid and TorBox use (signin_sheet.py); wording follows the UI policy: plain, short, one
recovery step. Signing out is done from the Debrid services menu (debrid_services.py), not here."""
import os
import threading

import more_debrid
import source_contract


def outcome_text(service):
    n = service.NAME
    return {
        source_contract.EXPIRED: ('The code expired', 'Open Debrid services and get a new code.'),
        source_contract.OFFLINE: ("Can't reach %s" % n, 'Check your connection and try again.'),
        source_contract.TIMEOUT: ('%s did not answer' % n, 'Try again in a moment.'),
        source_contract.REFUSED: ('%s asked to wait' % n, 'Try again in a minute.'),
        source_contract.UNSUPPORTED: ('Sign-in did not finish', 'Try again.'),
    }


def pin_spec(service, code, short='', can_open=False):
    """The sheet for a pending sign-in: the code is the first row, then (when this build can open a link) Open link; Cancel is the button."""
    where = 'your browser' if os.name == 'nt' else 'Safari'
    rows = [{'label': ' '.join(str(code)), 'detail': 'Enter it at %s on any device. It works for 10 minutes.' % (short or service.PAGE), 'inert': True}]
    if can_open:
        rows.append({'label': 'Open link', 'detail': 'Opens %s in %s. Come back to Kodi afterwards.' % (service.NAME, where)})
    return {'heading': 'Sign in to %s' % service.NAME, 'sub': 'Waiting for you to enter the code', 'rows': rows, 'button': 'Cancel',
            'signin': {'window': service.WINDOW, 'copy': os.name == 'nt', 'code': str(code), 'expires': 'Works for 10 minutes', 'can_open': bool(can_open)}}


def run(service, choose, close, notify, request=more_debrid.default_request, profile=None, sleep=None, clock=None, open_link=None):
    """Sign in. Returns 'signed-in', 'canceled' or the outcome name of a failure."""
    stop, shown, result = threading.Event(), threading.Event(), {}
    spec, where = {}, {}

    def show(code, short, url):
        spec.update(pin_spec(service, code, short, can_open=open_link is not None))
        where['url'] = url if str(url or '').startswith('https://') else 'https://' + service.PAGE
        shown.set()

    def work():
        kwargs = {}
        if sleep:
            kwargs['sleep'] = sleep
        if clock:
            kwargs['clock'] = clock
        try:
            result['ok'] = more_debrid.sign_in(service, show, request, cancel=stop.is_set, profile=profile, **kwargs)
        except source_contract.Outcome as outcome:
            result['kind'] = outcome.kind
        finally:
            shown.set()
            if not stop.is_set():
                close()      # the sign-in arrived, or it failed: the sheet goes away by itself
    worker = threading.Thread(target=work, daemon=True)
    worker.start()
    shown.wait(30)
    while spec:
        picked = choose(spec)
        if picked == 1 and open_link is not None and worker.is_alive():
            open_link(where['url'])
            continue
        break
    stop.set()
    worker.join(10)
    if result.get('ok'):
        notify('info', '%s is signed in' % service.NAME, 'Sign-in saved.')
        return 'signed-in'
    kind = result.get('kind')
    if kind in (None, source_contract.CANCELED):
        return 'canceled'
    title, text = outcome_text(service).get(kind, outcome_text(service)[source_contract.UNSUPPORTED])
    notify('problem', title, text)
    return kind
