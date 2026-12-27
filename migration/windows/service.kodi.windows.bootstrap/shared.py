"""The words in the chosen language (t), and a module of the bootstrap add-on's shared lib (service.kodi.ios.bootstrap/resources/lib), or None when it cannot load."""


def module(name):
    try:
        import importlib
        import os
        import sys
        import xbmcaddon
        lib = os.path.join(xbmcaddon.Addon('service.kodi.ios.bootstrap').getAddonInfo('path'), 'resources', 'lib')
        if lib not in sys.path:
            sys.path.append(lib)
        return importlib.import_module(name)
    except Exception:
        return None


def words():
    """reimagined_words (the shared lib), or None when it cannot load."""
    try:
        import reimagined_words
        return reimagined_words
    except ImportError:
        return module('reimagined_words')


def t(english, ctx=''):
    found = words()
    return found.t(english, ctx) if found else english


def dialog():
    """Kodi's dialog; its yes/no and OK boxes are the approved card (board download-4, win_dialogs) when the shared lib loads."""
    import xbmcgui
    cards = module('win_dialogs')
    return cards.wrap(xbmcgui.Dialog()) if cards else xbmcgui.Dialog()
