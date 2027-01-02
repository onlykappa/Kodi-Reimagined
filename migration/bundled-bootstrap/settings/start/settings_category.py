"""RunScript(service.kodi.ios.bootstrap,settings_category,<section>,<category>): one Kodi settings category (Display, Subtitles, Videos, Network ...) as a portrait page (owner-approved
docs/design/settings-redesign-mockups.html boards D, E and K). Replaces Kodi's own category window (flat rows, a tab strip, left and right arrows): groups with a title, one line per row with
the value in grey on the right, a switch that toggles in place, a picker sheet for a choice, a number that steps, the keyboard for text. What the page holds comes from Kodi itself
(settings_catalog.py); anything this page cannot edit (folders, add-ons, actions, multi-choice) opens Kodi's own dialog. Drawn in portrait/IOSSkinList.xml (skin_list_page)."""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, 'resources', 'lib'))
import settings_catalog as cat
import section_rows as sr
from reimagined_words import t

BACK = (9, 10, 92, 110)
LIST = 9310
BACK_BUTTON = 9001
XML = 'special://xbmc/system/settings/settings.xml'
LEVEL_FILE = 'addon_data/service.kodi.ios.bootstrap/settings-level.json'
DIM = '[COLOR A6EBEBF5]%s[/COLOR]'


def rpc(xbmc, method, params=None):
    answer = json.loads(xbmc.executeJSONRPC(json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params or {}})))
    return answer.get('result')


def level_of(profile):
    try:
        with open(os.path.join(profile, LEVEL_FILE), encoding='utf-8') as f:
            value = json.load(f).get('level')
        return value if value in cat.LEVEL_NAMES else 'standard'
    except (OSError, ValueError):
        return 'standard'


def save_level(profile, level):
    path = os.path.join(profile, LEVEL_FILE)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8') as f:
        json.dump({'level': level}, f)


def titled(rows, title, icon='', sub='', pc=None):
    """On the PC the page's large title is the list's own first row, so it scrolls away with the rows (Sir, 2026-12-26: one smooth page; ui/onepage.py draws it).
    It takes the place of an empty first heading. The phone keeps its title above the list: the same rows come back."""
    if not (__import__('wide_page').wide() if pc is None else pc):
        return rows
    rest = rows[1:] if rows and rows[0].get('type') == 'title' and not rows[0].get('label') else rows
    return [{'type': 'title', 'label': '', 'hero': {'title': title, 'heroicon': icon, 'herosub': sub}}] + rest


def set_title(item, hero):
    item.setProperty('hero', '1')
    for key, value in hero.items():
        item.setProperty(key, value)


def build_items(xbmcgui, rows):
    """List items for the category window: kind header | switch | button (| spacer: room for the Cancel / Done bar), pos only | first | mid | last (the rounded group), label, value, on."""
    items = []
    for i, r in enumerate(rows):
        item = xbmcgui.ListItem(r['label'])
        if r['type'] == 'title':
            item.setProperty('kind', 'header')
            item.setProperty('label', r['label'].upper())
            if r.get('hero'):
                set_title(item, r['hero'])
        elif r['kind'] == 'link':           # a row of ours that opens something (Test subtitles): the name in blue, one grey line, a chevron
            item.setProperty('pos', 'only')
            item.setProperty('kind', 'link')
            item.setProperty('label', r['label'])
            item.setProperty('sub', r['value'])
        elif r['kind'] == 'category':       # an add-on's category row: icon tile, name, one grey line (board M1)
            before = i > 0 and rows[i - 1]['type'] == 'row'
            after = i + 1 < len(rows) and rows[i + 1]['type'] == 'row'
            item.setProperty('pos', 'mid' if before and after else 'last' if before else 'first' if after else 'only')
            item.setProperty('kind', 'category')
            item.setProperty('label', r['label'])
            item.setProperty('sub', r['value'])
            item.setProperty('icon', r['icon'])
            item.setProperty('tint', r['tint'])
        else:
            off = not r['enabled']
            kind = 'switch' if r['kind'] == 'switch' else 'button'
            before = i > 0 and rows[i - 1]['type'] == 'row'
            after = i + 1 < len(rows) and rows[i + 1]['type'] == 'row'
            item.setProperty('pos', 'mid' if before and after else 'last' if before else 'first' if after else 'only')
            item.setProperty('kind', kind)
            item.setProperty('label', DIM % r['label'] if off else r['label'])
            item.setProperty('value', (DIM % r['value'] if off else r['value']) if kind == 'button' else '')
            item.setProperty('on', 'true' if r['on'] else '')
            text_label, text_value = cat.tidy(kind, r['label'], r['value'] if kind == 'button' else '')
            item.setProperty('label', DIM % text_label if off else text_label)
            item.setProperty('value', (DIM % text_value if off else text_value) if kind == 'button' else '')
            split, lt, vt = cat.plan(kind, text_label, text_value)
            item.setProperty('split', split)
            item.setProperty('lt', str(lt))
            item.setProperty('vt', str(vt))
        items.append(item)
    return items


def stepper(xbmcgui, dialog, r, s, save):
    """The number stepper sheet (IOSNumberStepper.xml, board E2): minus and plus move the value one step and `save(value)` writes it at once; tap outside or Back closes. A setting with no
    usable range uses Kodi's keyboard. Returns the last value saved, or None when nothing changed."""
    span = cat.number_range(s)
    if not span:
        typed = dialog.numeric(0, r['label'], str(s.get('value')))      # no usable range: Kodi's keyboard
        try:
            value = None if typed in ('', None) else (float(typed) if isinstance(s.get('value'), float) else int(float(typed)))
        except ValueError:
            return None
        if value is not None:
            save(value)
        return value
    state = {'s': dict(s), 'saved': None}

    class Stepper(xbmcgui.WindowXMLDialog):
        def show_value(self):
            self.setProperty('value', cat.value_text(state['s']))
            self.setProperty('range', t('From %s to %s') % (span[0], span[1]))

        def onInit(self):
            self.setProperty('heading', r['label'])
            self.show_value()
            self.setFocusId(9904)

        def onClick(self, control):
            if control in (9903, 9904):
                nxt = cat.step_value(state['s'], -1 if control == 9903 else 1)
                if nxt is not None:
                    state['s']['value'] = nxt
                    state['saved'] = nxt
                    save(nxt)
                    self.show_value()
            elif control == 9905:
                self.close()

        def onAction(self, action):
            if action.getId() in BACK:
                self.close()

    sheet = Stepper('IOSNumberStepper.xml', HERE, 'Default', '1080i')
    sheet.doModal()
    del sheet
    return state['saved']


def pick_one(xbmcgui, dialog, choice_sheet, heading, labels, current, details=None):
    """A choice as the checkmark sheet (owner-approved board E): a blue check on the one in use, tap a row to choose, tap outside to close. The sheet holds eight rows; a longer list
    (fonts, languages) uses the skin's own select list, which scrolls. Returns the index chosen or -1."""
    if len(labels) > choice_sheet.MAX_ROWS:
        import pick_list   # Windows: our list that scrolls and opens at the ticked row (board popups-02, screen 3); the phone: the skin's select list
        return pick_list.select(heading, labels, preselect=current, xbmcgui=xbmcgui,
                                fallback=lambda: dialog.select(heading, labels, preselect=current if current >= 0 else 0))
    spec = {'heading': heading, 'check': True, 'rows': [{'label': label, 'detail': (details or {}).get(i, ''), 'current': i == current} for i, label in enumerate(labels)]}
    return choice_sheet.choose(spec, xbmcgui=xbmcgui)


def run(section, category, setting=''):
    import xbmc
    import xbmcgui
    import xbmcvfs
    import choice_sheet
    profile = xbmcvfs.translatePath('special://profile/')
    handle = xbmcvfs.File(XML)
    try:
        xml_text = handle.read()
    finally:
        handle.close()
    if isinstance(xml_text, bytes):
        xml_text = xml_text.decode('utf-8', 'replace')
    groups = cat.parse_groups(xml_text, section, category)
    def native(window, name):
        """Kodi's own page for the category (its heading and the way back to the section as the section page set them before)."""
        home = xbmcgui.Window(10000)
        home.setProperty('KodiIOS.CategoryPage', name)
        home.setProperty('KodiIOS.CategorySection', section)
        xbmc.executebuiltin('ActivateWindow(%s,%s)' % (window, category))
    if section not in sr.SECTIONS or not groups:
        native(sr.SECTIONS.get(section, ('', 'settings', ''))[1], category.title())
        return
    window_name = sr.SECTIONS[section][1]
    title_id = cat.category_title(xml_text, section, category)
    title = xbmc.getLocalizedString(title_id) if title_id else category.title()
    localize = lambda label_id: xbmc.getLocalizedString(label_id)
    labels = cat.setting_labels(xml_text, section, category)
    dialog = __import__('win_dialogs').wrap(xbmcgui.Dialog())   # Windows: yes/no and OK on the approved card (board download-4)

    def fetch(level):
        found = (rpc(xbmc, 'Settings.GetSettings', {'level': level, 'filter': {'section': section, 'category': category}}) or {}).get('settings') or []
        settings = {s['id']: s for s in found}
        wanted = [i for _, ids in groups for i in ids if i not in settings]
        if wanted and level in ('advanced', 'expert'):   # settings Kodi's JSON-RPC leaves out (the subtitle colour pickers) are read by name
            get = lambda sid: (rpc(xbmc, 'Settings.GetSettingValue', {'setting': sid}) or {}).get('value')
            extra = cat.synthesize(wanted, labels, get, localize)
            cat.apply_dependencies(extra, settings)
            settings.update(extra)
        return settings

    class Page(xbmcgui.WindowXMLDialog):
        left = False

        def onInit(self):
            self.setProperty('title', title)
            self.setProperty('parent', sr.SECTIONS[section][0])
            self.level = level_of(profile)
            self.fill(first=True)

        def fill(self, keep=None, first=False):
            settings = fetch(self.level)
            self.everything = fetch('expert') if self.level != 'expert' else settings
            self.rows = cat.rows(groups, settings, localize, self.level)
            if (section, category) == ('player', 'subtitles'):   # the sample player's door is the first row of this page, in blue (mockup board J)
                self.rows = [{'type': 'row', 'id': '__test', 'label': t('Test subtitles'), 'kind': 'link', 'value': t('Try these settings'), 'on': False, 'enabled': True, 'help': '', 'setting': {}}] + self.rows
            hidden = len(self.everything) - len(settings)
            if hidden > 0 or self.level != 'standard':      # the Settings level (mockup board F): a row at the end of the page that opens the picker
                self.rows.append({'type': 'title', 'label': ''})
                self.rows.append({'type': 'row', 'id': '__level', 'label': t('Settings level'), 'kind': 'level', 'value': t(cat.LEVEL_NAMES.get(self.level, 'Standard')), 'on': False, 'enabled': True, 'help': '', 'setting': {}})
            self.rows = titled(self.rows, title)
            items = build_items(xbmcgui, self.rows)
            lst = self.getControl(LIST)
            lst.reset()
            lst.addItems(items)
            index = keep if keep is not None and keep < len(items) else next((i for i, r in enumerate(self.rows) if r['type'] != 'title'), 0)
            if first and setting:   # opened from Settings search: the row that was found
                index = next((i for i, r in enumerate(self.rows) if r.get('id') == setting), index)
            lst.selectItem(index)

        def onAction(self, action):
            if action.getId() in BACK:
                self.leave()

        def leave(self):
            if self.left:      # one press of the arrow comes twice, as its own Close and as a click: the second would open the section over the results
                return
            self.left = True
            home = xbmcgui.Window(10000)
            if home.getProperty('Settings.Search.Return') == '%s,%s' % (section, category):      # a search result opened this page: back to the results (settings_search.py)
                self.close()
                home.setProperty('Settings.Search.Return', 'back')
                return
            home.setProperty('Settings.Search.Next', '1')      # read only while results wait
            self.close()
            section_page = 'RunScript(service.kodi.ios.bootstrap,section_page,%s)' % section
            xbmc.executebuiltin(section_page)

        def onClick(self, control):
            if control == BACK_BUTTON:
                self.leave()
            elif control == LIST:
                n = self.getControl(LIST).getSelectedPosition()
                if 0 <= n < len(self.rows) and self.rows[n]['type'] == 'row':
                    self.tap(n)

        def write(self, setting_id, value):
            rpc(xbmc, 'Settings.SetSettingValue', {'setting': setting_id, 'value': value})

        def tap(self, n):
            r = self.rows[n]
            s = r['setting']
            kind = r['kind']
            if kind == 'link':      # Test subtitles: the black sample player
                xbmcgui.Window(10000).setProperty('Settings.Search.Next', '1')
                self.close()
                xbmc.executebuiltin('RunScript(service.kodi.ios.bootstrap,subtitle_test)')
                return
            if kind == 'level':
                names = [lv for lv in cat.LEVELS]
                spec = {'heading': t('Settings level'), 'check': True, 'foot': cat.LEVEL_NOTE[self.level],
                        'rows': [{'label': cat.LEVEL_NAMES[lv], 'detail': cat.LEVEL_HELP[lv], 'current': lv == self.level} for lv in names]}
                pick = choice_sheet.choose(spec, xbmcgui=xbmcgui)
                if 0 <= pick < len(names) and names[pick] != self.level:
                    self.level = names[pick]
                    save_level(profile, self.level)
                    self.fill()
                return
            if not r['enabled']:
                dialog.notification(title, t('This setting is off until the one above it is on'), xbmcgui.NOTIFICATION_INFO, 2500, False)
                return
            if kind == 'switch':
                self.write(r['id'], not r['on'])
            elif kind == 'choice':
                options = cat.option_rows(s)
                pick = pick_one(xbmcgui, dialog, choice_sheet, r['label'], [label for label, _ in options], [value for _, value in options].index(s.get('value')) if s.get('value') in [v for _, v in options] else -1)
                if not (0 <= pick < len(options)):
                    return
                self.write(r['id'], options[pick][1])
            elif kind == 'number':
                stepper(xbmcgui, dialog, r, s, lambda value: self.write(r['id'], value))
            elif kind == 'text':
                typed = dialog.input(r['label'], str(s.get('value') or ''), type=xbmcgui.INPUT_ALPHANUM, option=xbmcgui.ALPHANUM_HIDE_INPUT if (s.get('control') or {}).get('hidden') else 0)
                if typed is None or (typed == '' and not dialog.yesno(r['label'], t('Clear this setting?'))):
                    return
                self.write(r['id'], typed)
            else:   # folders, add-ons, actions and multi-choice: Kodi's own page for this category has the dialog for it
                self.close()
                native(window_name, title)
                return
            xbmc.sleep(150)
            self.fill(keep=n)

    page = Page('IOSSettingsCategory.xml', HERE, 'Default', '1080i')
    page.doModal()
    del page


if __name__ == '__main__':
    run(*(sys.argv[1:4] if len(sys.argv) >= 3 else ('', '')))
