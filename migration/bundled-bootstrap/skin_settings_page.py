"""RunScript(service.kodi.ios.bootstrap,skin_settings_page[,<section>]): Skin Settings (Arctic Fuse's settings) as
portrait pages. With no section: the sections as rows (the section page, IOSSection.xml); with one: that section's
entries as a list (IOSSkinList.xml). The entries, their values and levels come from Fuse's own
Includes_SkinSettings.xml (skin_settings.py), so they are always what Fuse offers. Owner-approved mockup boards 5-6."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, 'resources', 'lib'))
from reimagined_words import t
import section_rows as sr
import skin_settings as ss
sys.path.insert(0, HERE)
from settings_category import set_title

BACK = (9, 10, 92, 110)
ROW_BASE = 9600
INCLUDES = 'special://skin/1080i/Includes_SkinSettings.xml'


def entries_by_include(xbmcvfs):
    handle = xbmcvfs.File(INCLUDES)
    try:
        return ss.parse(handle.read())
    finally:
        handle.close()


def skin_expressions(xbmcvfs):
    """The skin's <expression> definitions (every 1080i XML file that has one), for ss.expand."""
    folder = xbmcvfs.translatePath('special://skin/1080i/')
    texts = []
    try:
        for name in os.listdir(folder):
            if name.lower().endswith('.xml'):
                with open(os.path.join(folder, name), encoding='utf-8', errors='replace') as f:
                    text = f.read()
                if '<expression' in text:
                    texts.append(text)
    except OSError:
        pass
    return ss.expressions(texts)


def plain(label):
    """A Fuse label shortened for one line: "- Customise highlight colour" reads "Highlight colour" (the dash only marks it as a sub-setting of the one above)."""
    text = label.strip()
    if text.startswith('- '):
        text = text[2:]
    for lead in ('Customise ', 'Customize '):
        if text.startswith(lead) and len(text) > len(lead):
            text = text[len(lead)].upper() + text[len(lead) + 1:]
    return text


def run(section=None):
    import xbmc
    import xbmcgui
    import xbmcvfs

    exprs = skin_expressions(xbmcvfs)
    test = lambda condition: xbmc.getCondVisibility(ss.expand(condition, exprs))
    text = lambda s: (xbmc.getInfoLabel(s) if '$' in s else s) if s else ''
    level = ss.level_from(xbmc.getInfoLabel('Skin.String(Skin.SettingsLevel)'))
    groups = entries_by_include(xbmcvfs)

    if section is None:
        def build():
            lvl = ss.level_from(xbmc.getInfoLabel('Skin.String(Skin.SettingsLevel)'))
            rows = []
            for index, name, include, icon, tint in ss.SECTIONS:
                shown = [e for e in ss.visible_entries(groups.get(include, []), lvl, test) if e['kind'] != 'title']
                if shown:
                    rows.append({'id': str(index), 'name': t(name), 'sub': t('%d settings') % len(shown), 'icon': icon, 'tint': tint})
            # Fuse shows more settings at Advanced and Expert; this row cycles Standard > Advanced > Expert.
            rows.append({'id': 'level', 'name': t('Settings Level'), 'sub': t('%s · tap to show %s') % (t(ss.LEVEL_NAMES[lvl]), t('more') if lvl < 3 else t('fewer')),
                         'icon': 'sliders.png', 'tint': sr.SILVER})
            props = {'title': t('Skin Settings'), 'foot': t('Kodi Reimagined. Settings Level decides how many settings each section shows.' if os.name == 'nt' else
                                  'Kodi iOS Reimagined. Settings Level decides how many settings each section shows.'),
                     'rows': str(max(1, min(len(rows), sr.MAX_ROWS)))}
            for n in range(1, sr.MAX_ROWS + 1):
                r = rows[n - 1] if n <= len(rows) else {}
                for key in ('name', 'sub', 'icon', 'tint'):
                    props['sec.%d.%s' % (n, key)] = r.get(key, '')
            return rows, props

        class Landing(xbmcgui.WindowXMLDialog):
            def onInit(self):
                self.refresh()

            def refresh(self):
                self.rows, props = build()
                for key, value in props.items():
                    self.setProperty(key, value)

            def onAction(self, action):
                if action.getId() in BACK:
                    self.close()

            def onClick(self, control):
                if control == 9001:
                    self.close()
                elif ROW_BASE < control <= ROW_BASE + len(self.rows):
                    chosen = self.rows[control - ROW_BASE - 1]
                    if chosen['id'] == 'level':
                        lvl = ss.level_from(xbmc.getInfoLabel('Skin.String(Skin.SettingsLevel)'))
                        xbmc.executebuiltin('Skin.SetString(Skin.SettingsLevel,%d)' % (lvl % 3 + 1))
                        xbmc.sleep(200)
                        self.refresh()
                    else:
                        xbmc.executebuiltin('RunScript(service.kodi.ios.bootstrap,skin_settings_page,%s)' % chosen['id'])

        page = Landing('IOSSection.xml', HERE, 'Default', '1080i')
        page.doModal()
        del page
        return

    chosen = next((s for s in ss.SECTIONS if str(s[0]) == str(section)), None)
    if chosen is None:
        return
    _, name, include, _, _ = chosen

    class Listing(xbmcgui.WindowXMLDialog):
        def onInit(self):
            self.setProperty('title', name)
            self.fill()

        def current(self):
            return ss.visible_entries(groups.get(include, []), ss.level_from(xbmc.getInfoLabel('Skin.String(Skin.SettingsLevel)')), test)

        def fill(self, keep=None):
            self.entries = self.current()
            if os.name == 'nt':      # the large title is the list's first row on the PC (settings_category.titled)
                self.entries = [{'kind': 'title', 'label': '', 'hero': {'title': name}}] + self.entries
            items = []
            for i, e in enumerate(self.entries):
                label = plain(text(e['label']))
                item = xbmcgui.ListItem(label)
                item.setProperty('kind', e['kind'])
                if e.get('hero'):
                    set_title(item, e['hero'])
                if e['kind'] != 'title':      # the rounded group: the first and last row of a run of rows are rounded
                    before = i > 0 and self.entries[i - 1]['kind'] != 'title'
                    after = i + 1 < len(self.entries) and self.entries[i + 1]['kind'] != 'title'
                    item.setProperty('pos', 'mid' if before and after else 'last' if before else 'first' if after else 'only')
                item.setProperty('label', label)
                item.setProperty('value', text(e['value']) if e['kind'] == 'button' else '')
                item.setProperty('on', 'true' if e['kind'] == 'switch' and e['selected'] and test(e['selected']) else '')
                items.append(item)
            lst = self.getControl(9310)
            lst.reset()
            lst.addItems(items)
            if keep is not None and keep < len(items):
                lst.selectItem(keep)
            else:
                first = next((i for i, e in enumerate(self.entries) if e['kind'] != 'title'), 0)
                lst.selectItem(first)

        def onAction(self, action):
            if action.getId() in BACK:
                self.close()

        def onClick(self, control):
            if control == 9001:
                self.close()
            elif control == 9310:
                n = self.getControl(9310).getSelectedPosition()
                if 0 <= n < len(self.entries) and self.entries[n]['kind'] != 'title':
                    for action in ss.click_actions(self.entries[n], test):
                        xbmc.executebuiltin(action)
                    xbmc.sleep(250)
                    self.fill(keep=n)

    page = Listing('IOSSkinList.xml', HERE, 'Default', '1080i')
    page.doModal()
    del page


if __name__ == '__main__':
    run(sys.argv[1] if len(sys.argv) > 1 else None)
