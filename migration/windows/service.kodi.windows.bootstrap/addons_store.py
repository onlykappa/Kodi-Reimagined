"""Version 1.2 Set 1, the small steps of the Add-ons browser (AddonBrowser.xml, migration/windows/ui/addonstore.py).

repo_search(): board 5 screen 2B, Search repositories. The keyboard opens; repositories already on this PC whose name or id holds the words are offered,
and the one picked opens in the browser (addons://<id>/). With one match it opens straight away; with none a card says so and offers another try.

auto(): board 7 screen 3, Automatic updates: Kodi's own setting general.addonupdates (0 install them, 1 notify, 2 never) in plain words, read and written
through JSON-RPC. auto('label') only writes the current choice to the Home property kw.addons.auto for the row's grey value.
"""
import addons_data as data
from shared import t

CHOICES = (  # Kodi's value, name, grey line (board 7)
    (0, 'Install them for me', 'New versions go in on their own'),
    (1, 'Just tell me', 'You choose when to update'),
    (2, 'Never check', 'No checking and no messages'),
)
SETTING = 'general.addonupdates'
PROPERTY = 'kw.addons.auto'


def name_of(value):
    for v, name, _ in CHOICES:
        if v == value:
            return t(name)
    return ''


def pick_list():
    """The shared pick list (Version 1.2 board popups-02) from the bootstrap add-on, or None (then Kodi's box)."""
    try:
        import os
        import sys
        import xbmcaddon
        lib = os.path.join(xbmcaddon.Addon('service.kodi.ios.bootstrap').getAddonInfo('path'), 'resources', 'lib')
        if lib not in sys.path:
            sys.path.append(lib)
        import pick_list as module
        return module
    except Exception:
        return None


def matching(repos, text):
    words = (text or '').lower().split()
    return [r for r in repos if words and all(w in ((r.get('name') or '') + ' ' + r.get('addonid', '')).lower() for w in words)]


def repo_search():
    import xbmc
    import xbmcgui
    import set_controls as ui
    listed = data.rpc(xbmc, 'Addons.GetAddons', {'type': 'xbmc.addon.repository', 'enabled': True, 'properties': ['name']}).get('addons') or []
    repos = sorted(listed, key=lambda r: (r.get('name') or r.get('addonid', '')).lower())
    text, found = '', []
    while not found:
        text = xbmcgui.Dialog().input(t('Search repositories'), text)
        if not text.strip():
            return
        found = matching(repos, text)
        if not found and not ui.ask(t('Nothing found'), t('No repository on this PC is called \u201c%s\u201d. To look for an add-on, use Search add-ons on the Add-ons page.') % text.strip(),
                                    t('Close'), t('Search again')):
            return
    if len(found) > 1:
        names = [r.get('name') or r['addonid'] for r in found]
        heading = t('%d repositories found') % len(found)
        picker = pick_list()
        pick = picker.select(heading, names, fallback=lambda: xbmcgui.Dialog().select(heading, names)) if picker else xbmcgui.Dialog().select(heading, names)
        if pick < 0:
            return
        found = [found[pick]]
    open_repo(xbmc, found[0]['addonid'])


def open_repo(xbmc, addonid):
    """The repository's page. Kodi's address for it is addons://<id>/; addons://repos/<id>/ is the list of repositories again. Container.Update reaches only the window on
    the screen, so it waits until the boxes are gone and the add-on browser is there again; without the browser the page opens in a new one."""
    folder = 'addons://%s/' % addonid
    for _ in range(20):
        if not xbmc.getCondVisibility('System.HasActiveModalDialog'):
            break
        xbmc.sleep(100)
    if xbmc.getCondVisibility('Window.IsActive(addonbrowser)'):
        xbmc.executebuiltin('Container.Update(%s)' % folder)
    else:
        xbmc.executebuiltin('ActivateWindow(addonbrowser,%s,return)' % folder)


def current(kodi):
    try:
        return int(data.rpc(kodi, 'Settings.GetSettingValue', {'setting': SETTING}).get('value'))
    except (TypeError, ValueError):
        return None


def auto(argv=()):
    import xbmc
    import xbmcgui
    home = xbmcgui.Window(10000)
    value = current(xbmc)
    if list(argv[:1]) == ['label']:
        home.setProperty(PROPERTY, name_of(value))
        return
    rows = []
    for v, name, line in CHOICES:
        item = xbmcgui.ListItem(name, line)
        rows.append(item)
    preselect = [v for v, _, _ in CHOICES].index(value) if value in [v for v, _, _ in CHOICES] else -1
    picker = pick_list()
    plain = lambda: xbmcgui.Dialog().select(t('Automatic updates'), rows, preselect=preselect, useDetails=True)
    pick = picker.select(t('Automatic updates'), [t(name) for _, name, _ in CHOICES], preselect=preselect, details=[t(line) for _, _, line in CHOICES],
                         fallback=plain) if picker else plain()
    if pick < 0:
        return
    data.rpc(xbmc, 'Settings.SetSettingValue', {'setting': SETTING, 'value': CHOICES[pick][0]})
    home.setProperty(PROPERTY, t(CHOICES[pick][1]))
