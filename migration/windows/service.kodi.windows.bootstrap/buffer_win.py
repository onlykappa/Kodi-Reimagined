"""Windows buffering (Version 1.2 build note, Sir 2026-12-22: "Windows must use our upgraded buffer system"; Set 2 board 4 screen 4).

Kodi on Windows reads streams ahead with 20 MB at 4x; the iPhone already runs 96 MB at 10x (portrait.tune_cache, cache_tune.py). apply() moves Windows to the
same values once, and only where Kodi still has its own defaults or the values we wrote: a person's choice is never overwritten. When the person picks a value on
Services > Buffering, chosen() records it and apply() leaves both values alone from then on. Reset (on that page) brings back 96 MB and 10x.
suggestion() turns a speed test into the board's two values; nothing changes until the person presses Use these.
"""
import json
import os

MEMORY, FACTOR = 'filecache.memorysize', 'filecache.readfactor'
OURS = {MEMORY: 96, FACTOR: 1000}                 # 1000 = 10x the video's bitrate
KODI_DEFAULTS = {MEMORY: 20, FACTOR: 400}
MARKER = 'buffer-windows.json'
MEMORY_CHOICES = ((32, 'Old or small PC'), (64, 'Light use'), (96, 'Recommended'), (192, 'Large files'), (384, 'Needs 1 GB spare'))
FACTOR_CHOICES = ((1000, 'Recommended'), (1500, 'Fast lines'), (2000, 'Very fast lines'))
SPEED_TABLE = ((250.0, 96, 2000, 'Large 4K files'), (100.0, 96, 1500, '4K'), (25.0, 96, 1000, '4K at normal sizes'), (0.0, 192, 1000, '1080p or lower'))


def factor_words(value):
    return '%g×' % (value / 100.0)


def suggestion(mbit):
    """(memory MB, read factor, good for) for a measured speed in Mbit/s (board 4 screen 4A)."""
    for floor, memory, factor, words in SPEED_TABLE:
        if mbit >= floor:
            return memory, factor, words
    return SPEED_TABLE[-1][1:]


def _marker(profile):
    return os.path.join(profile, MARKER)


def read_marker(profile):
    try:
        with open(_marker(profile), encoding='utf-8') as handle:
            return json.load(handle)
    except (OSError, ValueError):
        return {}


def write_marker(profile, data):
    os.makedirs(profile, exist_ok=True)
    with open(_marker(profile), 'w', encoding='utf-8') as handle:
        json.dump(data, handle)


def chosen(profile, setting, value):
    """The person picked this value on the Buffering page: remember it, so apply() never changes it."""
    data = read_marker(profile)
    data.setdefault('chosen', {})[setting] = value
    write_marker(profile, data)


def forget_choices(profile):
    data = read_marker(profile)
    data.pop('chosen', None)
    write_marker(profile, data)


def plan(current, marker):
    """{setting: value} apply() should write, given Kodi's current values and the marker."""
    picked = marker.get('chosen') or {}
    written = marker.get('written') or {}
    out = {}
    for setting, want in OURS.items():
        if setting in picked:
            continue
        now = current.get(setting)
        if now is None or now == want:
            continue
        if now == KODI_DEFAULTS[setting] or now == written.get(setting):
            out[setting] = want
    return out


def apply(xbmc, profile, log=lambda text: None):
    def rpc(method, params):
        raw = xbmc.executeJSONRPC(json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params}))
        try:
            return (json.loads(raw).get('result') or {})
        except ValueError:
            return {}
    current = {s: rpc('Settings.GetSettingValue', {'setting': s}).get('value') for s in OURS}
    marker = read_marker(profile)
    todo = plan(current, marker)
    for setting, value in todo.items():
        rpc('Settings.SetSettingValue', {'setting': setting, 'value': value})
    if todo:
        marker['written'] = dict(OURS)
        write_marker(profile, marker)
        log('[kodi-windows] buffering: %s' % ', '.join('%s=%s' % kv for kv in sorted(todo.items())))
    return todo
