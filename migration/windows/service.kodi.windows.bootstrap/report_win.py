"""Report a problem on the PC (board v1.2/settings-31, choice A): RunScript(service.kodi.windows.bootstrap,report). One file about what went wrong; the person sends it, or not: nothing is
sent from here. Python 3.8.

The page's own steps are the phone's (service.kodi.ios.bootstrap/report_page.py), what goes in is resources/lib/report_rules.py and what stays out report_privacy.py: one set of rules for
both. Here is only what differs: the PC's words, its facts, Documents > Kodi reports (Downloads when Windows refuses Documents), and Show in folder. The window is migration/windows/ui/reportpage.py (IOSWinReport.xml)."""
import os
import sys
import types

from shared import t

SHARED = 'service.kodi.ios.bootstrap'
OWN = 'service.kodi.windows.bootstrap'
WINDOW = 'IOSWinReport.xml'
BACK, MAIN, SECOND, THIRD, PLACE, LIST = 9001, 9811, 9812, 9813, -1, 61      # PLACE: the phone's row that opens the place; here it is only read
SIZE, TEXT_W = 25, 1736                                                       # of the lines "In the file": the font's size and the room they have
DOCUMENTS_ID = '{FDD39AD0-238F-46AF-ADB4-6C85480369C7}'                       # FOLDERID_Documents (follows a Documents folder the person or OneDrive moved)
DOWNLOADS_ID = '{374DE290-123F-4565-9164-39C4925E467B}'                       # FOLDERID_Downloads: Windows' Controlled folder access guards Documents, not this one
START, MAKING, SAVED, FAILED, INSIDE = 'start', 'making', 'saved', 'failed', 'inside'
KEYS = ('rp.state', 'rp.title', 'rp.l1', 'rp.l2', 'rp.head', 'rp.line', 'rp.step', 'rp.place', 'rp.todo', 'rp.main', 'rp.second', 'rp.third')


def reason(said):
    """A provider's reason in the PC's words (the file is always in English)."""
    return {'Refused this phone': 'Refused this PC'}.get(said, said)


def why(kind):
    """(the red card's line, what to do) by report_rules.trouble."""
    if kind == 'room':
        return t('There is no room left on this PC.'), t('Free some space, then try again.')
    if kind == 'folder':
        return t('Windows does not let Kodi save in Documents.'), t('Allow Kodi in Windows Security, then try again.')
    if kind == 'private':
        return t('Something private could not be taken out.'), t('So the file was not kept.')
    return t('Something went wrong on this PC.'), t('Try again in a moment.')


def words(state, android=False, failing=True, version='1.5', step=0, name='', size='', place='', why=('', '')):
    """The window properties of one state; the words that never change stand in the window itself."""
    out = {'rp.state': state, 'rp.title': t('In the file') if state == INSIDE else t('Report a problem')}
    if state == START:
        out.update({'rp.l1': t('Kodi Reimagined %s and this PC') % version, 'rp.main': t('Make the file'),
                    'rp.l2': t('Names and a plain reason, like \u201cRefused this PC\u201d') if failing else t('None are failing right now')})
    elif state == MAKING:
        out.update({'rp.head': t('Making the file'), 'rp.line': t('A few seconds'), 'rp.step': str(step)})
    elif state == SAVED:
        out.update({'rp.head': t('Saved'), 'rp.line': '%s \u00b7 %s' % (name, size), 'rp.place': place, 'rp.todo': t('If you want help, send the file yourself.'),
                    'rp.main': t('Show in folder'), 'rp.second': t('See what is in it'), 'rp.third': t('Done')})
    elif state == FAILED:
        out.update({'rp.head': t('Could not save the file'), 'rp.line': why[0], 'rp.todo': why[1], 'rp.main': t('Try again'), 'rp.second': t('Close')})
    return out


LAYOUT = types.SimpleNamespace(BACK=BACK, MAIN=MAIN, SECOND=SECOND, PLACE=PLACE, LIST=LIST, SIZE=SIZE, WINDOW=WINDOW, KEYS=KEYS, words=words,
                               START=START, MAKING=MAKING, SAVED=SAVED, FAILED=FAILED, INSIDE=INSIDE)


def pages(shared):
    """(the page, its work) on top of the phone's: `shared` is the module report_page."""
    rules = shared.rules

    class Work(shared.Work):
        def failing(self):
            return [(name, reason(said)) for name, said in shared.Work.failing(self)]

        second = False      # True: Windows refused Documents, so it is in Downloads

        def reason(self, error):
            return why(rules.trouble(error))

        def keep(self):
            try:
                return shared.Work.keep(self)
            except Exception as error:
                if rules.trouble(error) != 'folder':
                    raise
                self.ops.log('Report a problem: Documents is refused (%s), Downloads is tried' % type(error).__name__)
                try:
                    path = rules.save(self.report, self.ops.second_folder())
                except Exception as again:
                    raise again if rules.trouble(again) in ('room', 'private') else error      # both refused: the card names Documents and the way out
                self.second = True
                return path

    class Page(shared.Page):
        layout = LAYOUT

        def place(self):
            return '%s \u203a %s' % (t('Downloads', 'folder') if self.work and self.work.second else t('Documents'), rules.FOLDER)

        def first(self):
            """Where the focus goes when the page changes: the white button, on Making the file the only one there is."""
            return {INSIDE: LIST, MAKING: BACK}.get(self.state, MAIN)

        def press(self, control):
            if self.state == SAVED and control == THIRD:
                self.close()
            else:
                shared.Page.press(self, control)

        def where(self):
            self.say(self.place(), os.path.basename(self.work.path))
    Page.Work = Work
    return Page, Work


def system(release, version):
    """'Windows 11': Windows still calls itself 10 there, its build number tells."""
    build = int((version or '0').split('.')[-1] or 0)
    return 'Windows 11' if release == '10' and build >= 22000 else 'Windows ' + release


def facts(build, release, version, cores, memory):
    """The two lines under The version: nothing that names the PC or the person."""
    line = [system(release, version)] + (['%d cores' % cores] if cores else []) + (['%d GB' % round(memory / 2.0 ** 30)] if memory else [])
    return ['Kodi Reimagined 1.5' + (' \u00b7 build %s' % build if str(build or '').isdigit() else ''), ' \u00b7 '.join(line)]


def memory():
    """Bytes of memory in this PC, 0 when Windows does not say."""
    try:
        import ctypes
        count = ctypes.c_ulonglong()
        return count.value * 1024 if ctypes.windll.kernel32.GetPhysicallyInstalledSystemMemory(ctypes.byref(count)) else 0
    except Exception:
        return 0


def documents(known=None, ident=DOCUMENTS_ID, name='Documents'):
    """The person's Documents folder, wherever Windows has it."""
    try:
        if known is None:
            import pc_downloads
            known = pc_downloads._known_folder
        found = known(ident)
        if found:
            return found
    except Exception:
        pass
    return os.path.join(os.path.expanduser('~'), name)


def downloads(known=None):
    return documents(known, DOWNLOADS_ID, 'Downloads')


def show_in_folder(path, start=None):
    """Explorer with the file picked. True when it was asked."""
    if not os.path.isfile(path):
        return False
    try:
        if start is None:
            import subprocess
            start = subprocess.Popen
        start('explorer.exe /select,"%s"' % os.path.normpath(path))      # explorer reads its own line: the quotes go round the path only
        return True
    except OSError:
        return False


def ops(shared, here):
    """What only Kodi and this PC know, on top of the phone's answers."""
    rules, privacy = shared.rules, shared.privacy
    addons = os.path.dirname(os.path.normpath(here))
    names = rules.ADDONS + (OWN,)

    class Ops(shared.Ops):
        def __init__(self):
            import xbmc
            import xbmcvfs
            self.xbmc, self.path, self.android, self.width = xbmc, xbmcvfs.translatePath, False, TEXT_W
            self.profile = self.path('special://profile/')

        def log(self, text):
            self.xbmc.log('Kodi Windows ' + text, self.xbmc.LOGINFO)

        def about(self):
            import json
            import platform
            try:
                with open(os.path.join(here, 'build.json'), encoding='utf-8') as handle:
                    build = json.load(handle).get('build')
            except (OSError, ValueError, AttributeError):
                build = ''
            return facts(build, platform.release(), platform.version(), os.cpu_count(), memory())

        def titles(self):
            return rules.known_titles(self.profile, self.xbmc.executeJSONRPC, names)

        def phrases(self):
            return privacy.Phrases.read([p for p in (os.path.join(addons, name) for name in names) if os.path.isdir(p)])

        def folder(self):
            return os.path.join(documents(), rules.FOLDER)

        def second_folder(self):
            return os.path.join(downloads(), rules.FOLDER)

        def share(self, path):
            return show_in_folder(path)
    return Ops()


def load():
    """The phone's report_page, from the shared add-on."""
    import xbmcaddon
    root = xbmcaddon.Addon(SHARED).getAddonInfo('path')
    for folder in (root, os.path.join(root, 'resources', 'lib')):
        if folder not in sys.path:
            sys.path.append(folder)
    import report_page
    return report_page


def show():
    import xbmcaddon
    shared = load()
    here = xbmcaddon.Addon(OWN).getAddonInfo('path')
    page, _ = pages(shared)
    window = shared.window(ops(shared, here), page)(WINDOW, here, 'Default', '1080i')
    window.doModal()
    if hasattr(window, 'stop'):
        window.stop.set()
    del window
