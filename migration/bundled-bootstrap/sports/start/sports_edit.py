"""Sports › Edit: which leagues show (owner mockups B1-B2: sports_edit_page.py draws the sheet).

One sheet: every league grouped by sport with a switch each, All on / All off, Done. Every change is saved at once
(sports_filter), so closing the sheet any way keeps the choice. `run()` returns True when the choice changed, so the page that opened it draws
itself again. `apply()` is the pure part (the tests drive it without Kodi).
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, 'resources', 'lib'))
import sports_filter as sf
import wide_page


def apply(off, rows, action, target=None):
    """The new set of leagues that are off after a tap. action: 'flip' (target: a league code), 'all_on', 'all_off'."""
    codes = [r['code'] for r in rows]
    if action == 'flip':
        return sf.toggled(off, target)
    if action == 'all_on':
        return sf.all_on()
    if action == 'all_off':
        return sf.all_off(codes)
    return set(off)


def run(args=()):
    import threading
    import time
    import xbmc
    import xbmcgui
    import xbmcvfs
    import sports_edit_page as page
    import sports_logos
    import sports_provider
    profile = xbmcvfs.translatePath('special://profile/')
    began = time.time()
    lap = lambda text: xbmc.log('Kodi iOS Sports: league selection %s at +%.2f s' % (text, time.time() - began), xbmc.LOGINFO)   # where the blank 3-5 s on Windows goes (tester 2026-12-17)
    try:
        provider = sports_provider.get()
        with sports_provider.saved_only(provider):   # never waits for ESPN: the first open took 2.3 s listing leagues before the window could draw (tester 2026-12-17)
            rows = provider.all_leagues()
        if not rows and wide_page.wide():
            import sports_leagues
            rows = sports_leagues.catalog()   # every league the app knows; the switches only need their names
    except Exception as error:
        xbmc.log('Kodi iOS Sports: edit could not list leagues: %s' % type(error).__name__, xbmc.LOGWARNING)
        return False
    lap('leagues listed')
    before = sf.load(profile)
    try:   # saved logos at once, so no letter badge that turns into a logo later
        have = {r['code']: sports_logos.cached(profile, r['code']) for r in rows}
        have = {c: p for c, p in have.items() if p}
    except Exception:
        have = {}
    state = {'off': set(before), 'logos': have}

    class Sheet(xbmcgui.WindowXMLDialog):
        def onInit(self):
            lap('window up')
            self.draw()
            lap('rows drawn')
            def fetch_logos():   # the rows draw first; the real logos arrive a moment later and are kept on the phone
                try:
                    found = sports_logos.paths(profile, [r['code'] for r in rows])
                    if found:
                        state['logos'] = found
                        self.draw()
                except Exception as error:
                    xbmc.log('Kodi iOS Sports: edit logos (%s)' % type(error).__name__, xbmc.LOGINFO)
            threading.Thread(target=fetch_logos, daemon=True).start()

        def draw(self):
            build = sf.windows_items if wide_page.wide() else sf.sheet_items   # Windows: three tiles to a line, no heading slots (windows/ui/sportsleagues.py)
            self.items = build(rows, state['off'], state['logos'], int(time.time()))
            for key, value in sf.sheet_props(self.items).items():
                self.setProperty(key, value)

        def change(self, action, target=None):
            state['off'] = apply(state['off'], rows, action, target)
            sf.save(profile, state['off'])
            self.draw()

        def onClick(self, control):
            if control == page.DONE:
                self.close()
            elif control == page.ALL_ON:
                self.change('all_on')
            elif control == page.ALL_OFF:
                self.change('all_off')
            elif page.ROW0 <= control < page.ROW0 + page.SLOTS:
                n = control - page.ROW0
                if n < len(self.items) and self.items[n]['kind'] == 'row':
                    self.change('flip', self.items[n]['code'])

        def onAction(self, action):
            if action.getId() in (9, 10, 92, 110):
                self.close()

    try:
        sheet = Sheet(page.WINDOW, HERE, 'Default', '1080i')
    except RuntimeError:
        xbmcvfs.listdir(os.path.join(xbmcvfs.translatePath('special://skin/'), 'portrait') + '/')
        sheet = Sheet(page.WINDOW, HERE, 'Default', '1080i')
    lap('window built')
    sheet.doModal()
    del sheet
    return sf.load(profile) != before


if __name__ == '__main__':
    run(sys.argv[1:])
