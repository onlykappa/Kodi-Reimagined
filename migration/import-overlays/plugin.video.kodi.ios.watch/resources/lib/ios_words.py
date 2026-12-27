"""The app's words (Version 1.3), read from the bootstrap add-on's shared lib; English when that is not there."""
import os
import sys


def t(english):
    try:
        from reimagined_words import t as word
    except ImportError:
        addons = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
        shared = os.path.join(addons, 'service.kodi.ios.bootstrap', 'resources', 'lib')
        if not os.path.isdir(shared):
            return english
        sys.path.append(shared)
        from reimagined_words import t as word
    return word(english)
