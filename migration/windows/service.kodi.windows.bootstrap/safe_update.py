"""Safe update on the PC (boards v1.5/settings-32 and settings-33): the setup is saved before an update, and when the new version does not start, the old one and that copy come back.
Python 3.8.

SWITCHED OFF (updater.SAFE): Check for updates still runs updater.show_page, unchanged, until a trial with a real test copy has passed. The real `ops` is safe_update_win.py; the tests
(scripts/test_safe_update.py) make up their own. The window is migration/windows/ui/safeupdatepage.py (IOSSafeUpdate.xml); the copy itself is the shared add-on's setup_copy.py.

Two pages in one window: Update (Check for updates, from the look to the moment Kodi closes) and Afterwards (the card at the next start). Both know no Kodi: they paint window
properties and ask `ops`:
  releases() -> list            mine(list) -> this version's name        newest(list) -> the update or None (updater.newest: number, name, url, size, sha256)
  save(progress) -> setup_copy.save's answer        forget(copy): a copy no update came of
  fetch(update, progress) -> file or None (stopped)       good(file, update): size and SHA-256        remove(file)
  install(file, note)           starts the installer; raises OSError when it does not start        quit(): Kodi closes
  load(copy) -> True, False, or None when Kodi has to close for it (setup_copy.put_back touches nothing while Kodi runs): then the next start tells        report(): the page Report a problem        done(): the card was answered        log(text)
progress(done, total) answers True to stop. A file or a folder is never named in the log."""
import json
import os
import re

from shared import t

WINDOW = 'IOSSafeUpdate.xml'
CHECKING, CURRENT, READY, NOCHECK, FAILED = 'checking', 'current', 'ready', 'nocheck', 'failed'      # the cards of settings-13
SAVING, FETCHING, CLOSING, NOROOM, BACK, NOCOPY = 'saving', 'fetching', 'closing', 'noroom', 'back', 'nocopy'
UPDATED = 'updated'      # no card: the small message
LEAVE, BAR = 9001, 9750
AGAIN, CLOSE, NOW, LATER, TRY = 9611, 9612, 9613, 9614, 9616      # as on today's page
STOP, ROOM_TRY, ROOM_CLOSE = 9741, 9711, 9712
BACK_REPORT, BACK_CLOSE = 9721, 9722
COPY_TRY, COPY_REPORT, COPY_LEAVE = 9731, 9732, 9733
FIRST = {CHECKING: LEAVE, CURRENT: AGAIN, READY: NOW, NOCHECK: TRY, FAILED: TRY, SAVING: LEAVE, FETCHING: STOP, CLOSING: 0, NOROOM: ROOM_TRY, BACK: BACK_REPORT, NOCOPY: COPY_TRY}
KEYS = ('up.state', 'up.title', 'up.sub', 'up.name', 'up.size', 'up.keep', 'up.heading', 'up.notes', 'up.done', 'up.later')
NOTE, RESULT = 'safe-update.json', 'safe-update.result'      # in portable_data, beside userdata: what was begun (by us), and how going back went (by the installer, windows_installer_safe.py)
STARTED = 'started-well.txt'      # in our add-on's data folder: the build that has started well; the installer waits for it


def number(name):
    """'1.6' of 'Kodi Reimagined for Windows: Version 1.6 "Safe"'; the name as it is when it has none."""
    found = re.search(r'\bVersion (\d+(?:\.\d+)*)', str(name or ''))
    return found.group(1) if found else str(name or '')


def megabytes(size):
    return '%.0f MB' % (size / 1e6) if size else ''


# ---- the note on the disk ------------------------------------------------------------------------------------------------------------------------------------------------------
def write(folder, note):
    """Whole or not at all: a half note would say the wrong thing at the next start."""
    path = os.path.join(folder, NOTE)
    with open(path + '.part', 'w', encoding='utf-8', newline='\n') as handle:
        json.dump(note, handle)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(path + '.part', path)


def read(folder):
    try:
        with open(os.path.join(folder, NOTE), encoding='utf-8') as handle:
            note = json.load(handle)
    except (OSError, ValueError):
        return {}
    if not isinstance(note, dict) or not isinstance(note.get('build'), int):
        return {}
    try:
        with open(os.path.join(folder, RESULT), encoding='utf-8') as handle:
            note.update(went_back=True, copy_loaded=handle.read().strip() == 'copy loaded')
    except (OSError, ValueError):
        pass
    return note


def answered(folder):
    """The card or the message was seen: nothing to say at the next start. The setup copy is not touched."""
    for name in (NOTE, RESULT):
        try:
            os.remove(os.path.join(folder, name))
        except OSError:
            pass


def has_started(data, build):
    try:
        with open(os.path.join(data, STARTED), encoding='utf-8') as handle:
            return handle.read().strip() == str(build)
    except (OSError, ValueError):
        return False


def started(data, build):
    """This build has started well. One small file, written once per build."""
    if has_started(data, build):
        return False
    os.makedirs(data, exist_ok=True)
    with open(os.path.join(data, STARTED), 'w', encoding='utf-8') as handle:
        handle.write(str(build))
    return True


def outcome(note, build):
    """What the start after an update has to say, by the build that is running now. '' without a note. The installer writes RESULT (went_back, copy_loaded) when it put the old version
    back after the new one had run; the old version running without that means it never got so far: nothing was changed."""
    if not note:
        return ''
    if build == note['build']:
        return UPDATED
    if note.get('went_back') is True:
        return BACK if note.get('copy_loaded') is True else NOCOPY
    return FAILED


# ---- the update ----------------------------------------------------------------------------------------------------------------------------------------------------------------
class Page(object):
    """paint(properties), aim(button), part(percent of the bar), begin(work): in the background, close()."""
    def __init__(self, ops, paint, aim, part, begin, close):
        self.ops, self.paint, self.aim, self.part, self.begin, self.close = ops, paint, aim, part, begin, close
        self.state = ''

    def show(self, state, **more):
        self.state = state
        self.paint(dict({'up.' + key: value for key, value in more.items()}, **{'up.state': state}))
        if FIRST[state]:
            self.aim(FIRST[state])


class Update(Page):
    def __init__(self, *given, begin_with=CHECKING):
        Page.__init__(self, *given)
        self.update, self.copy, self.stop, self.leaving, self.card, self.first = None, '', False, False, {}, begin_with

    def open(self):
        if self.first == FAILED:      # the start after an update nothing came of
            return self.failed()
        self.check()

    # -- the look
    def check(self):
        self.show(CHECKING, title=t('Checking\u2026'))
        self.begin(self._check)

    def _check(self):
        try:
            found = self.ops.releases()
            self.update, mine = self.ops.newest(found), self.ops.mine(found)
            self.mine = number(mine)
        except Exception as error:      # noqa: BLE001
            self.ops.log('update check failed: ' + type(error).__name__)
            return self.show(NOCHECK, title=t('Could not check'), sub=t('Check your internet connection.'))
        if self.update is None:
            return self.show(CURRENT, title=t('You are up to date'), sub=t('%s \u00b7 checked just now') % mine)
        self.card = {'name': self.update['name'], 'size': megabytes(self.update['size']), 'keep': t('Your accounts, library and settings stay.'),
                     'heading': t('New since %s') % mine if mine.startswith('Version') else t('What is new'), 'notes': self.update.get('notes') or t('The release has no notes.')}
        self.show(READY, **self.card)

    # -- save, download, install
    def go(self):
        self.stop = False
        self.part(0)
        self.show(SAVING)
        self.begin(self._go)

    def _progress(self, done, total):
        self.part(done * 100.0 / (total or 1))
        return self.stop

    def _downloaded(self, done, total):
        self.paint({'up.done': t('%.0f of %.0f MB') % (done / 1e6, (total or done) / 1e6)})
        return self._progress(done, total)

    def _go(self):
        path = ''
        try:
            saved = self.ops.save(self._progress)
            if not saved.get('ok'):
                self.ops.log('update not started, the setup was not saved: %s' % saved.get('error'))
                if self.stop:
                    return self.back_to_card()
                return self.show(NOROOM) if saved.get('error') == 'room' else self.failed()
            self.copy = saved['copy']
            if self.stop:
                return self.back_to_card()
            self.part(0)
            self.show(FETCHING, title=t('Downloading %s') % self.update['name'], sub=t('Kodi closes, updates and opens again by itself'), done='')
            path = self.ops.fetch(self.update, self._downloaded)
            if not path or self.stop:
                return self.back_to_card(path)
            if not self.ops.good(path, self.update):
                self.ops.log('update: the file failed its check, not run')
                return self.failed(path)
            if self.stop:      # Cancel while the file was looked at
                return self.back_to_card(path)
            self.show(CLOSING)      # from here on there is no way out
            self.ops.install(path, {'build': self.update['number'], 'to': number(self.update['name']), 'from': self.mine, 'copy': self.copy})
        except Exception as error:      # noqa: BLE001
            self.ops.log('update failed: ' + type(error).__name__)
            return self.failed(path)
        self.ops.quit()

    def tidy(self, path=''):
        """Nothing was changed, so the copy with the sign-ins and the file have no use."""
        for work, thing in ((self.ops.remove, path), (self.ops.forget, self.copy)):
            if thing:
                try:
                    work(thing)
                except Exception as error:      # noqa: BLE001
                    self.ops.log('update: not tidied: ' + type(error).__name__)
        self.copy = ''

    def failed(self, path=''):
        self.tidy(path)
        self.show(FAILED, title=t('Update did not finish'), sub=t('Nothing was changed.'))

    def back_to_card(self, path=''):
        self.tidy(path)
        if self.leaving:
            return self.close()
        self.show(READY, **self.card)

    # -- the person
    def press(self, ident):
        if ident == LEAVE:
            self.leave()
        elif self.state == CURRENT and ident == AGAIN or self.state == NOCHECK and ident == TRY or self.state == FAILED and ident == TRY and self.update is None:
            self.check()
        elif self.state == READY and ident == NOW or self.state == FAILED and ident == TRY or self.state == NOROOM and ident == ROOM_TRY:
            self.go()
        elif self.state == FETCHING and ident == STOP:
            self.stop = True
        elif ident in (CLOSE, LATER, ROOM_CLOSE) and self.state in (CURRENT, READY, NOCHECK, FAILED, NOROOM):
            self.close()

    def leave(self):
        """Back, Escape or the arrow. While something is on its way it is stopped first and nothing is changed; once Kodi is closing there is no way out."""
        if self.state == SAVING:
            self.stop = self.leaving = True
        elif self.state == FETCHING:
            self.stop = True
        elif self.state != CLOSING:
            self.close()


# ---- the next start --------------------------------------------------------------------------------------------------------------------------------------------------------------
class Afterwards(Page):
    """The old version came back. With the setup (BACK), or without it (NOCOPY): then a choice is needed, so Back and Escape do nothing. The copy is only ever read here."""
    def __init__(self, note, mine, *given):
        Page.__init__(self, *given)
        self.note, self.mine, self.busy = note, number(mine), False

    def open(self, state=None):
        state = state or outcome(self.note, None)
        if state == BACK:
            self.show(BACK, title=t('Went back to Version %s') % self.mine, later=t('Check for updates will offer Version %s again.') % self.note.get('to', ''))
        else:
            self.show(NOCOPY, title=t('Back on Version %s') % self.mine)

    def press(self, ident):
        if self.busy:
            return
        if self.state == BACK and ident == BACK_REPORT or self.state == NOCOPY and ident == COPY_REPORT:
            self.ops.report()      # over the card: it is still there afterwards, and still wants its answer
        elif self.state == BACK and ident == BACK_CLOSE or self.state == NOCOPY and ident == COPY_LEAVE:
            self.ops.done()
            self.close()
        elif self.state == NOCOPY and ident == COPY_TRY:
            self.busy = True
            self.begin(self._again)

    def _again(self):
        try:
            loaded = self.ops.load(self.note.get('copy', ''))
        except Exception as error:      # noqa: BLE001
            self.ops.log('the setup copy was not loaded: ' + type(error).__name__)
            loaded = False
        if loaded is None:
            return      # Kodi is closing: no more presses
        self.busy = False
        self.open(BACK if loaded else NOCOPY)

    def leave(self):
        if self.state == BACK:
            self.press(BACK_CLOSE)


def updated(note):
    """The small message after a good update: (heading, line)."""
    return t('Updated to Version %s') % note.get('to', ''), t('Everything is as you left it.')


# ---- Kodi's window -----------------------------------------------------------------------------------------------------------------------------------------------------------
def window(make):
    """The Kodi window that runs one of the two pages: make(paint, aim, part, begin, close) -> the page."""
    import threading
    import xbmc
    import xbmcgui
    from updater import stay_on

    class Window(xbmcgui.WindowXMLDialog):
        page = None

        def onInit(self):
            if self.page is None:
                self.page = make(self.paint, lambda ident: stay_on(self, ident, xbmc.sleep), self.part,
                                 lambda work: threading.Thread(target=work, name='kodi-windows-safe-update', daemon=True).start(), self.close)
                self.page.open()

        def paint(self, props):
            for name in KEYS if 'up.state' in props else props:      # a new state: what the last one said goes, the state itself comes last
                if name != 'up.state':
                    self.setProperty(name, props.get(name, ''))
            if 'up.state' in props:
                self.setProperty('up.state', props['up.state'])

        def part(self, percent):
            try:
                self.getControl(BAR).setPercent(percent)
            except Exception:      # noqa: BLE001  the bar is only drawn in two of the states
                pass

        def onClick(self, ident):
            self.page.press(ident)

        def onAction(self, action):
            if action.getId() in (9, 10, 92):
                self.page.leave()
    return Window
