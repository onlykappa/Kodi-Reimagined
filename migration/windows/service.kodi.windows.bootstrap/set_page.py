"""The Windows settings pages of Version 1.2 Set 2 (boards 1, 2, 5, 6, 7, 8): RunScript(service.kodi.windows.bootstrap,setpage,<player|media|interface|system|games|profiles>).

One window (IOSSetPage.xml, migration/windows/ui/setpage.py) for every page; what each holds is set_specs.py. Kodi's own settings are read and written through
JSON-RPC (Settings.GetSettings once for their kinds, choices and limits; Settings.SetSettingValue / ResetSettingValue), so Kodi keeps doing what it always did with
them. Our own switches are the skin settings the Reimagined pages already use. Lists, numbers, text and questions use the shared pop-ups (set_controls.py).

Level (Basic, Standard, Advanced, Expert) is one press each, no pop-up; it is kept in the skin string Reimagined.SettingsLevel. Reset asks first (Cancel focused) and
resets only the open section. Up and Down skip the grey headings; Up from the first row reaches Back.
"""
import json
import os

import buffer_win
import set_values
import playontv_ui
import set_controls as ui
from shared import t
import set_specs as specs

BACK, SECTIONS, LEVEL, RESET, SETTINGS, SOON_BACK, PAGE_BACK = 9001, 9100, 9150, 9160, 9200, 9170, 9180
BACK_ACTIONS = (9, 10, 92)
SCREEN = (set_values.RESOLUTION, 'videoscreen.screen')      # the rows that change the screen and ask to keep it
UP, DOWN = 3, 4
LEVEL_KEY = 'Reimagined.SettingsLevel'
OFF_WORDS = {True: 'On', False: 'Off'}
PROFILE = ''
NO_ROW = ('heading', 'tip')       # a grey heading and a group's grey note are no card rows: focus skips them and they break a card (set_values.positions)


def rpc(kodi, method, params=None):
    raw = kodi.executeJSONRPC(json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params or {}}))
    try:
        answer = json.loads(raw)
    except ValueError:
        return None
    return None if 'error' in answer else answer.get('result')


def kodi_settings(kodi):
    """Every Kodi setting by id: {type, value, options [(value, label)], minimum, maximum, step, label}."""
    result = rpc(kodi, 'Settings.GetSettings', {'level': 'expert'}) or {}
    out = {}
    for s in result.get('settings', []):
        options = s.get('options') or []
        out[s['id']] = {'type': s.get('type'), 'value': s.get('value'), 'label': s.get('label', ''),
                        'options': [(o.get('value'), o.get('label', '')) for o in options if isinstance(o, dict)],
                        'minimum': s.get('minimum'), 'maximum': s.get('maximum'), 'step': s.get('step'),
                        'enabled': s.get('enabled', True)}
    return out


FOLDER_SETTING = 'debug.screenshotpath'


def value_words(row, setting):
    """What the grey value at the right says for a Kodi setting."""
    if setting is None:
        return ''
    try:
        return _value_words(row, setting)
    except Exception:            # beta 1: one odd value (a list) killed the whole Player page; a row never may
        return ''


def _value_words(row, setting):
    value = setting.get('value')
    names = row.get('names') or {}
    options = [o for o in setting.get('options') or [] if isinstance(o, (list, tuple)) and len(o) == 2]
    plain = set_values.plain_words(row.get('setting'), value, options)
    if plain is not None:
        return plain
    if isinstance(value, (list, tuple)):         # first: a list is unhashable (Skip steps, videoplayer.seeksteps)
        labels = {}
        for v, label in options:
            try:
                labels[v] = label
            except TypeError:
                pass
        words = []
        for v in value:
            try:
                words.append(str(names.get(v, labels.get(v, v))))
            except TypeError:
                words.append(str(v))
        return ', '.join(words) or 'None'
    try:
        if value in names:
            return names[value]
    except TypeError:
        pass
    for v, label in options:
        if v == value:
            return label
    if value in ('', None):
        return 'Not set'
    if isinstance(value, dict):
        return ''
    if row.get('setting') == FOLDER_SETTING:      # board 7: "Pictures", the folder's own name and never the whole path
        return str(value).replace('\\', '/').rstrip('/').rsplit('/', 1)[-1]
    return '%s%s' % (value, t(row.get('unit', '')))


def row_state(row, settings, has_skin):
    """(kind for the page, on, grey value, dim) of one row."""
    kind = row['kind']
    if kind in NO_ROW:
        return kind, False, '', False
    if kind == 'skin':
        on = has_skin(row['setting']) != row['inverted']
        return 'switch', on, '', False
    if kind == 'kodis':
        on = any(bool((settings.get(s) or {}).get('value')) for s in row['settings'])
        return 'switch', on, '', False
    if kind == 'kodi':
        setting = settings.get(row['setting'])
        if setting is None:
            return None
        dim = not setting.get('enabled', True)
        if row.get('hides') is not None:            # board 2: one switch; Kodi keeps a list of what it still shows
            return 'switch', not setting['value'], '', dim
        if setting['type'] == 'boolean':
            return 'switch', bool(setting['value']), '', dim
        return 'value', False, value_words(row, setting), dim
    if kind == 'action':
        return ('value' if row['action'] else 'info'), False, row.get('value', ''), False
    return 'value', False, '', False


def with_rows(rows):
    """The (row, state) pairs without a heading that has nothing under it: Kodi for Windows does not offer every setting on the boards."""
    return [pair for n, pair in enumerate(rows) if pair[0]['kind'] != 'heading' or (n + 1 < len(rows) and rows[n + 1][0]['kind'] != 'heading')]


def tv_rows(saved, help_line):
    """Board 4 screen 1: a row per saved TV, or one line saying there is none yet (beta 1: the page showed two headings and nothing under them)."""
    if not saved:
        return [{'kind': 'info', 'label': 'No TVs saved yet', 'value': '', 'level': 'basic', 'help': ''}]
    return [{'kind': 'tv', 'ident': ident, 'label': name, 'level': 'basic', 'help': help_line} for ident, name in saved]


def h264_words(count):
    return t('None') if not count else t('%d TV' if count == 1 else '%d TVs') % count


def screen_words(label):
    """Kodi's '1920x1080 @ 60.00Hz - Full Screen' as '1920 × 1080 · 60 Hz'."""
    import re
    found = re.match(r'\s*(\d+)\s*x\s*(\d+)(?:\s*@\s*([\d.]+)\s*Hz)?', label or '')
    if not found:
        return label or ''
    rate = found.group(3)
    return '%s × %s%s' % (found.group(1), found.group(2), ' · %g Hz' % round(float(rate)) if rate else '')


def show(key):
    import xbmc
    import xbmcaddon
    import xbmcgui
    import xbmcvfs
    global PROFILE
    PROFILE = xbmcvfs.translatePath('special://profile/addon_data/service.kodi.windows.bootstrap/')

    spec = specs.PAGES.get(key)
    if spec is None:
        return
    import set_extra
    if not set_extra.allowed(xbmc):       # Interface > Lock: Kodi asked for the PIN and did not get it
        return

    def has_skin(name):
        return xbmc.getCondVisibility('Skin.HasSetting(%s)' % name)

    class Page(xbmcgui.WindowXML):
        language = None             # a newly chosen language, waiting for this page to close
        back_to = 0                 # the section to open on, after a language change
        section = 0                 # also when Kodi never opens the page (a dialog is on top): onInit does not run then

        def onInit(self):
            self.section = 0
            self.rows = []
            self.setProperty('sp.title', t(spec['title']))
            if spec.get('reset') is False:
                self.setProperty('sp.noreset', 'true')       # System information: nothing to reset (board 10)
            soon = specs.soon_page(spec)
            if soon:                     # Games, Profiles (boards 5 and 8): the whole page says Coming soon, focus on its Back pill
                self.visible, self.rows = [], []
                self.setProperty('sp.page', 'soon')
                self.setProperty('sp.soon.line', t(soon))
                self.setFocusId(PAGE_BACK)
                return
            self.level = xbmc.getInfoLabel('Skin.String(%s)' % LEVEL_KEY) or 'standard'
            if self.level not in specs.LEVELS:
                self.level = 'standard'
            self.show_level()
            self.fill_sections()
            self.open_section(min(self.back_to, len(self.visible) - 1))
            if self.back_to:
                self.getControl(SECTIONS).selectItem(self.section)
            self.first_focus()

        def fill_sections(self, keep=''):
            self.visible = specs.sections(spec, self.level)
            control = self.getControl(SECTIONS)
            control.reset()
            for name, pos in zip((n for n, _ in self.visible), set_values.positions([False] * len(self.visible))):
                item = xbmcgui.ListItem(t(name))
                item.setProperty('pos', pos)         # the card's rounded ends (board 7 .cats)
                control.addItem(item)
            names = [name for name, _ in self.visible]
            return names.index(keep) if keep in names else 0

        # --- drawing ------------------------------------------------------------------
        def show_level(self):
            self.setProperty('sp.level', t(specs.LEVEL_NAMES[self.level]) if spec['level'] else '')

        def open_section(self, n):
            self.section = n
            sections = self.getControl(SECTIONS)
            for i in range(sections.size()):
                sections.getListItem(i).select(i == n)
            name, body = self.visible[n]
            self.setProperty('sp.credits', '1' if name == spec.get('credits') else '')
            if isinstance(body, dict) and 'soon' in body:
                self.setProperty('sp.soon', 'true')
                self.setProperty('sp.soon.line', t(body['soon']))
                self.rows = []
                return
            self.clearProperty('sp.soon')
            self.fill()

        def fill(self, keep=None):
            _, body = self.visible[self.section]
            self.settings = kodi_settings(xbmc)
            rows = []
            for row in self.expand(specs.shown(body, self.level if spec['level'] else 'expert')):
                try:
                    state = self.state(row)
                except Exception as error:   # one row that cannot be read is left out; the page still opens and takes focus
                    xbmc.log('[kodi-windows] settings row skipped (%s): %s' % (row.get('label', '?'), type(error).__name__), xbmc.LOGWARNING)
                    state = None
                if state is not None:
                    rows.append((row, state))
            self.rows = rows = with_rows(rows)
            control = self.getControl(SETTINGS)
            control.reset()
            places = set_values.positions([state[0] in NO_ROW for _, state in rows])
            for (row, (kind, on, value, dim)), pos in zip(rows, places):
                item = xbmcgui.ListItem(t(row['label']).upper() if kind == 'heading' else t(row['label']), t(value) if value else value)
                for k, v in (('kind', kind), ('on', 'true' if on else ''), ('dim', 'true' if dim else ''), ('help', t(row['help']) if row.get('help') else ''), ('pos', pos)):
                    item.setProperty(k, v)
                control.addItem(item)
            if keep is not None and rows:
                control.selectItem(min(keep, len(rows) - 1))
            elif rows:
                control.selectItem(self.first_row())

        def state(self, row):
            kind = row['kind']
            if kind == 'kodi' and row['setting'] in (set_values.RESOLUTION, set_values.SAVER) and self.settings.get(row['setting']):
                setting = self.settings[row['setting']]
                if row['setting'] == set_values.SAVER:
                    words = set_values.saver_words(setting['value'], lambda ident: xbmc.getInfoLabel('System.AddonTitle(%s)' % ident))
                else:
                    words = set_values.resolution_words(setting['options'], setting['value'], xbmc.getInfoLabel('System.ScreenResolution'))
                return 'value', False, words or value_words(row, setting), not setting.get('enabled', True)
            if row.get('action') == 'py:proxy':
                on = (self.settings.get('network.usehttpproxy') or {}).get('value')
                return 'value', False, ((self.settings.get('network.httpproxyserver') or {}).get('value') or t('On')) if on else t('Off'), False
            if kind == 'language':
                current = (self.settings.get('locale.language') or {}).get('value')
                return 'value', False, next((n for n, ident in specs.LANGUAGES if ident == current), current or ''), False
            if kind == 'clicks':
                mode = (self.settings.get('audiooutput.guisoundmode') or {}).get('value')
                return ('switch', mode not in (0, None), '', False) if mode is not None else None
            if kind == 'live':
                return 'info', False, self.fact(row['source']), False
            if kind.startswith('lv_'):
                import live_settings
                return live_settings.state(row)
            if kind.startswith('sx_'):
                return set_extra.state(row)
            if kind == 'tv':
                return 'value', False, 'Ready', False
            if kind == 'info':
                return 'info', False, row.get('value', ''), False
            if kind == 'action' and row.get('source'):         # Library status, Where downloads go: read now, as the Reimagined page does
                ios = PROFILE.replace('service.kodi.windows.bootstrap', 'service.kodi.ios.bootstrap')
                return 'value', False, set_values.words(row['source'], ios, lambda m: xbmc.log(m, xbmc.LOGWARNING)), False
            if kind == 'h264':
                return 'value', False, h264_words(playontv_ui.h264_count(PROFILE)), False
            if kind == 'find_tvs':
                return 'value', False, '', False
            if kind == 'webremote':
                return 'switch', bool((self.settings.get('services.webserver') or {}).get('value')), '', False
            if kind == 'speedtest':
                return 'value', False, self.speed_words(), False
            if kind == 'memory':
                value = (self.settings.get(buffer_win.MEMORY) or {}).get('value')
                return 'value', False, '%s MB%s' % (value, t(' · Recommended') if value == buffer_win.OURS[buffer_win.MEMORY] else ''), False
            if kind == 'factor':
                value = (self.settings.get(buffer_win.FACTOR) or {}).get('value') or 0
                return 'value', False, '%s%s' % (t(buffer_win.factor_words(value)), t(' · Recommended') if value == buffer_win.OURS[buffer_win.FACTOR] else ''), False
            if kind == 'unknown_sources':
                setting = self.settings.get('addons.unknownsources')
                return ('switch', bool(setting['value']), '', False) if setting else None
            return row_state(row, self.settings, has_skin)

        def first_row(self):
            for n, (_, state) in enumerate(self.rows):
                if state[0] not in NO_ROW:
                    return n
            return 0

        def first_focus(self):
            if self.getProperty('sp.soon'):
                self.setFocusId(SOON_BACK)
            elif self.rows:
                self.setFocusId(SETTINGS)
            else:
                self.setFocusId(SECTIONS)

        # --- moving -------------------------------------------------------------------
        def onAction(self, action):
            ident = action.getId()
            if ident in BACK_ACTIONS:
                self.close()
                return
            focus = self.getFocusId()
            if focus == SECTIONS and ident in (UP, DOWN):
                n = self.getControl(SECTIONS).getSelectedPosition()
                if n != self.section and n >= 0:
                    self.open_section(n)
            elif focus == SETTINGS and ident in (UP, DOWN) and self.rows:
                self.skip_headings(-1 if ident == UP else 1)

        def skip_headings(self, direction):
            control = self.getControl(SETTINGS)
            n = control.getSelectedPosition()
            while 0 <= n < len(self.rows) and self.rows[n][1][0] in NO_ROW:
                n += direction
            if n < 0:
                control.selectItem(self.first_row())
                self.setFocusId(BACK)
            elif n >= len(self.rows):
                n = len(self.rows) - 1
                while n > 0 and self.rows[n][1][0] in NO_ROW:
                    n -= 1
                control.selectItem(n)
            else:
                control.selectItem(n)

        # --- presses -----------------------------------------------------------------
        def onClick(self, ident):
            if ident in (BACK, PAGE_BACK):
                self.close()
            elif ident == SECTIONS:
                self.open_section(self.getControl(SECTIONS).getSelectedPosition())
                self.first_focus()
            elif ident == LEVEL:
                self.level = specs.next_level(self.level)
                xbmc.executebuiltin('Skin.SetString(%s,%s)' % (LEVEL_KEY, self.level))
                self.show_level()
                self.open_section(self.fill_sections(self.visible[self.section][0]))
                self.setFocusId(LEVEL)              # focus stays on Level after each press (board 1 screen 5)
            elif ident == RESET:
                self.reset_section()
            elif ident == SETTINGS:
                position = self.getControl(SETTINGS).getSelectedPosition()
                if 0 <= position < len(self.rows):
                    self.press(self.rows[position][0], self.rows[position][1])
                    self.fill(position)
                    if self.rows[position][0].get('setting') in SCREEN:
                        rows = self.getControl(SETTINGS)
                        rows.setVisible(False)              # hidden and shown once, or Kodi now and then draws no row until the next key
                        xbmc.sleep(100)
                        rows.setVisible(True)
                        xbmc.sleep(100)
                        self.setFocusId(SETTINGS)           # Kodi draws the page anew on another screen and drops the choice: no row was lit, or none was seen

        def reset_section(self):
            name, body = self.visible[self.section]
            if not ui.ask(t('Reset %s settings?') % t(name), t('The %s section goes back to how it was when new. This cannot be undone.') % t(name),
                          'Cancel', 'Reset', risky=True):
                self.setFocusId(RESET)
                return
            if key == 'livetv':
                import live_settings
                live_settings.reset()
            if isinstance(body, list):
                set_extra.reset(body)
                for row in body:
                    for setting in ([row['setting']] if row['kind'] == 'kodi' else list(row.get('settings', ())) if row['kind'] == 'kodis' else []):
                        rpc(xbmc, 'Settings.ResetSettingValue', {'setting': setting})
                    if row['kind'] == 'skin':
                        xbmc.executebuiltin('Skin.%s(%s)' % ('SetBool' if row.get('fresh') else 'Reset', row['setting']))
                    if row['kind'] in ('memory', 'factor'):              # Reset brings back 96 MB and 10x
                        buffer_win.forget_choices(PROFILE)
                        for setting, value in buffer_win.OURS.items():
                            self.set_value(setting, value)
                self.fill()
            self.setFocusId(RESET)

        def set_value(self, setting, value):
            rpc(xbmc, 'Settings.SetSettingValue', {'setting': setting, 'value': value})

        def press(self, row, state):
            kind = row['kind']
            if kind == 'skin':
                xbmc.executebuiltin('Skin.ToggleSetting(%s)' % row['setting'])
                xbmc.sleep(50)
            elif kind == 'kodis':
                for setting in row['settings']:
                    self.set_value(setting, not state[1])
            elif kind == 'kodi':
                self.press_kodi(row)
            elif kind == 'action':
                action = row['action']
                if action.startswith('py:'):
                    getattr(self, 'do_' + action[3:])()
                elif action:
                    xbmc.executebuiltin(action)
            elif kind == 'language':
                self.do_language()
            elif kind == 'clicks':
                self.set_value('audiooutput.guisoundmode', 0 if state[1] else 1)
            elif kind.startswith('lv_'):
                import live_settings
                live_settings.press(row, state)
            elif kind.startswith('sx_'):
                set_extra.press(row, state)
            elif kind == 'tv':
                if ui.ask(row['label'], "Saved on this PC. Forgetting it means typing the TV's PIN again next time.", 'Close', 'Forget this TV', risky=True):
                    playontv_ui.forget_tv(PROFILE, row['ident'])
            elif kind == 'find_tvs':      # AirPlay is on hold in 1.2: this row explains, it does not search or send
                ui.ask(row['label'], 'Your TVs are found when you press Play on TV on a film or show. Each one is saved here after you type its PIN.', 'Close')
            elif kind == 'h264' and not playontv_ui.h264_count(PROFILE):
                ui.ask(row['label'], 'No TV needs a different picture yet.', 'Close')
            elif kind == 'h264':
                if ui.ask(row['label'], 'These TVs get a picture they can play. Forget the list, so each TV is tried with the best picture again?', 'Close', 'Forget the list'):
                    playontv_ui.clear_h264(PROFILE)
            elif kind == 'webremote':
                self.do_webremote(state[1])
            elif kind == 'speedtest':
                self.do_speedtest()
            elif kind == 'memory':
                self.pick_buffer(buffer_win.MEMORY, 'Memory for buffering', 'How much video to load ahead', buffer_win.MEMORY_CHOICES, lambda v: '%d MB' % v)
            elif kind == 'factor':
                self.pick_buffer(buffer_win.FACTOR, 'How fast to fill it', 'How quickly it loads ahead', buffer_win.FACTOR_CHOICES, buffer_win.factor_words)
            elif kind == 'unknown_sources':
                if state[1]:
                    self.set_value('addons.unknownsources', False)
                elif ui.ask('Allow unknown sources?', 'Add-ons from outside the official Kodi store have not been checked by Kodi. '
                            'Only install ones from people you trust.', 'Cancel', 'Allow', risky=True):
                    self.set_value('addons.unknownsources', True)

        def press_kodi(self, row):
            setting = self.settings.get(row['setting'])
            if setting is None:
                return
            kind, value = setting['type'], setting['value']
            if row.get('hides') is not None:
                self.set_value(row['setting'], [] if value else list(row['hides']))
                return
            if row['setting'] == set_values.SAVER and not setting['options']:
                self.pick_saver(row, value)
                return
            if setting['options']:
                names = row.get('names') or {}
                plain = set_values.plain_choices(row['setting'], setting['options'])
                choices = [(names.get(v, words), '') for v, words in plain]
                values = [v for v, _ in plain]
                if row['setting'] == set_values.RESOLUTION:
                    sizes = set_values.resolution_choices(setting['options'])
                    choices, values = [(words, '') for _, words in sizes], [v for v, _ in sizes]
                if isinstance(value, list):
                    ticked = ui.tick(row['label'], choices, {n for n, v in enumerate(values) if v in value}, 'Choose any')
                    if ticked is not None:
                        self.set_value(row['setting'], [values[n] for n in sorted(ticked)])
                    return
                pick = ui.choose(row['label'], choices, values.index(value) if value in values else -1, 'Choose one')
                if pick >= 0 and values[pick] != value:
                    self.set_value(row['setting'], values[pick])
                    if row['setting'] in SCREEN:
                        self.keep_or_undo(row['setting'], value)
                return
            if kind == 'boolean':
                self.set_value(row['setting'], not value)
            elif kind in ('integer', 'number'):
                low = row['low'] if row.get('low') is not None else setting['minimum'] or 0
                high = row['high'] if row.get('high') is not None else setting['maximum'] or 100
                step = row['step'] or setting['step'] or 1
                base = 100 if row['setting'] == set_values.ZOOM else 0        # Kodi's 0 is the full size: 100 %
                new = ui.number(row['label'], value + base, low + base, high + base, step, t(row.get('unit', '')) or set_values.unit(row['setting']), none=set_values.NONE_WORDS.get(row['setting'], ''))
                new = None if new is None else new - base
                if new is not None and new != value:
                    self.set_value(row['setting'], new)
            elif row['setting'] == FOLDER_SETTING:     # a folder Kodi can write to; its own folder window, which wears our look (stdfiles.py)
                import xbmcgui
                folder = xbmcgui.Dialog().browse(3, row['label'], 'files', '', False, False, value or '')
                if folder and folder != value:
                    self.set_value(row['setting'], folder)
            elif kind == 'string':
                text = ui.type_text(row['label'], value or '')
                if text is not None:
                    self.set_value(row['setting'], text)

        def pick_saver(self, row, value):
            """Kodi gives no list for this one: the screensavers this PC has, by name, with Off first."""
            found = rpc(xbmc, 'Addons.GetAddons', {'type': 'xbmc.ui.screensaver', 'enabled': True, 'properties': ['name']}) or {}
            savers = [('', 'Off')] + sorted(((a['addonid'], set_values.saver_words(a['addonid'], lambda i, name=a.get('name', ''): name)) for a in found.get('addons') or []),
                                            key=lambda s: s[1].lower())
            idents = [i for i, _ in savers]
            pick = ui.choose(row['label'], [(name, '') for _, name in savers], idents.index(value) if value in idents else -1, 'Choose one')
            if pick >= 0 and idents[pick] != value:
                self.set_value(row['setting'], idents[pick])

        def keep_or_undo(self, setting, old):
            """Board 7 screen 1: "Keep these screen settings?" Going back unless Keep is pressed within 10 seconds."""
            if not ui.ask('Keep these screen settings?', 'Going back in 10 seconds.', 'Go back', 'Keep', seconds=10):
                self.set_value(setting, old)
                xbmc.sleep(1000)                 # until the page stands on the old screen again; filled sooner it stayed empty 1 time in 6

        def expand(self, rows):
            """Rows that stand for a list: the saved TVs (board 4 screen 1) and the remote's steps while it is on (screen 3)."""
            out = []
            for row in rows:
                if row['kind'] == 'lv_playlists':
                    import live_settings
                    out += live_settings.expand(row)
                elif row['kind'].startswith('sx_'):
                    out += set_extra.expand(row)
                elif row['kind'] == 'tvs':
                    out += tv_rows(playontv_ui.saved_tvs(PROFILE), row['help'])
                elif row['kind'] == 'remote_steps':
                    if (self.settings.get('services.webserver') or {}).get('value'):
                        out += self.remote_steps()
                else:
                    out.append(row)
            return out

        def remote_steps(self):
            port = (self.settings.get('services.webserverport') or {}).get('value') or 8080
            user = (self.settings.get('services.webserverusername') or {}).get('value') or 'kodi'
            address = xbmc.getInfoLabel('Network.IPAddress') or t('this PC')
            info = lambda label, value='': {'kind': 'info', 'label': label, 'value': value, 'level': 'basic', 'help': ''}
            return [info('User name', user), info('Password', '••••••••'),       # board 4 screen 3: the steps are the card's grey note, not rows
                    specs.T(t('1. Put your phone on the same Wi-Fi as this PC.[CR]2. On your phone, open the web browser and go to http://%s:%s') % (address, port)),
                    specs.T(t('3. Sign in with the user name %s and your password.[CR]If Windows asks, press Allow. Kodi must stay open.') % user)]

        def do_webremote(self, on):
            """Board 4 screen 3: turning it on asks for a password first; Close leaves the remote off."""
            if on:
                self.set_value('services.webserver', False)
                return
            password = ui.type_text('Set a password first', '', 'Anyone on your Wi-Fi could control this PC without one.', hidden=True)
            if not password:
                return
            self.set_value('services.webserverusername', (self.settings.get('services.webserverusername') or {}).get('value') or 'kodi')
            self.set_value('services.webserverpassword', password)
            self.set_value('services.webserverauthentication', True)
            self.set_value('services.webserver', True)

        def fact(self, source):
            """Board 10's facts, from Kodi's info labels or worked out here; '' when unknown."""
            import platform
            if not source.startswith('py:'):
                words = xbmc.getInfoLabel(source)
                return '' if words == source else words      # a name Kodi does not know comes back as it was asked (HOME PC, 2026-12-31: "System.RenderRenderer")
            name = source[3:]
            try:
                if name == 'version':
                    return set_values.version_words(self.build_info())
                if name == 'uptime':
                    return set_values.uptime_words(set_values.process_seconds())
                if name == 'windows':
                    build = int((platform.version() or '0').split('.')[-1] or 0)
                    return 'Windows 11' if platform.release() == '10' and build >= 22000 else 'Windows ' + platform.release()
                if name == 'screen':
                    return screen_words(xbmc.getInfoLabel('System.ScreenResolution'))
                if name == 'space':
                    import shutil
                    total, _, free = shutil.disk_usage(xbmcvfs.translatePath('special://home/'))
                    return t('%d GB of %d GB') % (free // 10 ** 9, total // 10 ** 9)
                if name == 'link':
                    import sys
                    sys.path.insert(0, xbmcaddon.Addon('service.kodi.ios.bootstrap').getAddonInfo('path') + '/resources/lib')
                    import cache_tune
                    return t({'wifi': 'Wi-Fi', 'cellular': 'Mobile data', 'other': 'Cable'}.get(cache_tune.link_kind(), ''))
                if name == 'address':
                    import sys
                    sys.path.insert(0, xbmcaddon.Addon('service.kodi.ios.bootstrap').getAddonInfo('path') + '/resources/lib')
                    import vpn_check
                    return set_values.network_address(vpn_check)
                if name == 'speed':
                    return self.speed_words()
                if name == 'processor':
                    return set_values.processor_name() or platform.processor() or xbmc.getInfoLabel('System.CpuFrequency')
                if name == 'graphics':
                    return set_values.graphics_name()
                if name == 'memory':
                    import ctypes

                    class Status(ctypes.Structure):
                        _fields_ = [('length', ctypes.c_ulong), ('load', ctypes.c_ulong), ('total', ctypes.c_ulonglong), ('free', ctypes.c_ulonglong),
                                    ('pagetotal', ctypes.c_ulonglong), ('pagefree', ctypes.c_ulonglong), ('virtualtotal', ctypes.c_ulonglong),
                                    ('virtualfree', ctypes.c_ulonglong), ('extended', ctypes.c_ulonglong)]
                    status = Status()
                    status.length = ctypes.sizeof(Status)
                    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status))
                    return t('%.1f of %d GB') % ((status.total - status.free) / 2.0 ** 30, round(status.total / 2.0 ** 30))
            except Exception:
                return ''
            return ''

        def build_info(self):
            """build.json beside this add-on ({'build': N, 'version': '1.2'}), written into the package by the build; {} for a copy without one."""
            try:
                path = xbmcvfs.translatePath(xbmcaddon.Addon('service.kodi.windows.bootstrap').getAddonInfo('path'))
                with open(os.path.join(path, 'build.json'), encoding='utf-8') as handle:
                    return json.load(handle)
            except Exception:
                return {}

        def speed_words(self):
            done = buffer_win.read_marker(PROFILE).get('speed')
            return '%s Mbit/s' % done if done else t('Not tested')

        def do_speedtest(self):
            """Board 4 screen 4A: time a few MB, then suggest the two values; nothing changes until Use these."""
            import sys
            import urllib.request
            sys.path.insert(0, xbmcaddon.Addon('service.kodi.ios.bootstrap').getAddonInfo('path') + '/resources/lib')
            import connection_speed
            if not ui.ask('How fast is your connection?', 'Downloads a few MB and times it. Takes a few seconds. Stop any big downloads first.', 'Close', 'Start test'):
                return
            loading = __import__('shared').module('loading')   # Windows: the corner note (board popups-03, screen 4)
            progress = loading.background(xbmcgui) if loading else xbmcgui.DialogProgressBG()
            progress.create(t('Speed test'), t('Testing…'))
            try:
                mbit = connection_speed.probe(lambda url: urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'KodiReimagined'}), timeout=10))
            finally:
                progress.close()
            if not mbit:
                ui.message('That didn\'t work', 'The test could not reach the internet. Try again in a moment.')
                return
            marker = buffer_win.read_marker(PROFILE)
            marker['speed'] = int(round(mbit))
            buffer_win.write_marker(PROFILE, marker)
            memory, factor, good = buffer_win.suggestion(mbit)
            if ui.ask('%d Mbit/s' % round(mbit), t('Good for %s. Suggested: %d MB and %s.') % (t(good), memory, t(buffer_win.factor_words(factor))), 'Close', 'Use these'):
                for setting, value in ((buffer_win.MEMORY, memory), (buffer_win.FACTOR, factor)):
                    self.set_value(setting, value)
                    buffer_win.chosen(PROFILE, setting, value)

        def pick_buffer(self, setting, title, sub, choices, words):
            current = (self.settings.get(setting) or {}).get('value')
            values = [v for v, _ in choices]
            pick = ui.choose(title, [(t(words(v)), line) for v, line in choices], values.index(current) if current in values else -1, sub)
            if pick >= 0:
                self.set_value(setting, values[pick])
                buffer_win.chosen(PROFILE, setting, values[pick])     # never overwritten by the automatic values

        # --- the steps rows open ---------------------------------------------------------------
        def do_language(self):
            import reimagined_language as language
            self.language = language.ask(ui, xbmc)
            if self.language:
                self.close()        # the change is made with our page closed (reimagined_language.py); show() opens it again

        def do_accessibility(self):
            ids = ('accessibility.audiovisual', 'accessibility.audiohearing', 'accessibility.subhearing')
            names = ('Described audio', 'Audio for hearing loss', 'Subtitles for hearing loss')         # Kodi's own names do not fit the card
            ticked = ui.tick('Accessibility', [(n, '') for n in names], {i for i, s in enumerate(ids) if (self.settings.get(s) or {}).get('value')}, 'Choose any')
            if ticked is not None:
                for i, s in enumerate(ids):
                    self.set_value(s, i in ticked)

        def do_folders(self, media):
            pick = ui.choose(t('%s folders') % t(media.title()), [('This PC', 'Folders on this computer'), ('Google Drive', 'Kodi Downloads'),
                                                            ('Premiumize cloud', 'My Files')], -1, 'Where do you want to look?')
            if pick == 0:
                xbmc.executebuiltin('ActivateWindow(%s,sources://%s/,return)' % ('videos' if media == 'video' else 'pictures', media))
            elif pick == 1:
                xbmc.executebuiltin('RunScript(service.kodi.ios.bootstrap,drive_accounts_page)')
            elif pick == 2:
                xbmc.executebuiltin('RunScript(service.kodi.ios.bootstrap,premiumize_cloud_page)')

        def do_folders_video(self):
            self.do_folders('video')

        def do_folders_pictures(self):
            self.do_folders('pictures')

        def do_add_controller(self):
            kinds = ('Xbox controller', 'PS5 controller', 'TV or PC remote', 'My phone', 'Something else')
            pick = ui.choose('Add a controller or remote', [(k, '') for k in kinds], -1, 'What do you have?')
            steps = {
                0: '1. Turn the controller on.[CR]2. Hold the small pair button on top until the Xbox button flashes.[CR]3. On this PC, choose it under Add device.[CR]Or just plug in a cable.',
                1: '1. Hold the PS and Create buttons until the light flashes.[CR]2. On this PC, choose it under Add device.[CR]Or just plug in a cable.',
                2: 'A remote that acts like a keyboard, or a USB receiver: the arrows, OK and Back work straight away.',
                3: 'Turn on Services › Remote control, then open the address it shows in your phone\'s browser.',
                4: 'Most controllers that Windows sees work. Plug it in or pair it under Bluetooth.',
            }
            if pick in (0, 1, 4):
                if ui.ask(kinds[pick], steps[pick], 'Close', 'Open Windows Bluetooth settings'):
                    import os
                    if os.name == 'nt':
                        os.startfile('ms-settings:bluetooth')
            elif pick in (2, 3):
                ui.message(kinds[pick], steps[pick], 'Close')

        def do_proxy(self):
            use = bool((self.settings.get('network.usehttpproxy') or {}).get('value'))
            if use and ui.ask('Proxy server', 'A proxy is on. Turn it off?', 'Cancel', 'Turn off'):
                self.set_value('network.usehttpproxy', False)
                return
            server = ui.type_text('Proxy server', (self.settings.get('network.httpproxyserver') or {}).get('value') or '', 'Only if your network needs one.', hint='Address')
            if not server:
                return
            port = ui.type_text('Port', str((self.settings.get('network.httpproxyport') or {}).get('value') or 8080))
            user = ui.type_text('User name (optional)', (self.settings.get('network.httpproxyusername') or {}).get('value') or '')
            password = ui.type_text('Password (optional)', '', hidden=True)
            self.set_value('network.httpproxyserver', server)
            if port and port.isdigit():
                self.set_value('network.httpproxyport', int(port))
            if user is not None:
                self.set_value('network.httpproxyusername', user)
            if password:
                self.set_value('network.httpproxypassword', password)
            self.set_value('network.usehttpproxy', True)

    path = xbmcaddon.Addon('service.kodi.ios.bootstrap').getAddonInfo('path')
    back_to = 0
    while True:
        page = Page('IOSSetPage.xml', path, 'Default', '1080i')
        page.back_to = back_to
        page.doModal()
        target, back_to = page.language, page.section
        del page
        if not target:
            break
        import reimagined_language as language
        language.change(xbmc, ui, target)  # our page is closed; it opens again whether or not Kodi took the change
