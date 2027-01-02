"""Stands in for Windows' colour table: a phone's Kodi has the built-in SetVideoSaturation. Kodi's own video settings page asks it with the command `saturation`."""
import re

LEVEL = 'WinSaturation'         # the same Home property as on Windows
LOW, HIGH = -50, 50


def run(words):
    """`LEVEL` or `step,+5`, as in the Windows add-on."""
    import xbmc
    import xbmcgui
    import picture
    home = xbmcgui.Window(10000)
    level = 0
    try:
        if words and words[0] == 'step':
            now = re.search(r'-?\d+', home.getProperty(LEVEL) or '0')
            level = (int(now.group(0)) if now else 0) + int(words[1])
        elif words:
            level = int(float(words[0]))
    except (IndexError, ValueError):
        pass
    level = max(LOW, min(HIGH, level))
    xbmc.executebuiltin(picture.builtin(level))
    home.setProperty(LEVEL, '%+d' % level)
