"""Windows: the approved confirm and notice card (IOSWinConfirm.xml, board download-4) in place of Kodi's yes/no and OK boxes on the download path.

`wrap(dialog)` returns a stand-in whose yesno() and ok() draw the card on Windows; on any other system, or when the card cannot open, the real dialog is used. Everything else
(select, multiselect, input ...) goes to the real dialog unchanged. Plain Python 3.8; xbmcgui is imported when a card opens.
"""
import os
from reimagined_words import t

WINDOW = 'IOSWinConfirm.xml'
UPPER, LOWER, THIRD = 9801, 9802, 9803
NO_SOURCES = 'No sources found'
BACK_KEYS = (9, 10, 92, 110, 216, 247, 257, 275, 61467, 61448)


def size_of(text):
    """s, m or l: how many lines of body the card must hold (about 46 characters a line)."""
    n = len(text or '')
    return 's' if n <= 92 else 'm' if n <= 184 else 'l'


def lines(text, per_line, least, most):
    """How many lines a text takes on the card, within least..most."""
    return max(least, min(most, sum((len(part) + per_line - 1) // per_line for part in str(text or '').split('\n'))))


def shape(title, body, note, status):
    """The VPN card's layout (board popups-08): lines of the title, the body and the small text, and whether there is a yellow line."""
    return '%d-%d-%d-%d' % (lines(title, 34, 1, 2), lines(body, 50, 2, 3), lines(note, 64, 2, 3) if note else 0, 1 if status else 0)


def card(heading, body, upper, lower='', start=None, third='', look='', note='', status='', back=None):
    """Show the card. -> 0 for the upper button, 1 for the lower, 2 for the third, -1 for Back / Escape. A notice (no lower button) answers 0
    for both; with a third button Back is the third (its Close)."""
    import xbmcgui
    result = {'value': -1}
    kind = 'none' if heading == NO_SOURCES else look      # which card it is, told apart before the words change
    heading, body, upper, lower, third, note, status = [t(text) if text else text for text in (heading, body, upper, lower, third, note, status)]
    two = bool(lower)
    size = size_of(body)
    if third and size == 's' and len(body) > 50:      # the three-button card gives a short body one line only: two need the middle height (the lost-stream card was cut off)
        size = 'm'
    first = UPPER if start == 0 or not two else LOWER      # a question starts on the safe (lower) button, a notice on OK, a retry on its upper button

    class Card(xbmcgui.WindowXMLDialog):
        def onInit(self):
            for key, value in (('Confirm.note', note), ('Confirm.status', status), ('Confirm.shape', shape(heading, body, note, status) if kind == 'vpn' else ''),
                               ('Confirm.kind', kind), ('Confirm.title', heading), ('Confirm.body', body), ('Confirm.b1', upper), ('Confirm.b2', lower), ('Confirm.b3', third), ('Confirm.size', size)):
                self.setProperty(key, value or '')
            try:
                self.setFocusId(first)
            except Exception:
                pass

        def onClick(self, control):
            if control == UPPER:
                result['value'] = 0
                self.close()
            elif control == LOWER:
                result['value'] = 1
                self.close()
            elif control == THIRD:
                result['value'] = 2
                self.close()

        def onAction(self, action):
            if action.getId() in BACK_KEYS:
                result['value'] = back if back is not None else 2 if third else (1 if two else 0)
                self.close()

    import xbmcaddon
    home = xbmcaddon.Addon('service.kodi.ios.bootstrap').getAddonInfo('path')
    Card(WINDOW, home, 'Default', '1080i').doModal()
    return result['value']


class Dialog(object):
    """Stands in for xbmcgui.Dialog(): yesno() and ok() are the card on Windows."""
    def __init__(self, real):
        self._real = real

    def __getattr__(self, name):
        return getattr(self._real, name)

    def yesno(self, heading, message, nolabel='No', yeslabel='Yes', *args, **kwargs):
        try:
            answer = card(heading, message, yeslabel, nolabel)
        except Exception:
            _log('yesno')
            return self._real.yesno(t(heading), t(message), nolabel=t(nolabel), yeslabel=t(yeslabel))
        return answer == 0

    def ok(self, heading, message, *args, **kwargs):
        try:
            card(heading, message, 'OK')
        except Exception:
            _log('ok')
            return self._real.ok(heading, message)
        return True

    def retry(self, heading, message, again='Try again', close='Close'):
        """A problem trying again can help (new): True for Try again."""
        try:
            return card(heading, message, again, close, start=0) == 0
        except Exception:
            _log('retry')
            return False


def stream_failed(no_sources):
    """Board popups-06 (owner 2026-12-23): -> 'another' (Try another version), 'again' (Try again) or '' (Close, Back). Raises when the card
    cannot open, so the caller shows Kodi's box."""
    if no_sources:
        return {0: 'again'}.get(card(NO_SOURCES, 'Nothing matched this title right now. Try again later.', 'Try again', 'Close', start=0), '')
    return {0: 'another', 1: 'again'}.get(card('Stream failed', 'This version could not be opened. Try another one.', 'Try another version', 'Try again',
                                               start=0, third='Close'), '')


def paused(dialog):
    """Board download-4, 'Uploads paused': -> 0 (download now and resume uploads) or 1 (keep it queued, uploads stay paused); Back is the lower one. A card that cannot open: 1."""
    try:
        return card(t('Uploads paused'), t('Choose what happens to this download.'), t('Download now and resume uploads'), t('Keep it queued, uploads stay paused'))
    except Exception:
        _log('paused')
        return 1


def _log(what):
    try:
        import traceback
        import xbmc
        xbmc.log('Kodi iOS confirm card (%s) failed, Kodi\'s box used: %s' % (what, traceback.format_exc().replace('\n', ' | ')[-600:]), xbmc.LOGWARNING)
    except Exception:
        pass


def wrap(dialog):
    return Dialog(dialog) if os.name == 'nt' else dialog
