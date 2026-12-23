"""Windows-only: the add-on settings page's title, "<add-on> settings" with its icon (Version 1.2 board 4).

Beta 1 (Dailymotion): the title read a bare "settings": the page asked System.AddonTitle of Window.Property(Addon.ID), which Kodi never sets in its add-on
settings dialog. Kodi writes its own heading, "Settings - Dailymotion", into the dialog's label 2. The page runs this when it opens: the name after the first
" - " goes in Home's kr.addonsettings.name and the add-on's icon (found by that name through JSON-RPC) in kr.addonsettings.icon. The page clears both when
it closes. Until then it shows Kodi's own heading, which has the name too.
"""
import json

NAME, ICON = 'kr.addonsettings.name', 'kr.addonsettings.icon'


def name_from_heading(heading):
    """'Settings - Dailymotion' -> 'Dailymotion' (the name may itself hold ' - '); a heading without ' - ' is the name."""
    head, sep, rest = (heading or '').partition(' - ')
    return (rest if sep else head).strip()


def icon_for(name, addons):
    """The thumbnail of the installed add-on called `name` (Addons.GetAddons with name and thumbnail), or ''."""
    for addon in addons or []:
        if (addon.get('name') or '').strip() == name:
            return addon.get('thumbnail') or ''
    return ''


def run(xbmc, xbmcgui):
    home = xbmcgui.Window(10000)
    name = name_from_heading(xbmc.getInfoLabel('Control.GetLabel(2)'))
    if not name:
        return
    home.setProperty(NAME, name)
    try:
        answer = json.loads(xbmc.executeJSONRPC(json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': 'Addons.GetAddons',
                                                            'params': {'enabled': 'all', 'properties': ['name', 'thumbnail']}})))
        icon = icon_for(name, (answer.get('result') or {}).get('addons'))
    except Exception:
        icon = ''
    if icon:
        home.setProperty(ICON, icon)
