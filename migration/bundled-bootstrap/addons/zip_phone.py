"""Install from zip file on a phone (board v1.5/mobile-22 screens 4 to 8; the page is addons_phone_page.zip_page): Downloads or another folder, a tap installs, the row shows how far it is,
and one card says what went wrong. The work itself is addon_zip.install and zip_install.py. watch() puts the same card over an add-on's own page when its Install failed."""
import threading
import time

import addons_phone_page as look
import zip_install
from reimagined_words import t

BACK_KEYS = (9, 10, 92, 110)
TRIES = 2                # board screen 8: "We tried twice."
SETTING = 'addons.unknownsources'
LIMIT = 40


def allowed(kodi, rpc):
    """Whether Kodi installs add-ons from a file."""
    now = rpc(kodi, 'Settings.GetSettingValue', {'setting': SETTING})
    return now is None or bool(now.get('value', True))


def turn_on(kodi, rpc):
    """Turns it on. Kodi puts its own yes / no box over it, so True only when it is really on afterwards."""
    rpc(kodi, 'Settings.SetSettingValue', {'setting': SETTING, 'value': True})
    asked, monitor = False, kodi.Monitor()
    for look_ in range(3000):      # five minutes; the box waits for the person
        if monitor.waitForAbort(0.1):
            break
        if kodi.getCondVisibility('Window.IsActive(yesnodialog)'):
            asked = True
        elif asked or look_ >= 10:
            break
    return allowed(kodi, rpc)


def offline_card(name):
    return {'title': t('No internet connection'), 'text': ' '.join((t('%s was not installed.') % name, t('We tried twice. Check the connection, then try again.'), t('Nothing was changed.'))),
            'white': t('Try again'), 'grey': t('Close')}


def failed_card(reason):
    return {'title': t('Could not install'), 'text': (reason + ' ' if reason else '') + t('Nothing was changed.'), 'white': t('Try again'), 'grey': t('Close')}


def unusable_card():
    return {'title': t('This file cannot be used'), 'text': t('It is damaged, or it is not an add-on zip file. Choose another file.'), 'white': t('Close'), 'grey': ''}


def off_card():
    return {'title': t('Installing from a file is off'),
            'text': t('Add-ons from a file have not been checked by Kodi. They can use your files and saved sign-ins. Only install ones from people you trust.'),
            'white': t('Cancel'), 'grey': t('Turn on')}


def ready_card(name):
    return {'title': t('%s is ready') % name, 'text': t('It is installed.'), 'white': t('Open'), 'grey': t('Done')}


def attempt(once, online, tries=TRIES):
    """once() -> (ok, reason) as addon_zip.install gives it. A failure without internet is tried a second time.
    Returns ('ok' | 'offline' | 'failed' | 'stopped', reason)."""
    for n in range(tries):
        ok, reason = once()
        if ok is None and online():
            return 'stopped', ''
        if ok:
            return 'ok', ''
        if online():
            return 'failed', reason
    return 'offline', reason


def size_line(size, step=0):
    line = t('Zip file · %s') % zip_install.size_text(size)
    return t('%s · installing') % line if step else line


class Bar:
    """What addon_zip.install tells how far it is (it speaks to a progress box): here the row's own bar. Without internet it stops the wait for a missing part: Kodi says nothing then."""
    LOOK = 10      # seconds between two looks at the internet

    def __init__(self, tell, stopped=lambda: False, online=lambda: True, clock=time.monotonic):
        self.tell, self.stopped, self.online, self.clock = tell, stopped, online, clock
        self.at, self.lost = None, False

    def create(self, *_):
        self.at = self.clock()
        self.update(5)

    def update(self, percent, *_):
        self.tell(max(1, min(look.BAR_STEPS, int(percent * look.BAR_STEPS / 100))))

    def iscanceled(self):
        if self.clock() - self.at >= self.LOOK:
            self.at, self.lost = self.clock(), not self.online()
        return self.lost or self.stopped()

    def close(self):
        pass


def dialog(xbmcgui):
    """The page's window class: the card and its two buttons, shared by the zip page and an add-on's failed install."""
    class Page(xbmcgui.WindowXMLDialog):
        answers = None

        def focus(self, ident):
            for _ in range(20):      # Kodi refuses a control that is not drawn yet
                try:
                    self.setFocusId(ident)
                    if self.getFocusId() == ident:
                        return
                except RuntimeError:
                    pass
                time.sleep(0.05)

        def card(self, words, white=None, grey=None):
            self.answers = (white, grey)
            for key, value in words.items():
                self.setProperty('zp.sheet.' + key, value)
            self.setProperty('zp.sheet', 'on')
            self.focus(look.SHEET_WHITE)

        def answer(self, ident):
            do = self.answers[0 if ident == look.SHEET_WHITE else 1] if self.answers else None
            self.answers = None
            self.setProperty('zp.sheet', '')
            if do:
                do()
    return Page


def show():
    import xbmc
    import xbmcaddon
    import xbmcgui
    import xbmcvfs
    import addon_zip
    import net_wait
    rpc = addon_zip.rpc
    lib = addon_zip.picker()

    class Zip(dialog(xbmcgui)):
        found, busy, gone, started = (), False, False, False

        def onInit(self):
            if self.started:
                return
            self.started = True
            self.setProperty('zp.other', '1' if lib is not None else '')
            self.places()
            if not allowed(xbmc, rpc):
                self.card(off_card(), self.leave, lambda: threading.Thread(target=self.allow, daemon=True).start())

        def leave(self):
            self.gone = True
            self.close()

        def allow(self):
            if not turn_on(xbmc, rpc):
                self.card(off_card(), self.leave, lambda: threading.Thread(target=self.allow, daemon=True).start())
            else:
                self.focus(look.DOWNLOADS if lib is not None else look.DOWNLOADS + 2)

        def places(self):
            self.setProperty('zp.page', 'places')
            self.focus(look.DOWNLOADS if lib is not None else look.DOWNLOADS + 2)

        def files(self):
            self.found = zip_install.find_zips(addon_zip.roots(xbmcvfs), LIMIT)
            items = []
            for one in self.found:
                item = xbmcgui.ListItem(one['name'], size_line(one['size']))
                items.append(item)
            self.setProperty('zp.crumb', '%s › %s' % (t('This iPhone'), t('Downloads')))
            self.setProperty('zp.none', '' if items else t('No zip files yet. Send one to Kodi with Share or AirDrop, or copy it into the Kodi folder with the Files app.'))
            self.setProperty('zp.page', 'files')
            rows = self.getControl(look.ZIPS)
            rows.reset()
            rows.addItems(items)
            self.focus(look.ZIPS if items else look.BACK)

        def install(self, path, index=None):
            if self.busy:
                return
            self.busy = True
            threading.Thread(target=self.work, args=(path, index), daemon=True).start()

        def work(self, path, index):
            row = self.getControl(look.ZIPS).getListItem(index) if index is not None else None

            def tell(step):
                if row is not None:
                    row.setProperty('step', str(step) if step else '')
                    row.setLabel2(size_line(self.found[index]['size'], step))
            again = lambda: self.install(path, index)
            try:
                info = zip_install.inspect(path)
                if not info['ok']:
                    return self.later(unusable_card())
                state, reason = attempt(lambda: addon_zip.install(xbmc, xbmcgui, xbmcvfs, path, info, progress=Bar(tell, lambda: self.gone, net_wait.reachable)), net_wait.reachable)
                if state == 'ok':
                    self.later(ready_card(info['name']), lambda: self.open(info['id']))
                elif state == 'offline':
                    self.later(offline_card(info['name']), again)
                elif state == 'failed':
                    self.later(failed_card(reason), again)
            finally:
                tell(0)
                self.busy = False

        def later(self, words, white=None):
            if not self.gone:
                self.card(words, white)

        def open(self, ident):
            self.leave()
            xbmc.executebuiltin('RunAddon(%s)' % ident)

        def pick(self):
            path = addon_zip.pick_from_files(lib, xbmc)
            if path and not self.gone:
                self.install(path)

        def back(self):
            if self.getProperty('zp.sheet'):
                return self.answer(look.SHEET_WHITE if not allowed(xbmc, rpc) else look.SHEET_GREY)
            if self.busy:
                return            # an install under way ends by itself; leaving halfway would hide how it went
            if self.getProperty('zp.page') == 'files':
                return self.places()
            self.leave()

        def onClick(self, ident):
            if ident in (look.SHEET_WHITE, look.SHEET_GREY):
                self.answer(ident)
            elif self.getProperty('zp.sheet'):
                return
            elif ident == look.BACK:
                self.back()
            elif ident in (look.DOWNLOADS, look.DOWNLOADS + 2):
                self.files()
            elif ident == look.OTHER:
                threading.Thread(target=self.pick, daemon=True).start()
            elif ident == look.ZIPS and self.found:
                index = self.getControl(look.ZIPS).getSelectedPosition()
                if 0 <= index < len(self.found):
                    self.install(self.found[index]['path'], index)

        def onAction(self, action):
            if action.getId() in BACK_KEYS:
                self.back()

    page = Zip(look.ZIP_PAGE, xbmcaddon.Addon('service.kodi.ios.bootstrap').getAddonInfo('path'), 'Default', '1080i')
    page.doModal()
    page.gone = True
    del page


# --- an add-on's own page: its Install did not work ----------------------------------------------------------------------------------------------------------------------
def outcome(installed, running, wait, begin=60, quiet=4):
    """Follows one install Kodi does itself. True: it is here. False: it began and ended without it. None: it never began (the person said no), or Kodi quits."""
    began, still = False, 0
    for second in range(3600):
        if installed():
            return True
        if running():
            began, still = True, 0
        elif began:
            still += 1
            if still >= quiet:
                return False
        elif second >= begin:
            return None
        if wait(1):
            return None
    return None


def watch(ident, name):
    """RunScript(...,addons_page,installing,<id>,<name>), beside the press on Install."""
    import xbmc
    import xbmcaddon
    import xbmcgui
    import install_progress
    import net_wait
    wait = xbmc.Monitor().waitForAbort

    def running():
        box = install_progress.read(xbmc, xbmcgui)
        return bool(box and install_progress.parse(box[0], box[1]))
    here = lambda: xbmc.getCondVisibility('System.HasAddon(%s)' % ident)
    first = outcome(here, running, wait)
    while first is False and not net_wait.reachable():
        xbmc.executebuiltin('InstallAddon(%s)' % ident)      # the second try of "We tried twice"
        if outcome(here, running, wait, begin=15) or net_wait.reachable():
            return
        said = []

        class Card(dialog(xbmcgui)):
            def onInit(self):
                self.setProperty('zp.page', '')
                self.card(offline_card(name), lambda: self.say(True), lambda: self.say(False))

            def say(self, again):
                said.append(again)
                self.close()

            def onClick(self, pressed):
                if pressed in (look.SHEET_WHITE, look.SHEET_GREY):
                    self.answer(pressed)

            def onAction(self, action):
                if action.getId() in BACK_KEYS:
                    self.answer(look.SHEET_GREY)
        page = Card(look.ZIP_PAGE, xbmcaddon.Addon('service.kodi.ios.bootstrap').getAddonInfo('path'), 'Default', '1080i')
        page.doModal()
        del page
        if said != [True]:
            return
        xbmc.executebuiltin('InstallAddon(%s)' % ident)
        first = outcome(here, running, wait, begin=15)
        first = False if first is None else first
