"""The Up Next card and the Still watching card (DEC-101, owner approved the mockups, docs/design/up-next-mockups.html).

`Cards` opens 1080i/IOSUpNext.xml and 1080i/IOSStillWatching.xml (pages.up_next_card / still_watching_card) over the video. binge.Binge decides when (the last
CARD_SECONDS of an episode); this file only draws and reports a tap. xbmc and xbmcgui are injected so tests need no Kodi."""
import os
import threading
from reimagined_words import t

UP_PLAY, UP_CANCEL, UP_PLAY_SLIM, UP_CANCEL_SLIM, STILL_KEEP, STILL_STOP = 9901, 9902, 9903, 9904, 9911, 9912
BACK_KEYS = (9, 10, 92, 216, 247, 257, 275, 61467)


def thumb_of(item):
    """The picture for the card: the show's wide art first, then its poster, then whatever the item has ('' when it has none; the card then shows a plain box)."""
    art = (item or {}).get('art') or {}
    for name in ('tvshow.fanart', 'fanart', 'tvshow.landscape', 'landscape', 'thumb', 'tvshow.poster', 'poster'):
        if art.get(name):
            return str(art[name])
    return ''


def next_label(item):
    """'S02 · E04' for the episode after `item`."""
    try:
        return t('S%02d · E%02d') % (int(item.get('season')), int(item.get('episode')) + 1)
    except (TypeError, ValueError):
        return ''


class Cards(object):
    def __init__(self, xbmcgui, xbmc, home=None):
        self.xbmcgui, self.xbmc = xbmcgui, xbmc
        self.home = home or os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        self.window = None
        self.answer = None        # 'play' or 'cancel' from a tap on the Up Next card
        self.lock = threading.Lock()

    def _open(self):
        me = self

        class Window(self.xbmcgui.WindowXMLDialog):
            def onClick(self, control):
                if control in (UP_PLAY, UP_PLAY_SLIM):
                    me.answer = 'play'
                elif control in (UP_CANCEL, UP_CANCEL_SLIM):
                    me.answer = 'cancel'
                if me.answer:
                    self.close()

            def onAction(self, action):
                if action.getId() in BACK_KEYS:
                    me.answer = 'cancel'
                    self.close()

        self.window = Window('IOSUpNext.xml', self.home, 'Default', '1080i')
        threading.Thread(target=self.window.doModal, daemon=True).start()

    def show(self, item, seconds, slim):
        """Open (once) and refresh the card: the show, the next episode's number, the countdown, the slim row while the controls are up."""
        with self.lock:
            if self.window is None:
                self.answer = None
                self._open()
            values = {'show': str(item.get('showtitle') or ''), 'sub': next_label(item), 'count': t('Starts in %d s') % seconds,
                      'line': t('Starts soon') if seconds > 0 else t('Starting…'), 'slim': '1' if slim else '', 'thumb': thumb_of(item)}
            for key, value in values.items():
                try:
                    self.window.setProperty(key, value)
                except Exception:
                    pass

    def take(self):
        """The tap since the last call: 'play', 'cancel' or None. A card closed by Back counts as Cancel."""
        answer, self.answer = self.answer, None
        return answer

    def hide(self):
        with self.lock:
            window, self.window = self.window, None
        if window is not None:
            try:
                window.close()
            except Exception:
                pass

    def ask_still(self, item):
        """The centred Still watching card. Blocks; True = Keep Watching, False = Stop (or Back)."""
        result = {'keep': None}
        label = next_label(item)
        body = t('You have watched a few episodes in a row. The next one is %s, %s.') % (label, item.get('showtitle') or '')

        class Window(self.xbmcgui.WindowXMLDialog):
            def onInit(self):
                try:
                    self.setProperty('body', body)
                except Exception:
                    pass

            def onClick(self, control):
                if control in (STILL_KEEP, STILL_STOP):
                    result['keep'] = control == STILL_KEEP
                    self.close()

            def onAction(self, action):
                if action.getId() in BACK_KEYS:
                    result['keep'] = False
                    self.close()

        window = Window('IOSStillWatching.xml', self.home, 'Default', '1080i')
        window.doModal()
        return bool(result['keep'])
