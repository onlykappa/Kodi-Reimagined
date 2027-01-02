"""Close on the power menu (Sir's list, item 2): Minimize runs only after the card is really closed.

A hidden Kodi never ends the card's fade, so Minimize sent in the same moment as close() left the keys refused for a minute
("closing animation is running"). The card now hands Minimize back to show(), which sends it after doModal() has returned.
"""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401
import sys
import types
import unittest
from pathlib import Path
from unittest import mock
import shared_files

for folder in ('migration/bundled-bootstrap/resources/lib', 'migration/windows/service.kodi.windows.bootstrap', 'scripts'):
    sys.path.insert(0, str(shared_files.path(folder)))
import exit_page


def run_card(button):
    """Open the card, press `button`, return what happened in order, e.g. ['click', 'closed', 'Minimize']."""
    log = []
    state = {'open': False}

    class Dialog(object):
        def __init__(self, *args):
            self.props = {}

        def setProperty(self, key, value):
            self.props[key] = value

        def setFocusId(self, ident):
            pass

        def close(self):
            log.append('close called')

        def doModal(self):
            state['open'] = True
            self.onInit()
            log.append('click')
            self.onClick(button)
            log.append('closed')
            state['open'] = False

    class Window(object):
        def __init__(self, ident):
            pass

        def getProperty(self, key):
            return ''

    xbmc = types.SimpleNamespace(
        executebuiltin=lambda command: log.append('%s while card %s' % (command, 'open' if state['open'] else 'gone')),
        getCondVisibility=lambda text: False, sleep=lambda ms: None, log=lambda *a: None, LOGINFO=1,
        Player=lambda: types.SimpleNamespace(isPlayingVideo=lambda: False))
    xbmcgui = types.SimpleNamespace(WindowXMLDialog=Dialog, Window=Window)
    xbmcaddon = types.SimpleNamespace(Addon=lambda name: types.SimpleNamespace(getAddonInfo=lambda key: '/addon'))
    xbmcvfs = types.SimpleNamespace(translatePath=lambda p: p)
    with mock.patch.dict(sys.modules, {'xbmc': xbmc, 'xbmcgui': xbmcgui, 'xbmcaddon': xbmcaddon, 'xbmcvfs': xbmcvfs}):
        exit_page.show()
    return log


class MinimizeWaitsForTheCard(unittest.TestCase):
    def test_close_sends_minimize_only_after_the_card_is_gone(self):
        log = run_card(9801)
        self.assertEqual(log, ['click', 'close called', 'closed', 'Minimize while card gone'])

    def test_cancel_sends_nothing(self):
        log = run_card(9804)
        self.assertEqual(log, ['click', 'close called', 'closed'])


if __name__ == '__main__':
    unittest.main()
