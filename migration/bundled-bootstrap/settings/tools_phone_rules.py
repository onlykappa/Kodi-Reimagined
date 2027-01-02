"""The words and rules of a phone's What happened lately, System information and File manager (board v1.5/mobile-24; window: tools_phone.py, layout: tools_phone_page.py). The same rules
as the PC's pages (events_page.py, set_values.py, file_manager.py), which live in the Windows add-on a phone does not have. Plain Python: Kodi and the disk are passed in."""
import os
import re
import time

from reimagined_words import english, t

VIDEO = ('.mkv', '.mp4', '.avi', '.mov', '.m4v', '.wmv', '.ts', '.m2ts', '.webm', '.mpg', '.mpeg')
PICTURE = ('.jpg', '.jpeg', '.png', '.gif', '.bmp', '.webp', '.heic')
AUDIO = ('.mp3', '.flac', '.m4a', '.aac', '.ogg', '.wav', '.opus')
TEXT = ('.txt', '.nfo', '.srt', '.log', '.xml', '.json', '.ass', '.sub')
SIGN_IN = re.compile(r'(?i)\bsign(?:ed)?[ -]?(?:in|out)\b')      # "Sign-in needed", "Signed out"; never "No signal"
GREEN_KINDS = ('download', 'drive', 'update')
EMAIL = re.compile(r'(?i)\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b')
LOCAL_IP = re.compile(r'\b(?:10|127|172\.(?:1[6-9]|2\d|3[01])|192\.168)(?:\.\d{1,3}){2,3}\b')
LONG_SECRET = re.compile(r'\b[A-Za-z0-9_-]{32,}\b')


def scrub(text):
    """No key, address or account name on the page."""
    text = EMAIL.sub('[e-mail removed]', str(text or ''))
    return LONG_SECRET.sub('[key removed]', LOCAL_IP.sub('[local address]', text))


def positions(caps):
    """'first' | 'mid' | 'last' | 'only' per row; '' for a small heading (True in `caps`), which ends one card and begins the next."""
    out = []
    for i, cap in enumerate(caps):
        before, after = i > 0 and not caps[i - 1], i + 1 < len(caps) and not caps[i + 1]
        out.append('' if cap else 'mid' if before and after else 'last' if before else 'first' if after else 'only')
    return out


# --- What happened lately ------------------------------------------------------------------------------------------------------------------------------------------------
def dot(item):
    """red for a problem, yellow for one that waits for the person ("Sign-in needed"), green for something that worked, grey for the rest."""
    if item.get('kind') == 'problem':
        return 'yellow' if SIGN_IN.search(english(item.get('title')) or '') else 'red'
    return 'green' if item.get('kind') in GREEN_KINDS else 'grey'


def when(then, now=None, long=False):
    """'18:40' today, 'Yesterday', '12 Dec'; long: 'Today 18:40'."""
    now = time.time() if now is None else now
    a, clock = time.localtime(then), time.strftime('%H:%M', time.localtime(then))
    today = a[:3] == time.localtime(now)[:3]
    day = t('Today') if today else t('Yesterday') if a[:3] == time.localtime(now - 86400)[:3] else '%d %s' % (a[2], t(time.strftime('%b', a), 'month'))
    return '%s %s' % (day, clock) if long else clock if today else day


def short(line):
    """The first line or sentence: what a row has room for. The card a tap opens has the whole text."""
    return re.split(r'\n|(?<=[^\W\d_]{3})\. (?=[^\W\d_])', line, maxsplit=1)[0]


def events(items, only_problems=False, explain=None, now=None):
    """The rows, newest first (the store keeps them so). at: the place in `items`."""
    out = []
    for n, item in enumerate(items):
        if only_problems and item.get('kind') != 'problem':
            continue
        say = (explain(item) if explain else None) or {}
        fixes = say.get('fixes') or []
        line, more = scrub(say.get('line') or item.get('text')), scrub(say.get('safe') or say.get('happened'))
        out.append({'label': scrub(say.get('title') or item.get('title')), 'line': short(line), 'value': when(item.get('time') or 0, now), 'kind': 'dot', 'look': dot(item), 'more': '1', 'at': n,
                    'long': when(item.get('time') or 0, now, True), 'text': '[CR]'.join(x for x in (line, more if more != line else '') if x).replace('\n', '[CR]'),
                    'fix': fixes[0][0] if fixes else '', 'action': fixes[0][2] if fixes else ''})
    return out


# --- System information ----------------------------------------------------------------------------------------------------------------------------------------------------
def running(seconds):
    """'Just started', '12 min', '2 h 5 min', '1 day 3 h'; '' when it is not known, never a guess."""
    if seconds is None or seconds < 0:
        return ''
    minutes = int(seconds // 60)
    if minutes < 1:
        return t('Just started')
    if minutes < 60:
        return t('%d min') % minutes
    hours, minutes = divmod(minutes, 60)
    if hours < 24:
        return t('%d h %d min') % (hours, minutes) if minutes else '%d h' % hours
    days, hours = divmod(hours, 24)
    if hours:
        return t('%d day %d h' if days == 1 else '%d days %d h') % (days, hours)
    return t('%d day' if days == 1 else '%d days') % days


def screen(label):
    """'2556x1179 @ 60.00 Hz - Full screen' -> '1179 × 2556' (a phone is held upright); '' without a size."""
    found = re.search(r'(\d{3,5})\s*[x×]\s*(\d{3,5})', label or '')
    return '%d × %d' % tuple(sorted(int(n) for n in found.groups())) if found else ''


def space(free, total):
    return t('%d GB of %d GB') % (free // 10 ** 9, round(total / 1e9)) if free is not None and total else ''


def address(ip):
    """Only the first half: the page may end up in a picture someone sends."""
    parts = str(ip or '').split('.')
    return '.'.join(parts[:2] + ['x', 'x']) if len(parts) == 4 else ''


def android_memory(text):
    """(bytes in use, all) from /proc/meminfo."""
    found = dict(re.findall(r'^(MemTotal|MemAvailable):\s+(\d+)', text or '', re.M))
    try:
        total = int(found['MemTotal']) * 1024
        return total - int(found['MemAvailable']) * 1024, total
    except (KeyError, ValueError):
        return None, None


def memory(used, total):
    return t('%.1f of %d GB') % (used / 2.0 ** 30, round(total / 2.0 ** 30)) if used is not None and total else ''


# The credits at the foot of More details (board v1.5/credits-01, A): TMDB's own wording, English in every language.
TMDB = 'This product uses the TMDB API but is not endorsed or certified by TMDB.'
CREDITS = ('Watch history: Simkl', 'Intro times: IntroDB')
LINKS = ('simkl.com', 'introdb.app')


def facts(more, fact):
    """The rows of the first screen or of More details; a value that cannot be read leaves its row out. fact(name) -> words."""
    groups = ((t('Internet'), (('Connected by', 'link'), ('Address on this network', 'address'), ('Last speed test', 'speed'))),
              (t('Hardware'), (('Model', 'model'), ('Memory in use', 'memory')))) if more else (
        (t('This app'), (('Version', 'version'), ('Running for', 'running'))), (t('This phone'), (('System', 'system'), ('Screen', 'screen'), ('Free space', 'space'))))
    out = []
    for name, rows in groups:
        found = [(t(label), fact(key)) for label, key in rows]
        found = [{'label': label, 'value': value, 'kind': 'plain'} for label, value in found if value]
        out += [{'label': name, 'kind': 'cap'}] + found if found else []
    return out


# --- File manager --------------------------------------------------------------------------------------------------------------------------------------------------------
def kind_of(name):
    for word, ends in (('Video', VIDEO), ('Picture', PICTURE), ('Music', AUDIO), ('Text', TEXT)):
        if name.lower().endswith(ends):
            return word
    return 'File'


ICON = {'Video': 'play.png', 'Picture': 'image.png', 'Music': 'music.png', 'Text': 'file-lines.png', 'File': 'file.png'}


def size_words(size):
    for unit, step in (('GB', 1e9), ('MB', 1e6), ('KB', 1e3)):
        if size >= step:
            value = size / step
            return '%s %s' % (('%.1f' % value).rstrip('0').rstrip('.') if value < 10 else '%d' % round(value), unit)
    return t('%d bytes') % size


def about(name, size):
    return '%s · %s' % (t(kind_of(name)), size_words(size))


def join(folder, name, is_folder=False):
    return (folder if folder.endswith('/') else folder + '/') + name + ('/' if is_folder else '')


def parent(path, root):
    """The folder above, or None at the place's own top."""
    bare = path.rstrip('/')
    return None if bare == root.rstrip('/') else bare[:bare.rfind('/') + 1]


def crumb(place, root, path):
    """'This phone › Videos › 2024'; when that is long, only where it begins and the folder itself: 'This phone › … › 2024'."""
    parts = place.split(' › ') + [part for part in path[len(root):].split('/') if part]
    whole = ' › '.join(parts)
    return whole if len(parts) < 3 or len(whole) <= 38 else ' › '.join([parts[0], '…', parts[-1]])


def safe_name(name):
    """A name typed by the person, or '' when it cannot be one."""
    name = (name or '').strip()
    return '' if name in ('', '.', '..') or '/' in name or '\\' in name else name


def free_name(name, taken):
    """`name`, or 'name (2)' and on: a copy never writes over a file that is there."""
    base, end = os.path.splitext(name)
    n, out, low = 2, name, {x.lower() for x in taken}
    while out.lower() in low:
        out, n = '%s (%d)%s' % (base, n, end), n + 1
    return out


def phone_folders(home, android, isdir=os.path.isdir):
    """[(name, path)] of the person's own folders on this phone. Never the app's own data folder: a file deleted there could break the app. iPhone: what the Files app shows of the app;
    Android: the phone's shared folders, when the app may read them."""
    home = str(home).replace('\\', '/').rstrip('/')
    if android:
        root = '/storage/emulated/0/'
        names = (('Movies', 'Videos'), ('Download', 'Downloads'), ('Pictures', 'Pictures'), ('DCIM', 'Pictures'), ('Music', 'Music'))
    else:
        parts = home.split('/')
        root = '/'.join(parts[:parts.index('Documents') + 1] if 'Documents' in parts else parts[:-1]) + '/'
        names = (('Kodi Downloads', 'Kodi Downloads'), ('Elementum Downloads', 'Downloads'), ('Videos', 'Videos'), ('Movies', 'Videos'), ('Pictures', 'Pictures'), ('Music', 'Music'))
    out, used = [], set()
    for folder, word in names:
        if isdir(root + folder):
            out.append((folder if word in used or word == 'Kodi Downloads' else t(word), root + folder + '/'))
            used.add(word)
    return out


def apps_own(path, homes, persons=(), above=False, real=os.path.realpath):
    """Whether a folder is (in) one of the app's own: a file moved or deleted there could break the app. persons: the person's own folders, which on an iPhone may stand inside them.
    above: also a folder that has one of the app's own in it."""
    if '://' in path:
        return False
    flat = lambda p: real(str(p)).replace('\\', '/').rstrip('/').lower() + '/'
    here = flat(path)
    return not any(here.startswith(flat(p)) for p in persons) and any(here.startswith(flat(h)) or (above and flat(h).startswith(here)) for h in homes if h)


def listing(path, listdir, size_of, hidden=lambda folder: False):
    folders, files = listdir(path)
    rows = [{'name': f, 'path': join(path, f, True), 'folder': True} for f in sorted(folders, key=str.lower) if not f.startswith('.') and not hidden(join(path, f, True))]
    return rows + [{'name': f, 'path': join(path, f), 'folder': False, 'size': size_of(join(path, f))} for f in sorted(files, key=str.lower) if not f.startswith('.')]


def file_rows(rows, ticked=None):
    """ticked: the chosen paths while several are being chosen, else None."""
    out = []
    for r in rows:
        if r['folder']:
            out.append({'label': r['name'], 'line': t('Folder'), 'kind': 'tile', 'look': 'blue', 'icon': 'folder-closed.png', 'more': '1'})
        else:
            row = {'label': r['name'], 'line': about(r['name'], r.get('size', 0)), 'kind': 'tile', 'look': 'grey', 'icon': ICON[kind_of(r['name'])], 'more': '1'}
            if ticked is not None:
                row['tick'] = 'on' if r['path'] in ticked else 'off'
            out.append(row)
    return out
