"""RunScript(service.kodi.ios.bootstrap,section_page,<section>): Settings › Interface / Player / Media / Services /
System / PVR / Games as a page of category rows (portrait/IOSSection.xml; owner-approved mockup board 1). Tapping a row
opens Kodi's own settings window on that category. section_rows.py has the words and icons."""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, 'resources', 'lib'))
import section_rows as sr
import settings_catalog as cat
import settings_category as sc
from reimagined_words import t

BACK = (9, 10, 92, 110)
ROW_BASE = 9600


def rpc(xbmc, method, params=None):
    answer = json.loads(xbmc.executeJSONRPC(json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params or {}})))
    return answer.get('result')


def run(section):
    import xbmc
    import xbmcgui
    if section not in sr.SECTIONS:
        return
    title, window, _ = sr.SECTIONS[section]
    categories = (rpc(xbmc, 'Settings.GetCategories', {'section': section, 'level': 'standard'}) or {}).get('categories') or []
    settings_of = lambda cat: (rpc(xbmc, 'Settings.GetSettings', {'level': 'standard', 'filter': {'section': section, 'category': cat}}) or {}).get('settings') or []
    import xbmcvfs
    profile = xbmcvfs.translatePath('special://profile/')
    rows = sr.with_extra(section, sr.rows(categories, settings_of), cat.LEVEL_NAMES.get(sc.level_of(profile), 'Standard'))

    class Page(xbmcgui.WindowXMLDialog):
        def onInit(self):
            self.setProperty('title', title)
            for key, value in sr.properties(section, rows).items():
                self.setProperty(key, value)

        def pick_level(self, n):
            import choice_sheet
            current = sc.level_of(profile)
            names = list(cat.LEVELS)
            spec = {'heading': t('Settings level'), 'check': True, 'foot': t(cat.LEVEL_NOTE[current]),
                    'rows': [{'label': t(cat.LEVEL_NAMES[lv]), 'detail': t(cat.LEVEL_HELP[lv]), 'current': lv == current} for lv in names]}
            pick = choice_sheet.choose(spec, xbmcgui=xbmcgui)
            if 0 <= pick < len(names) and names[pick] != current:
                sc.save_level(profile, names[pick])
                rows[n - 1]['sub'] = cat.LEVEL_NAMES[names[pick]]
                self.setProperty('sec.%d.sub' % n, rows[n - 1]['sub'])

        def leave(self):
            home = xbmcgui.Window(10000)
            if home.getProperty('Settings.Search.Return'):      # a search result led here: the results come back at once (settings_search.py)
                home.setProperty('Settings.Search.Return', 'back')
            self.close()

        def onAction(self, action):
            if action.getId() in BACK:
                self.leave()

        def onClick(self, control):
            if control == 9001:
                self.leave()
            elif ROW_BASE < control <= ROW_BASE + len(rows):
                chosen = rows[control - ROW_BASE - 1]
                if chosen['id'] == sr.LEVEL_ROW:     # the Settings level picker (board L), then this page stays open with the new level under the row
                    self.pick_level(control - ROW_BASE)
                    return
                xbmcgui.Window(10000).setProperty('Settings.Search.Next', '1')
                self.close()
                if chosen['id'] == sr.TEST_SUBTITLES:   # a row of ours: the sample player
                    xbmc.executebuiltin('RunScript(service.kodi.ios.bootstrap,subtitle_test)')
                    return
                # Opened from a row: the page shows just that category (its chip row is hidden), titled with its name.
                # Our own page for the category (settings_category.py: groups, one line a row, pickers); Kodi's own window only if that page cannot be made.
                xbmc.executebuiltin('RunScript(service.kodi.ios.bootstrap,settings_category,%s,%s)' % (section, chosen['id']))

    page = Page('IOSSection.xml', HERE, 'Default', '1080i')
    page.doModal()
    del page


if __name__ == '__main__':
    run(sys.argv[1] if len(sys.argv) > 1 else '')
