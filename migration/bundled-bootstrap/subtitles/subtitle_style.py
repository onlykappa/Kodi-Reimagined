"""The subtitle style Settings > Player > Test subtitles lets you try (owner, 2026-11-29: "a button that opens a black video player that has text as subtitles and we could test
different styles ... then apply to all"). Kodi keeps one subtitle style for every video (Settings > Player > Subtitles), so the test changes those settings while a sample plays
and Kodi redraws the sample itself, exactly as it will draw a downloaded file's subtitles; Cancel puts every value back. Pure functions over Kodi's own settings data
(JSON-RPC Settings.GetSettings): a setting this Kodi does not have is simply not offered."""
import json
from reimagined_words import t

SAMPLE = 'This is how subtitles look.\nChange anything, then tap Apply.'
TABS = (
    ('text', 'Text', (('subtitles.fontsize', 'Size', 'number'), ('subtitles.fontname', 'Font', 'choice'), ('subtitles.align', 'Position', 'choice'), ('subtitles.style', 'Style', 'choice'))),
    ('colour', 'Colour', (('subtitles.colorpick', 'Colour', 'color'), ('subtitles.opacity', 'Opacity', 'percent'), ('subtitles.bordersize', 'Border size', 'percent'),
                          ('subtitles.bordercolorpick', 'Border colour', 'color'))),
    ('background', 'Background', (('subtitles.backgroundtype', 'Background', 'choice'), ('subtitles.bgcolorpick', 'Colour', 'color'), ('subtitles.bgopacity', 'Opacity', 'percent'),
                                  ('subtitles.blur', 'Blur', 'percent'))),
)
IDS = tuple(sid for _, _, rows in TABS for sid, _, _ in rows)
PALETTE = (('White', 'FFFFFFFF'), ('Yellow', 'FFFFD60A'), ('Cyan', 'FF64D2FF'), ('Green', 'FF30D158'), ('Orange', 'FFFF9F0A'), ('Pink', 'FFFF6AB0'), ('Grey', 'FFAEAEB2'), ('Black', 'FF000000'))
PERCENT = (0, 100, 5)
ROWS_MAX = 4


def rpc(execute, method, params=None):
    answer = json.loads(execute(json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params or {}})))
    return answer.get('result')


def fetch(execute):
    """{setting id: {'type', 'value', 'min', 'max', 'step', 'options', 'enabled'}} for the subtitle style settings this Kodi has."""
    found = (rpc(execute, 'Settings.GetSettings', {'level': 'expert', 'filter': {'section': 'player', 'category': 'subtitles'}}) or {}).get('settings') or []
    out = {}
    for s in found:
        if s.get('id') in IDS:
            out[s['id']] = {'type': s.get('type'), 'value': s.get('value'), 'min': s.get('minimum'), 'max': s.get('maximum'), 'step': s.get('step'),
                            'options': [(o.get('value'), str(o.get('label'))) for o in (s.get('options') or [])], 'enabled': s.get('enabled', True)}
    for sid in IDS:   # Kodi's JSON-RPC does not list its colour settings (colour pickers) with the others, but reads and writes them by name
        if sid not in out and (sid.endswith('colorpick') or sid == 'subtitles.bgopacity'):
            value = (rpc(execute, 'Settings.GetSettingValue', {'setting': sid}) or {}).get('value')
            if value is not None:
                out[sid] = {'type': 'string' if sid.endswith('colorpick') else 'integer', 'value': value, 'min': None, 'max': None, 'step': None, 'options': [], 'enabled': True}
    depend(out)
    auto_style(execute, out)
    return out


AUTO = -1   # Style "Auto": the subtitle file's own styling (italics, bold) is kept; any other Style overrides it (owner, build 850: "some movies auto italics")


def auto_style(execute, meta):
    """Puts "Auto" in front of Style's choices. Auto is subtitles.overridestyles = 0 (Kodi keeps a file's own styles); picking Normal, Bold, Italics or Bold italics turns
    the override on (2: styles, not positions) and sets the style."""
    style = meta.get('subtitles.style')
    if not style:
        return
    override = (rpc(execute, 'Settings.GetSettingValue', {'setting': 'subtitles.overridestyles'}) or {}).get('value')
    if override is None:
        return
    style['options'] = [(AUTO, t('Auto'))] + list(style['options'])
    if override == 0:
        style['value'] = AUTO


def depend(meta):
    """The dependencies Kodi's own page applies, for settings its JSON-RPC does not report as enabled or not: the border colour only with a border, the background's colour and
    opacity only with a box."""
    border = (meta.get('subtitles.bordersize') or {}).get('value')
    box = (meta.get('subtitles.backgroundtype') or {}).get('value') in (2, 3)
    if 'subtitles.bordercolorpick' in meta and border is not None:
        meta['subtitles.bordercolorpick']['enabled'] = bool(border)
    for sid in ('subtitles.bgcolorpick', 'subtitles.bgopacity'):
        if sid in meta and 'subtitles.backgroundtype' in meta:
            meta[sid]['enabled'] = box


def safe_stop(execute, stop, sleep):
    """Stops the sample. Kodi 21.3 in the desktop rig crashes when a video that shows subtitles on a Box background is stopped (found by scripts/rig_subtitle_compare.py), so the background
    is switched to none for the stop and put back after: the person's own style and their subtitles on/off choice are left exactly as they were."""
    kind = (rpc(execute, 'Settings.GetSettingValue', {'setting': 'subtitles.backgroundtype'}) or {}).get('value')
    boxed = kind in (2, 3)
    if boxed:
        write(execute, 'subtitles.backgroundtype', 0)
        sleep(0.5)
    stop()
    if boxed:
        sleep(0.5)
        write(execute, 'subtitles.backgroundtype', kind)


def snapshot(meta):
    return {sid: m['value'] for sid, m in meta.items()}


def write(execute, sid, value):
    if sid == 'subtitles.style':
        auto = value == AUTO
        if rpc(execute, 'Settings.GetSettingValue', {'setting': 'subtitles.overridestyles'}) is not None:
            rpc(execute, 'Settings.SetSettingValue', {'setting': 'subtitles.overridestyles', 'value': 0 if auto else 2})
        if auto:
            return
    rpc(execute, 'Settings.SetSettingValue', {'setting': sid, 'value': value})


def restore(execute, values):
    for sid, value in values.items():
        write(execute, sid, value)


def _color_name(value):
    text = str(value or '').upper()
    for name, code in PALETTE:
        if code == text:
            return t(name)
    return '#' + text if text else ''


def _range(kind, m):
    if kind == 'percent':
        return PERCENT
    low = m.get('min')
    high = m.get('max')
    step = m.get('step') or 1
    if low is None or high is None or (low == 0 and high == 0):
        return PERCENT
    return low, high, step


# The five fonts the app brings (scripts/fetch_subtitle_fonts.py, migration/subtitle-fonts/source-lock.json), numbered so a label is short and the list sorts the same everywhere. Kodi
# lists a font by the family name inside the file (desktop rig, 2026-11-30), older builds by the file name; both get the number.
FONT_LABELS = {'1-Inter.ttf': '1 Inter', '2-Roboto.ttf': '2 Roboto', '3-OpenSans.ttf': '3 Open Sans', '4-NotoSans.ttf': '4 Noto Sans', '5-Atkinson.ttf': '5 Atkinson',
               'Inter': '1 Inter', 'Roboto': '2 Roboto', 'Open Sans': '3 Open Sans', 'Noto Sans': '4 Noto Sans', 'Atkinson Hyperlegible': '5 Atkinson'}
SHORT = dict({'Bottom of screen': 'Bottom', 'Bottom of video': 'Video bottom', 'Top of screen': 'Top', 'Top of video': 'Video top', 'Default DejaVu Sans': 'Default'}, **FONT_LABELS)
VALUE_CHARS = 14        # what the sheet's value column holds on one line at its text size


def fit(label):
    """A choice's words on one line, never cut with dots (owner: "I never want it to say ..."): known long names are shortened, anything else loses its last words."""
    label = t(SHORT.get(label, label))
    if label.startswith('Default ') and len(label) > VALUE_CHARS:
        return 'Default'
    words = label.split()
    while len(words) > 1 and len(' '.join(words)) > VALUE_CHARS:
        words.pop()
    return ' '.join(words)


def value_text(kind, m):
    value = m.get('value')
    if kind == 'color':
        return _color_name(value)
    if kind == 'choice':
        for option, label in m.get('options') or []:
            if option == value:
                return fit(label)
        return fit(str(value))
    if kind == 'percent':
        return '%d %%' % value
    if isinstance(value, float):
        return ('%.1f' % value).rstrip('0').rstrip('.')
    return str(value)


def step(kind, m, direction):
    """The setting's value one step down (-1) or up (1), or None when it is already at its end."""
    value = m.get('value')
    if kind == 'color':
        codes = [code for _, code in PALETTE]
        index = codes.index(str(value).upper()) if str(value).upper() in codes else (0 if direction > 0 else len(codes) - 1)
        nxt = index + direction if str(value).upper() in codes else index
        return codes[nxt] if 0 <= nxt < len(codes) else None
    if kind == 'choice':
        values = [option for option, _ in m.get('options') or []]
        if value not in values:
            return None
        nxt = values.index(value) + direction
        return values[nxt] if 0 <= nxt < len(values) else None
    low, high, size = _range(kind, m)
    nxt = value + direction * size
    nxt = max(low, min(high, nxt))
    if isinstance(value, float) or isinstance(size, float):
        nxt = round(nxt, 2)
    return None if nxt == value else nxt


def rows(tab, meta):
    """The rows of one tab: [{'id', 'label', 'kind', 'value', 'swatch', 'dec', 'inc', 'enabled'}] for the settings this Kodi has (at most ROWS_MAX)."""
    out = []
    for key, _, specs in TABS:
        if key != tab:
            continue
        for sid, label, kind in specs:
            m = meta.get(sid)
            if not m:
                continue
            out.append({'id': sid, 'label': t(label), 'kind': kind, 'value': value_text(kind, m), 'swatch': str(m['value']).upper() if kind == 'color' else '',
                        'dec': step(kind, m, -1) is not None, 'inc': step(kind, m, 1) is not None, 'enabled': bool(m.get('enabled', True))})
    return out[:ROWS_MAX]


def tabs(meta):
    """[(key, label)] for the tabs that have at least one setting."""
    return [(key, t(label)) for key, label, _ in TABS if rows(key, meta)]


def change(execute, meta, sid, direction):
    """Move one setting a step and write it (Kodi redraws the sample at once). Returns the new value, or None when nothing changed."""
    spec = next(((kind) for _, _, specs in TABS for s, _, kind in specs if s == sid), None)
    if spec is None or sid not in meta:
        return None
    value = step(spec, meta[sid], direction)
    if value is None:
        return None
    write(execute, sid, value)
    meta[sid]['value'] = value
    return value


def srt(seconds=180):
    """The sample subtitle file: one cue for the whole clip."""
    end = seconds - 1
    return '1\n00:00:00,000 --> %02d:%02d:%02d,000\n%s\n' % (end // 3600, end % 3600 // 60, end % 60, t(SAMPLE))
