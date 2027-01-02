"""One page for every Kodi settings category (owner-approved docs/design/settings-redesign-mockups.html, boards C to E and K): Kodi's own category pages become a list of groups with a
title, rows with grey values on the right and a chevron or a switch, and pickers. The content comes from Kodi: the order of the groups and their titles from its settings.xml
(system/settings/settings.xml), the settings themselves, their values, options, ranges and whether they are enabled from JSON-RPC (Settings.GetSettings), so every category of every section is
covered and a setting this platform does not have is simply absent. Pure functions (no Kodi): settings_category.py reads Kodi and draws. """
import re
import xml.etree.ElementTree as ET
from reimagined_words import t

LEVELS = ('basic', 'standard', 'advanced', 'expert')   # Kodi's own names, in order
LEVEL_NAMES = {'basic': 'Basic', 'standard': 'Standard', 'advanced': 'Advanced', 'expert': 'Expert'}
LEVEL_HELP = {'basic': 'Only what most people use', 'standard': 'The usual settings', 'advanced': 'More, for people who tune things', 'expert': 'Every Kodi setting'}   # one line each (board L)
LEVEL_NOTE = {'basic': 'Basic shows only what most people use.', 'standard': 'Standard shows the settings most people need.', 'advanced': 'Advanced shows more settings for tuning playback and the library.',
              'expert': 'Expert shows every Kodi setting. Some of them can break playback.'}
CHOICE_MAX = 400   # a list of options longer than this (a language list) is still a picker; it just scrolls

# Settings our pages leave out (Kodi keeps them at their value): Skip delay only matters when several skip steps are on and presses come fast, and nobody changes it (owner, 2026-11-29).
HIDDEN = {'videoplayer.seekdelay'}

# short names for the settings whose Kodi label does not fit one line at the page's text size (the owner: one line, smaller text, nothing cut)
SHORT = {
    'Allow hardware acceleration - VTBox': 'Hardware acceleration (VTBox)',
    'Allow hardware acceleration - VideoToolbox': 'Hardware acceleration (VideoToolbox)',
    'Ignore different video versions on scan': 'Ignore other video versions',
    'Update library on startup': 'Update library at startup',
    'Hide progress of library updates': 'Hide library update progress',
    'Adjust display refresh rate': 'Display refresh rate',
}


def parse_groups(xml_text, section, category):
    """[(label id or None, [setting ids in order])] for one category of Kodi's settings.xml."""
    root = ET.fromstring(xml_text)
    for sec in root.findall('section'):
        if sec.get('id') != section:
            continue
        for cat in sec.findall('category'):
            if cat.get('id') != category:
                continue
            out = []
            for group in cat.findall('group'):
                label = group.get('label')
                out.append((int(label) if label and label.isdigit() else None, [s.get('id') for s in group.findall('setting') if s.get('id')]))
            return out
    return []


def category_title(xml_text, section, category):
    """The numeric label id of a category, or None."""
    root = ET.fromstring(xml_text)
    for sec in root.findall('section'):
        if sec.get('id') == section:
            for cat in sec.findall('category'):
                if cat.get('id') == category:
                    label = cat.get('label')
                    return int(label) if label and label.isdigit() else None
    return None


def kind_of(s):
    """What tapping the setting does: 'switch', 'choice' (a picker), 'number' (a stepper), 'text' (the keyboard) or 'native' (Kodi's own dialog: folders, add-ons, actions, multi-choice)."""
    control = (s.get('control') or {})
    ctype = control.get('type')
    stype = s.get('type')
    if stype == 'boolean':
        return 'switch'
    if stype in ('action', 'path', 'addon', 'list', 'date', 'time'):
        return 'native'
    if control.get('multiselect'):
        return 'native'
    if s.get('options'):
        return 'choice'
    if stype in ('integer', 'number'):
        if ctype == 'slider' or (s.get('minimum') is not None and s.get('maximum') is not None and s.get('maximum') > s.get('minimum')) or ctype in ('spinner', 'edit'):
            return 'number'
        return 'native'
    if stype == 'string' and ctype in ('edit', None):
        return 'text'
    return 'native'


def _percent(control):
    return str(control.get('format')) == 'percentage' or '%' in str(control.get('formatlabel') or '')


def short_value(text):
    """A value that fits one line beside its label: Kodi's 'Default DejaVu Sans' reads 'DejaVu Sans'."""
    text = str(text)
    return text[len('Default '):] if text.startswith('Default ') and len(text) > 16 else text


def value_text(s):
    """The grey value on the right of a row, one line."""
    kind = kind_of(s)
    value = s.get('value')
    control = s.get('control') or {}
    if kind == 'switch':
        return ''
    if kind == 'choice':
        for option in s.get('options') or []:
            if option.get('value') == value:
                return short_value(option.get('label') or '')
        return short_value(value)
    if kind == 'number':
        if control.get('minimumlabel') and value == s.get('minimum'):      # Kodi's own word for the bottom of a range ("None": skip delay 0)
            return str(control['minimumlabel'])
        if isinstance(value, float):
            text = ('%.2f' % value).rstrip('0').rstrip('.')
        else:
            text = str(value)
        template = str(control.get('formatlabel') or '')
        if '{0' in template:                                                  # Kodi's unit text, e.g. "{0:d} ms" (owner: "it needs a label")
            return re.sub(r'\{0[^}]*\}', text, template)
        return text + (' %' if _percent(control) else '')
    if kind == 'text':
        if (s.get('control') or {}).get('hidden'):
            return '•' * min(8, len(str(value or '')))
        return str(value or '')
    if s.get('type') == 'list' and isinstance(value, list):       # a multi-choice (Skip steps): how many are on
        return '%d selected' % len(value) if value else t('None')
    return ''


def number_range(s):
    """(minimum, maximum, step) of a number setting, with Kodi's missing percent range filled in (0 to 100 in fives)."""
    control = s.get('control') or {}
    low, high, step = s.get('minimum'), s.get('maximum'), s.get('step') or 1
    if _percent(control) and not (high or 0) > (low or 0):
        return 0, 100, 5
    if low is None or high is None or high <= low:
        return None
    return low, high, step


def short_label(text):
    return SHORT.get(text, text)


def rows(groups, settings, localize, level='standard'):
    """The page: [{'type': 'title'|'row', ...}] in Kodi's order. `groups` from parse_groups, `settings` {id: JSON-RPC setting}, `localize(id) -> text`."""
    out = []
    for label_id, ids in groups:
        shown = [settings[i] for i in ids if i in settings and i not in HIDDEN]
        if not shown:
            continue
        title = localize(label_id) if label_id else ''
        out.append({'type': 'title', 'label': title})
        for s in shown:
            out.append({'type': 'row', 'id': s['id'], 'label': short_label(str(s.get('label') or s['id'])), 'kind': kind_of(s), 'value': value_text(s), 'on': bool(s.get('value')) if s.get('type') == 'boolean' else False,
                        'enabled': bool(s.get('enabled', True)), 'help': str(s.get('help') or ''), 'setting': s})
    return out


def hidden_count(all_ids, shown_ids):
    return len(set(all_ids) - set(shown_ids))


def step_value(s, direction):
    """A number setting one step up or down, or None at its end."""
    span = number_range(s)
    if not span:
        return None
    low, high, size = span
    value = s.get('value')
    nxt = max(low, min(high, value + direction * size))
    if isinstance(size, float) or isinstance(value, float):
        nxt = round(nxt, 2)
    return None if nxt == value else nxt


def option_rows(s):
    """[(label, value)] for a choice's picker (the app's numbered subtitle fonts by their short names: "1 Inter")."""
    import subtitle_style
    return [(subtitle_style.FONT_LABELS.get(str(o.get('label') or o.get('value')), str(o.get('label') or o.get('value'))), o.get('value')) for o in s.get('options') or []]


PALETTE = (('White', 'FFFFFFFF'), ('Yellow', 'FFFFD60A'), ('Cyan', 'FF64D2FF'), ('Green', 'FF30D158'), ('Orange', 'FFFF9F0A'), ('Pink', 'FFFF6AB0'), ('Grey', 'FFAEAEB2'), ('Black', 'FF000000'))


def setting_labels(xml_text, section, category):
    """{setting id: label id} of a category, for the settings Kodi's JSON-RPC leaves out."""
    root = ET.fromstring(xml_text)
    out = {}
    for sec in root.findall('section'):
        if sec.get('id') != section:
            continue
        for c in sec.findall('category'):
            if c.get('id') == category:
                for st in c.iter('setting'):
                    label = st.get('label')
                    if st.get('id') and label and label.isdigit():
                        out[st.get('id')] = int(label)
    return out


def synthesize(missing, labels, get_value, localize):
    """Settings Kodi's JSON-RPC does not list but reads and writes by name (the subtitle colour pickers and the background opacity): {id: setting} in the JSON-RPC shape."""
    out = {}
    for sid in missing:
        if not (sid.endswith('colorpick') or sid.endswith('bgopacity') or sid.endswith('shadowopacity')):
            continue
        value = get_value(sid)
        if value is None:
            continue
        label = localize(labels[sid]) if sid in labels else sid
        if sid.endswith('colorpick'):
            options = [{'label': name, 'value': code} for name, code in PALETTE]
            if str(value).upper() not in [code for _, code in PALETTE]:
                options.append({'label': '#' + str(value).upper(), 'value': value})
            out[sid] = {'id': sid, 'label': label, 'type': 'string', 'value': value, 'options': options, 'enabled': True, 'control': {'type': 'list'}, 'help': ''}
        else:
            out[sid] = {'id': sid, 'label': label, 'type': 'integer', 'value': value, 'minimum': 0, 'maximum': 100, 'step': 5, 'enabled': True, 'control': {'type': 'slider', 'format': 'percentage'}, 'help': ''}
    apply_dependencies(out, None)
    return out


def apply_dependencies(synth, settings):
    """The enabled / disabled rules Kodi's own page applies to those settings: the border colour only with a border, the background's colour and opacity only with a box, the shadow's only with a shadow."""
    pool = dict(settings or {})
    pool.update(synth)
    border = (pool.get('subtitles.bordersize') or {}).get('value')
    kind = (pool.get('subtitles.backgroundtype') or {}).get('value')
    for sid, s in synth.items():
        if sid == 'subtitles.bordercolorpick' and border is not None:
            s['enabled'] = bool(border)
        elif sid in ('subtitles.bgcolorpick', 'subtitles.bgopacity') and kind is not None:
            s['enabled'] = kind in (2, 3)
        elif sid in ('subtitles.shadowcolorpick', 'subtitles.shadowopacity') and kind is not None:
            s['enabled'] = kind == 1


# One-line rows with no "...": each label and value gets the largest text size (tier 0 = 44, 1 = 39, 2 = 34 units, all bold) that fits the room it has; a text that does not fit even at the
# smallest size (tier 3) scrolls instead of being cut. A row with a value shares its width between label and value in the split that needs the smallest sizes (a short value like "300" leaves
# the label most of the row). The skin's font is not available to Python, so widths are estimated per character (Inter Bold, rig renders 2026-11-29) with a margin.
ROW_W, ROW_PAD, SWITCH_W, CHEVRON = 972, 43, 130, 60
SPLITS = (('a', 340), ('s', 200), ('x', 130), ('l', 500))      # (name, the value's room); the label gets what is left of the row
CHAR_UNITS = (23.2, 20.6, 18.0)          # an average character's width at tiers 0, 1 and 2 (sizes 44, 39 and 34 since the bigger menus, owner 2026-11-30)
MARGIN = 1.1
FONTS = ('p_set0', 'p_set1', 'p_set2', 'p_set2')


def fit_tier(text, room):
    """0, 1 or 2 when the text fits `room` (canvas units) at that size, else 3 (scrolls)."""
    count = len(str(text or ''))
    for tier, per in enumerate(CHAR_UNITS):
        if count * per * MARGIN <= room:
            return tier
    return 3


def label_room(split_value_room):
    return ROW_W - 2 * ROW_PAD - split_value_room - CHEVRON


def plan(kind, label, value):
    """(split, label tier, value tier) for a row."""
    if kind == 'switch':
        return 'a', fit_tier(label, ROW_W - 2 * ROW_PAD - SWITCH_W - 30), 0
    if not value:
        return 'a', fit_tier(label, ROW_W - 2 * ROW_PAD - CHEVRON), 0
    best = None
    for name, room in SPLITS:
        lt, vt = fit_tier(label, label_room(room)), fit_tier(value, room)
        key = (max(lt, vt), lt + vt)
        if best is None or key < best[0]:
            best = (key, name, lt, vt)
    return best[1], best[2], best[3]


STOP = {'the', 'a', 'an', 'of', 'to', 'in', 'on', 'for', 'from', 'with', 'and', 'or', 'at', 'by', 'is', 'are', 'as', 'that', 'this', 'your'}
UNITS = {'seconds': 's', 'second': 's', 'minutes': 'min', 'minute': 'min', 'hours': 'h', 'hour': 'h', 'days': 'days', 'milliseconds': 'ms', 'ms': 'ms', 'mb': 'MB', 'gb': 'GB', 'kb': 'KB'}


def _worst(kind, label, value):
    split, lt, vt = plan(kind, label, value)
    return max(lt, vt)


def _words_to_fit(text, other, kind, is_label, value_for_label=''):
    """The text cut at a word boundary (no dots) until the row fits at the smallest size."""
    words = str(text).split()
    while len(words) > 1:
        words.pop()
        while len(words) > 1 and words[-1].lower() in STOP:      # never end on "the", "from", "of" ...
            words.pop()
        cut = ' '.join(words)
        worst = _worst(kind, cut, other) if is_label else _worst(kind, other, cut)
        if worst <= 2:
            return cut
    return ' '.join(words)


def tidy(kind, label, value):
    """(label, value) for one line with no "..." and no scrolling (owner, 2026-11-29: "english only so it doesn't do ..."; a scrolling label "makes no sense"): a text that does not fit even at
    the smallest size loses what matters least, in this order: a unit after a comma in the label moves to the value ("Library update delay, seconds" 300 -> "Library update delay" 300 s), a
    parenthetical in the label or value ("English (United States)" -> "English"), then trailing words."""
    label, value = str(label or ''), str(value or '')
    head, comma, tail = label.rpartition(', ')
    if comma and tail.lower() in UNITS and value and kind != 'switch':      # the unit belongs with the number, whether or not the row is tight
        label, value = head, '%s %s' % (value, UNITS[tail.lower()])
    if _worst(kind, label, value) <= 2:
        return label, value
    for _ in range(2):
        if ' (' in value:
            value = value.split(' (')[0].strip()
        if _worst(kind, label, value) <= 2:
            return label, value
        if ' (' in label:
            label = label.split(' (')[0].strip()
        if _worst(kind, label, value) <= 2:
            return label, value
    if fit_tier(value, value_room_max()) > 2:
        value = _words_to_fit(value, label, kind, False)
    if _worst(kind, label, value) > 2:
        label = _words_to_fit(label, value, kind, True)
    return label, value


def value_room_max():
    return max(room for _, room in SPLITS)
