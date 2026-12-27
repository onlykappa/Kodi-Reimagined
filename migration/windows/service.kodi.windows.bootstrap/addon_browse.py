"""Pages inside an outside (third-party) add-on, board addon-windows-01: the two things the skin cannot find out by itself, and the one list of our own add-ons.

The page is skin XML (migration/windows/ui/addonbrowse.py). This watcher only sets, on the Videos window:
  AB.Id      the add-on the properties are about
  AB.Root    plugin://<id>/, so the page can tell the add-on's front page from a folder whose address also ends in "/"
  AB.Line    the add-on's own one-line summary, AB.Fanart its own background picture (both may be empty)
If a deeper folder was opened directly (a favourite) and got the front page's cards, it is changed to the simple list once. Without this watcher the page still works: such a
folder then shows as cards, and the front page has no summary line. Never raises, logs no address. Compatible with Kodi's embedded Python 3.8.
"""
import re

# Everything the app ships that can list folders (addon-plan.json, the provider and Loop add-ons, the overlays, the rig's preview). Their pages keep their look.
# scripts/test_v13b_browsing.py compares this with the source locks, so a newly bundled add-on cannot be forgotten.
OWN = ('plugin.googledrive', 'plugin.program.autocompletion', 'plugin.video.dailymotion_com', 'plugin.video.elementum', 'plugin.video.jacktook', 'plugin.video.jetproxy',
       'plugin.video.kodi.ios.watch', 'plugin.video.kodi.windows.preview', 'plugin.video.loopguide', 'plugin.video.looptv', 'plugin.video.otaku', 'plugin.video.pov',
       'plugin.video.prism', 'plugin.video.the-loop', 'plugin.video.thecrew', 'plugin.video.themoviedb.helper', 'plugin.video.umbrella', 'script.embuary.helper',
       'script.embuary.info', 'script.globalsearch', 'script.module.magneto', 'script.module.resolveurl', 'script.skinvariables', 'script.texturemaker')
CARDS, LIST = 54, 57                 # addonbrowse.py's front page cards and simple list
POLL = 0.25
TAG = re.compile(r'\[/?(?:B|I|LIGHT|UPPERCASE|LOWERCASE|CAPITALIZE|CR|COLOR[^\]]*)\]', re.I)


def outside(name):
    """True for an add-on the app does not ship."""
    return bool(name) and name.lower() not in OWN


def root_of(name):
    return 'plugin://%s/' % name


def is_front(name, path):
    """The add-on's own first page; Kodi adds ?content_type=video when the add-on serves more than one kind of media."""
    return path.lower() in (root_of(name).lower(), root_of(name).lower() + '?content_type=video')


def one_line(text):
    """A summary as one plain line."""
    return ' '.join(TAG.sub(' ', text or '').split())


class Watcher:
    def __init__(self, xbmc, facts):
        self.xbmc, self.facts, self.known = xbmc, facts, ''

    def step(self, window):
        """One look. Returns 'list' when a deeper folder was moved off the front page's cards, 'facts' when a new add-on was met, else None."""
        shown = lambda condition: bool(self.xbmc.getCondVisibility(condition))
        if not shown('Window.IsActive(videos)'):
            return None
        name, path = self.xbmc.getInfoLabel('Container.PluginName') or '', self.xbmc.getInfoLabel('Container.FolderPath') or ''
        if not outside(name) or not path.lower().startswith(root_of(name).lower()):
            return None
        done = None
        cards = 'Control.IsVisible(%d)' % CARDS
        if not is_front(name, path) and shown(cards):
            if shown('System.HasActiveModalDialog'):
                return None
            self.xbmc.executebuiltin('Container.SetViewMode(%d)' % LIST)      # before AB.Root: that property hides the cards
            if shown(cards):
                return 'list'                                                 # not changed yet: look again, the cards stay on screen until it is
            done = 'list'
        if self.known != name or window.getProperty('AB.Id') != name:
            line, fanart = self.facts(name)
            for key, value in (('AB.Line', one_line(line)), ('AB.Fanart', fanart), ('AB.Root', root_of(name)), ('AB.Id', name)):
                if value:
                    window.setProperty(key, value)
                else:
                    window.clearProperty(key)
            self.known = name
            done = done or 'facts'
        return done


def addon_facts(name):
    import xbmcaddon
    try:
        addon = xbmcaddon.Addon(name)
        return addon.getAddonInfo('summary'), addon.getAddonInfo('fanart')
    except Exception:
        return '', ''


def run(xbmc, monitor, log, window=None, facts=addon_facts):
    """For the life of Kodi, on its own thread."""
    watcher = Watcher(xbmc, facts)
    failed = False
    last = None
    while not monitor.waitForAbort(POLL):
        try:
            if window is None:
                import xbmcgui
                window = xbmcgui.Window(10025)
            done = watcher.step(window)
            if done == 'list' and last != 'list':
                log('Kodi Windows add-on pages: a deeper folder opened as cards, changed to the list')
            last = done
        except Exception as error:
            if not failed:
                failed = True
                log('Kodi Windows add-on pages: ' + type(error).__name__)
            if monitor.waitForAbort(5):
                return
