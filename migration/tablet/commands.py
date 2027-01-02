"""The commands of a tablet's sideways pages (scripts/tablet_pages.py). Those are the Windows pages: they take their words from the add-on service.kodi.windows.bootstrap and
call its scripts, so a phone package carries a small copy of it under the same name (scripts/tablet_addon.py). It has no service: nothing of it runs by itself.

A command that is not in the two lists does nothing and writes one line into the log."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PHONE = 'RunScript(service.kodi.ios.bootstrap,%s)'
ON_PHONE = {                # the phone has its own: these open that
    'playontv': PHONE % 'cast', 'tvbusy': PHONE % 'cast', 'report': PHONE % 'report_page', 'update': PHONE % 'check_updates',
    'videosettings': PHONE % 'picture_page',      # Windows keeps the colour level in a table of its own, a phone in Kodi
    'addons_update': PHONE % 'addon_updates', 'addons_update_all': PHONE % 'addon_updates',
}
RUNS = {                    # command: (script, function, the words it is given)
    'subtitlekey': ('subtitle_key', 'show', lambda w: ()),
    'person': ('person_page', 'run', lambda w: ()),
    'trailer': ('trailer_page', 'run', lambda w: ()),
    'addons': ('addons_home', 'show', lambda w: ()),
    'addons_list': ('addons_list', 'show', lambda w: ('search' if w[:1] == ['search'] else 'list',)),
    'addons_zip': ('addons_zip', 'show', lambda w: ()),
    'addons_repo_search': ('addons_store', 'repo_search', lambda w: ()),
    'addons_auto': ('addons_store', 'auto', lambda w: (w,)),
    'preintegrated': ('preintegrated', 'show', lambda w: ()),
    'setpage': ('set_page', 'show', lambda w: (w[0],)),
    'open_first': ('set_extra', 'open_first', lambda w: ()),
    'files': ('file_manager', 'show', lambda w: ()),
    'events_page': ('events_page', 'show', lambda w: ()),
    'custom': ('switch_pages', 'show', lambda w: (w[0],)),
    'subtitlesettings': ('track_pages', 'show', lambda w: ('subtitle',)),
    'audiosettings': ('track_pages', 'show', lambda w: ('audio',)),
    'saturation': ('saturation', 'run', lambda w: (w,)),
    'hometop': ('hometop', 'run', lambda w: ()),
    'hometab': ('hometop', 'tabkey', lambda w: ()),
    'showtop': ('showtop', 'run', lambda w: ()),
    'showfocus': ('showtop', 'focus', lambda w: (w[0],)),
    'favourite': ('favourite', 'run', lambda w: (w,)),
}
WITH_KODI = {               # the same, given Kodi's modules first
    'subtitlekeystate': ('subtitle_key', 'publish', ('xbmc', 'xbmcgui', 'xbmcaddon', 'xbmcvfs'), lambda w: ()),
    'addon_settings_title': ('addon_settings_title', 'run', ('xbmc', 'xbmcgui'), lambda w: ()),
    'osdskip': ('osd_keys', 'skip', ('xbmc',), lambda w: (w[0],)),
    'osdcards': ('osd_keys', 'cards', ('xbmc',), lambda w: ()),
}
INSTALL = {'watch_install': 'watch', 'watch_update': 'update', 'install_card': 'card', 'same_addon': 'same', 'restart_card': 'restart'}
for _name, _step in INSTALL.items():
    WITH_KODI[_name] = ('install_watch', 'main', ('xbmc', 'xbmcgui', 'xbmcvfs', 'xbmcaddon'), lambda w, step=_step: ([step, w[0]],))
NEEDS_WORD = frozenset(('setpage', 'custom', 'showfocus', 'osdskip')) | frozenset(INSTALL)


def run(command, words, xbmc, load=__import__):
    """True when something was opened."""
    if command in ON_PHONE:
        xbmc.executebuiltin(ON_PHONE[command])
        return True
    known = command in RUNS or command in WITH_KODI
    if not known or (command in NEEDS_WORD and not words):
        xbmc.log('Kodi tablet: nothing here for the command %s' % str(command)[:40], xbmc.LOGINFO)
        return False
    if command in RUNS:
        script, function, given = RUNS[command]
        before = ()
    else:
        script, function, modules, given = WITH_KODI[command]
        before = tuple(load(name) for name in modules)
    module = load(script)
    if command == 'custom' and words[0] not in module.PAGES:
        return False
    getattr(module, function)(*(before + tuple(given(words))))
    return True


def main(argv):
    """Behind the app lock and the tap guard, as on Windows (service.guarded)."""
    import xbmc
    if len(argv) < 2:
        return
    import xbmcaddon
    import xbmcgui
    sys.path.insert(0, HERE)
    lib = os.path.join(xbmcaddon.Addon('service.kodi.ios.bootstrap').getAddonInfo('path'), 'resources', 'lib')
    if lib not in sys.path:
        sys.path.append(lib)
    guard = None
    try:
        import page_guard
        guard = page_guard.start(xbmc, xbmcgui, argv[1], argv[2:], page_guard.WINDOWS_PAGES)
        if guard is False:
            return
    except Exception:                  # the page opens without the tap guard, never past the lock
        if xbmc.getCondVisibility('System.HasLocks') and not xbmc.getCondVisibility('System.IsMaster'):
            xbmc.log('Kodi tablet: %s kept shut, the lock could not be checked' % argv[1], xbmc.LOGWARNING)
            return
    try:
        run(argv[1], argv[2:], xbmc)
    finally:
        if guard:
            guard.end()


if __name__ == '__main__':
    main(sys.argv)
