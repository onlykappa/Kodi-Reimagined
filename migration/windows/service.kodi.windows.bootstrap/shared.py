"""A module of the bootstrap add-on's shared lib (service.kodi.ios.bootstrap/resources/lib), or None when it cannot load."""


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
