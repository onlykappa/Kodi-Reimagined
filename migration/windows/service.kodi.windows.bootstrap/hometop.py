"""The Home key on the Home window: jump to the hero's Play button of the tab being shown (PC #119 T033: the keymap's one fixed target only worked on the Home tab)."""

HEROES = {'': 4001, 'movies': 14001, 'tv': 24001}


def run(xbmc=None):
    if xbmc is None:
        import xbmc
    tab = xbmc.getInfoLabel('Window(Home).Property(Portrait.Tab)') or ''
    xbmc.executebuiltin('SetFocus(%d)' % HEROES.get(tab, 4001))


PILLS = {'': 101, 'movies': 102, 'tv': 104}      # the tab pill of the tab being shown (ui/home.py TAB_IDS)
ANY_PILL = ' | '.join('Control.HasFocus(%d)' % n for n in range(101, 107))


def tabkey(xbmc=None):
    """The Tab key on the Home window: from the page, focus the tab pill of the tab being shown; from a pill, back to the hero's Play.

    The wheel and the Up key are the same action to Kodi, so Up from the hero must stay inert (the wheel scrolling up must never land on the pills, owner 2026-12-11); this key is the
    keyboard's way to the top row instead (PC #122: no key path from the hero to the tabs)."""
    if xbmc is None:
        import xbmc
    if xbmc.getCondVisibility(ANY_PILL):
        run(xbmc)
        return
    tab = xbmc.getInfoLabel('Window(Home).Property(Portrait.Tab)') or ''
    xbmc.executebuiltin('SetFocus(%d)' % PILLS.get(tab, 101))
