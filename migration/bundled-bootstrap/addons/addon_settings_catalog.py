"""An add-on's settings (resources/settings.xml) as categories, groups and rows for our own add-on settings page (owner-approved docs/design/settings-redesign-mockups.html board G).
Kodi has two file formats: the old flat one (<settings><category label=".."><setting type="bool|text|enum|select|number|slider|lsep|action|folder..." visible="eq(-1,true)" ../>) and the
newer one (<section><category><group><setting type="boolean|integer|string|number|action|path"><control type=".."/><constraints/><dependencies/></setting>). Both parse into the same shape.
Pure functions (no Kodi): the page (addon_settings.py) hands in the XML text, a `localize(label) -> text` and a `get(setting id) -> value text`.

setting = {'id', 'label', 'kind': switch | choice | number | text | action | path | header, 'default', 'options': [(label, value)], 'range': (low, high, step) | None, 'action': builtin text,
           'secret': bool, 'hidden': bool (level above the owner's or an always-hidden setting), 'enable': condition | None, 'visible': condition | None}
A condition is ('v1', text) with relative references (eq(-2,true) = the setting two places above), or ('v2', [(setting id, operator, value), ...]) (all must hold)."""
import re
import xml.etree.ElementTree as ET

MAX_LEVEL = 2      # settings shown: level 0 (basic) to 2; Kodi's own level 3 and 4 are the add-on's hidden and internal ones


def _text(node, tag):
    child = node.find(tag)
    return (child.text or '').strip() if child is not None and child.text else ''


def _number(value, default=None):
    try:
        return float(value) if '.' in str(value) else int(value)
    except (TypeError, ValueError):
        return default


def parse(xml_text):
    """[{'id', 'label', 'groups': [{'label', 'settings': [setting]}]}] for a settings.xml of either format ([] when it cannot be read)."""
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError:
        return []
    section = root.find('section')
    if section is not None:
        return _parse_v2(section)
    return _parse_v1(root)


def _parse_v2(section):
    out = []
    for category in section.findall('category'):
        groups = []
        for group in category.findall('group'):
            rows = [s for s in (_setting_v2(n) for n in group.findall('setting')) if s]
            if rows:
                groups.append({'label': group.get('label') or '', 'settings': rows})
        if groups:
            out.append({'id': category.get('id') or '', 'label': category.get('label') or '', 'groups': groups})
    return out


def _setting_v2(node):
    kind_attr = node.get('type') or ''
    control = node.find('control')
    control_type = (control.get('type') if control is not None else '') or ''
    constraints = node.find('constraints')
    level = _number(_text(node, 'level'), 0)
    options, span = [], None
    if constraints is not None:
        for o in constraints.findall('options/option'):
            options.append((o.get('label') or (o.text or '').strip(), (o.text or '').strip()))
        low, high, step = (_text(constraints, t) for t in ('minimum', 'maximum', 'step'))
        if constraints.find('minimum') is not None:
            span = (_number(constraints.find('minimum').text, 0), _number(constraints.find('maximum').text if constraints.find('maximum') is not None else None, 100),
                    _number(constraints.find('minimum').get('step'), None) or _number(step, 1) or 1)
        if constraints.find('options') is not None and constraints.find('options').get('format') == 'addon':
            options = []
    if kind_attr == 'action' or control_type == 'button':
        kind = 'action'
    elif kind_attr == 'boolean':
        kind = 'switch'
    elif kind_attr == 'path':
        kind = 'path'
    elif options or control_type in ('spinner', 'list'):
        kind = 'choice'
    elif kind_attr in ('integer', 'number') or control_type in ('slider',):
        kind = 'number' if span else 'text'
    else:
        kind = 'text'
    deps = {}
    for d in node.findall('dependencies/dependency'):
        conds = [(c.get('setting') or '', c.get('operator') or 'is', (c.text or '').strip()) for c in d.findall('condition')]
        if conds:
            deps[d.get('type') or ''] = ('v2', conds)
    visible_flag = _text(node, 'visible')
    return {'id': node.get('id') or '', 'label': node.get('label') or '', 'kind': kind, 'default': _text(node, 'default'), 'options': options, 'range': span,
            'action': _text(node, 'data') or (_text(control, 'data') if control is not None else ''), 'secret': (control.get('hidden') == 'true') if control is not None else False,
            'hidden': level > MAX_LEVEL or visible_flag == 'false', 'enable': deps.get('enable'), 'visible': deps.get('visible'),
            'help': node.get('help') or ''}


def _parse_v1(root):
    out = []
    for category in root.findall('category'):
        groups, current = [], {'label': '', 'settings': []}
        for node in category.findall('setting'):
            kind_attr = node.get('type') or ''
            if kind_attr in ('lsep', 'sep'):
                if kind_attr == 'lsep' and node.get('label'):
                    if current['settings'] or current['label']:
                        groups.append(current)
                    current = {'label': node.get('label'), 'settings': []}
                    current['settings'].append({'id': '', 'label': '', 'kind': 'header', 'default': '', 'options': [], 'range': None, 'action': '', 'secret': False, 'hidden': False,
                                                'enable': None, 'visible': ('v1', node.get('visible')) if node.get('visible') else None, 'help': ''})
                else:
                    current['settings'].append({'id': '', 'label': '', 'kind': 'header', 'default': '', 'options': [], 'range': None, 'action': '', 'secret': False, 'hidden': False,
                                                'enable': None, 'visible': None, 'help': '', 'separator': True})
                continue
            setting = _setting_v1(node)
            if setting:
                current['settings'].append(setting)
        if current['settings']:
            groups.append(current)
        if groups:
            out.append({'id': category.get('id') or category.get('label') or '', 'label': category.get('label') or '', 'groups': groups})
    return out


def _setting_v1(node):
    kind_attr = node.get('type') or ''
    options, span = [], None
    values = (node.get('values') or '').split('|') if node.get('values') else []
    lvalues = (node.get('lvalues') or '').split('|') if node.get('lvalues') else []
    if kind_attr == 'bool':
        kind = 'switch'
    elif kind_attr == 'enum':
        kind = 'choice'
        options = [(lv or values[i] if i < len(values) else lv, str(i)) for i, lv in enumerate(lvalues or values)]
    elif kind_attr in ('select', 'labelenum'):
        kind = 'choice'
        options = [(v, v) for v in values]
    elif kind_attr in ('number', 'slider', 'integer'):
        kind = 'number'
        rng = (node.get('range') or '').split(',')
        if kind_attr == 'slider' and len(rng) == 3:
            span = (_number(rng[0], 0), _number(rng[2], 100), _number(rng[1], 1) or 1)
        elif len(rng) == 2:
            span = (_number(rng[0], 0), _number(rng[1], 100), 1)
        else:
            kind = 'text'
    elif kind_attr in ('action', 'executebuiltin'):
        kind = 'action'
    elif kind_attr in ('folder', 'file', 'path', 'fileenum', 'audio', 'video', 'image', 'executable', 'select_folder'):
        kind = 'path'
    elif kind_attr in ('text', 'ipaddress', 'date', 'time', 'labelenum_custom'):
        kind = 'text'
    else:
        return None
    if kind == 'text' and not node.get('id'):
        return {'id': '', 'label': node.get('label') or '', 'kind': 'header', 'default': '', 'options': [], 'range': None, 'action': '', 'secret': False, 'hidden': False,
                'enable': None, 'visible': ('v1', node.get('visible')) if node.get('visible') else None, 'help': '', 'note': True}
    hidden = node.get('visible') == 'false'
    return {'id': node.get('id') or '', 'label': node.get('label') or node.get('id') or '', 'kind': kind, 'default': node.get('default') or '', 'options': options, 'range': span,
            'action': node.get('action') or '', 'secret': node.get('option') == 'hidden', 'hidden': hidden,
            'enable': ('v1', node.get('enable')) if node.get('enable') not in (None, '', 'true') else None,
            'visible': ('v1', node.get('visible')) if node.get('visible') not in (None, '', 'true', 'false') else None, 'help': ''}


def _compare(op, have, want):
    if op in ('is', 'eq', '='):
        return str(have).lower() == str(want).lower()
    if op in ('!is', 'neq', '!eq'):
        return str(have).lower() != str(want).lower()
    a, b = _number(have), _number(want)
    if a is None or b is None:
        return False
    return {'gt': a > b, '>': a > b, 'lt': a < b, '<': a < b, 'ge': a >= b, '>=': a >= b, 'le': a <= b, '<=': a <= b}.get(op, False)


def _v1_term(term, here, flat, get):
    negate = term.startswith('!')
    body = term[1:] if negate else term
    m = re.match(r'^(eq|gt|lt)\(\s*(-?\w+)\s*,\s*(.*?)\s*\)$', body)
    if not m:
        return True
    op, ref, want = m.groups()
    if re.match(r'^-\d+$', ref):                       # the setting N places above, counting every row (separators included) of the category
        index = here + int(ref)
        have = get(flat[index]['id']) if 0 <= index < len(flat) and flat[index].get('id') else ''
    else:
        have = get(ref)
    have = {'1': 'true', '0': 'false'}.get(str(have).lower(), str(have)) if want in ('true', 'false') else have
    ok = _compare(op, have, want)
    return (not ok) if negate else ok


def holds(condition, here, flat, get):
    """True when a condition holds (None: always). `flat` is the category's settings in order; `here` this setting's index in it; `get(id)` the current value text."""
    if not condition:
        return True
    kind, body = condition
    if kind == 'v2':
        return all(_compare(op, get(sid), want) for sid, op, want in body)
    return any(all(_v1_term(t.strip(), here, flat, get) for t in chunk.split('+')) for chunk in str(body).split('|'))     # | is or, + is and


def category_rows(category, localize, get):
    """The page's rows for one category: [{'type': 'title'|'row', 'label', 'id', 'kind', 'value', 'on', 'enabled', 'setting'}], hidden settings left out, a title row for each group that has a name."""
    flat = [s for g in category['groups'] for s in g['settings']]
    rows, here = [], -1
    for group in category['groups']:
        titled = False
        group_rows = []
        for s in group['settings']:
            here += 1
            if s['hidden'] or not holds(s['visible'], here, flat, get):
                continue
            if s['kind'] == 'header':
                if s.get('separator'):
                    continue
                group_rows.append({'type': 'title', 'label': localize(s['label']), 'id': '', 'kind': 'header', 'value': '', 'on': False, 'enabled': True, 'setting': s})
                continue
            value = get(s['id']) if s['id'] else ''
            if s['kind'] == 'switch':
                shown, on = '', str(value).lower() == 'true'
            elif s['kind'] == 'choice':
                shown = next((localize(label) for label, v in s['options'] if str(v) == str(value)), value)
                on = False
            elif s['kind'] == 'text':
                shown, on = ('•' * min(8, len(value)) if s['secret'] else value), False
            elif s['kind'] == 'number':
                shown, on = str(value), False
            else:
                shown, on = '', False
            group_rows.append({'type': 'row', 'label': localize(s['label']), 'id': s['id'], 'kind': s['kind'], 'value': shown, 'on': on,
                               'enabled': holds(s['enable'], here, flat, get), 'setting': s})
        if not any(r['type'] == 'row' for r in group_rows):
            continue
        heading = localize(group['label']) if group['label'] else ''
        if heading and not titled and not (group_rows and group_rows[0]['type'] == 'title'):
            rows.append({'type': 'title', 'label': heading, 'id': '', 'kind': 'header', 'value': '', 'on': False, 'enabled': True, 'setting': {}})
        rows.extend(group_rows)
    return rows


BLUE, PURPLE, GREEN, ORANGE, RED, TEAL, PINK, SILVER = 'FF0A84FF', 'FFBF5AF2', 'FF30D158', 'FFFF9F0A', 'FFFF453A', 'FF64D2FF', 'FFFF375F', 'FF8E8E93'
# (keywords in a category's name, icon in the skin's icon folder, tile colour): the first match wins (board M1)
CATEGORY_ICONS = (
    (('general', 'main', 'basic'), 'gear.png', SILVER), (('widget', 'home', 'list', 'menu'), 'table-cells.png', BLUE), (('librar', 'collection', 'media'), 'folder.png', BLUE),
    (('api', 'key', 'account', 'login', 'auth', 'sign'), 'key.png', ORANGE), (('sync', 'trakt', 'scrobbl', 'watched'), 'rotate.png', BLUE), (('player', 'play', 'stream', 'source'), 'play.png', GREEN),
    (('expert', 'debug', 'troubleshoot', 'advanced', 'develop'), 'screwdriver-wrench.png', RED), (('network', 'connection', 'proxy', 'dns', 'language', 'region'), 'globe.png', TEAL),
    (('art', 'image', 'picture', 'icon'), 'image.png', ORANGE), (('notif', 'alert'), 'bell.png', RED), (('cache', 'storage', 'download', 'cloud'), 'cloud.png', TEAL),
    (('appear', 'theme', 'skin', 'colour', 'color', 'display'), 'palette.png', PURPLE), (('search', 'find'), 'magnifying-glass.png', SILVER), (('parental', 'privacy', 'security', 'lock'), 'lock.png', ORANGE),
    (('subtitle', 'caption', 'audio', 'video'), 'film.png', PURPLE), (('other', 'misc', 'more'), 'ellipsis.png', SILVER))


def category_icon(name):
    """(icon file, tile colour) for a category from words in its name."""
    low = str(name or '').lower()
    for words, icon, color in CATEGORY_ICONS:
        if any(w in low for w in words):
            return icon, color
    return 'sliders.png', SILVER


def category_sub(category, localize, get, limit=34):
    """One grey line of what is inside a category, from the names of its settings (as many as fit `limit` characters, whole names only; the first alone is cut at a word)."""
    names = [r['label'] for r in category_rows(category, localize, get) if r['type'] == 'row']
    out = ''
    for name in names:
        trial = name if not out else out + ', ' + name
        if len(trial) > limit:
            break
        out = trial
    if not out and names:
        words = names[0].split()
        while len(words) > 1 and len(' '.join(words)) > limit:
            words.pop()
        out = ' '.join(words)
    return out
