"""What may stand in the file of "Report a problem" (board v1.5/mobile-13). Sir's rule: no mail address, no address of a device at home, no film title, no key, token or link.
Plain Python, no Kodi, no network.

Two steps, the second on the finished text:
1. A log line is not searched for private words: it is built up again from words known to be harmless. Known are the sentences our own code writes to the log (Phrases reads them
   from our own .py files), a few of Kodi's own, numbers with a unit and the names of errors. Everything between them is taken out, whatever it is. A line without one known sentence is
   left out whole.
2. finish() looks at the finished text for every kind of private data and for the titles this phone knows. What it can take out it takes out; a line it cannot clean (a file name, a
   path, an address written in code) is left out whole and counted. faults() is the last look, and it must find nothing."""
import ast
import ipaddress
import json
import os
import re
import threading
import unicodedata
from urllib.parse import unquote

OPEN, SHUT = '\ue000', '\ue001'      # round the kind of what was taken out: the page shows it as a grey word, the file has nothing there
TITLE, ADDRESS, KEY, OTHER = 'title', 'address', 'key', 'other'
MARK = re.compile(OPEN + '([a-z]+)' + SHUT)


def once(read):
    """read(), done one time and kept: whoever asks while it runs waits for it. The page has the sentences read while the person reads the page (22 s on a busy laptop, 2026-12-31)."""
    lock, kept = threading.Lock(), []

    def get():
        with lock:
            if not kept:
                kept.append(read())
            return kept[0]
    return get


def mark(kind):
    return OPEN + kind + SHUT


# ---- the words of our own log lines ------------------------------------------------------------------------------------------------------------------------------------
LOGGERS = re.compile(r'(?i)log|note|event|write|trace|debug|warn|exception|^say$')
MAY_LOG = re.compile(r'(?i)(?:log|note|event|write|trace|debug|warn|exception)\w*\s*\(|\bsay\s*\(')      # a file without one of these has no call of a logger and is not read any closer
FILLED = re.compile(r'%%|%(?:\(\w+\))?[-+ #0-9.*]*[sdrfgixX]|\{[^{}]*\}|\[/?[A-Z]+[^\]]*\]|[\r\n]+')
KODI = ('Starting Kodi', 'Kodi compiled', 'Running on', 'CCurlFile::Open', 'CCurlFile::Exists', 'CCurlFile::Stat', 'CFileCurl::Open', 'failed with code', 'Failed to open', 'Error opening',
        'CVideoPlayer::OpenInputStream', 'CVideoPlayer::Process', 'error opening', 'Error creating demuxer', 'CDVDPlayer::OpenInputStream', 'VideoPlayer: OpenFile', 'Opening stream',
        'EXCEPTION Thrown', 'PythonToCppException', '-->Python callback/script returned the following error<--', '-->End of Python script error report<--', 'Python script', "didn't stop in",
        "didn't stop in 5 seconds - let's kill it", 'CFileCache::Process', 'Skin has invalid include', 'Control %d in window', 'has been asked to focus', "but it can't",
        'Timeout was reached', 'Could not connect to server', "Couldn't connect to server", "Couldn't resolve host name", 'SSL connect error', 'Out of memory', 'Previous line repeats',
        'Activating window ID', 'Deactivating window ID', 'CPythonInvoker', 'stream stalled', 'No space left on device', 'Permission denied',
        'GetDirectory - Error getting', 'timeout waiting for buffer', 'large audio sync error', 'Kodi is not playing any file', 'Closing stream player', 'waiting for threads to exit',
        'Creating video codec with codec id', 'OpenSink - initialize sink', 'is not supported by renderer')
WORD = re.compile(r"[^\W_]+(?:['\u2019][^\W_]+)*")


# what can stand between two calls: a comment, a string (the brackets in it do not count), the name of something that is only being made, and a call of a logger
_TEXT = r'''\#[^\n]*|\"\"\"(?:[^\\]|\\.)*?\"\"\"|\'\'\'(?:[^\\]|\\.)*?\'\'\'|"(?:[^"\\\n]|\\.)*"|'(?:[^'\\\n]|\\.)*\''''
CALL = re.compile(_TEXT + r'|\b(?:def|class)\s+\w+|(?P<name>\b[^\W\d]\w*)\s*(?P<open>\()', re.S)
BRACKET = re.compile(_TEXT + r'|[()\[\]{}]', re.S)


def _calls(source):
    """The calls of a logger in one .py file, each as a parsed call. Only their own text is parsed: all of our files, parsed whole, took 20 s on a PC (2026-12-30)."""
    if not MAY_LOG.search(source):
        return
    spot = 0
    while True:
        found = CALL.search(source, spot)
        if not found:
            return
        spot = found.end()
        if not found['open'] or not LOGGERS.search(found['name']):
            continue
        deep, end = 1, spot
        while deep:
            sign = BRACKET.search(source, end)
            if not sign:
                raise SyntaxError('a bracket stays open')
            end = sign.end()
            deep += 1 if sign[0] in '([{' else -1 if sign[0] in ')]}' else 0
        yield ast.parse('_' + source[found.start('open'):end], mode='eval').body
        spot = end


def _whole(source):
    return [c for c in ast.walk(ast.parse(source)) if isinstance(c, ast.Call) and LOGGERS.search(getattr(c.func, 'attr', '') or getattr(c.func, 'id', ''))]


def _pieces(text):
    """The fixed parts of a log sentence that are long enough to say something: two words or more. One word alone could be a title."""
    for piece in FILLED.split(text):
        piece = piece.strip(' \t-:;,.\'"()[]=>/|\u00b7\u2014\u2013')
        words = WORD.findall(piece)
        if len(words) >= 2 and len(piece) >= 8 and any(len(w) >= 4 for w in words) and not risky(piece):
            yield piece


class Phrases:
    """Our own log sentences: phrases (two words or more) and names ('quality_checked', one word with nothing but small letters, digits, _ and -)."""

    def __init__(self, phrases=(), names=(), modules=()):
        self.first, self.names, self.modules = {}, set(names), set(modules)
        for phrase in set(phrases) | {p for text in KODI for p in _pieces(text)}:
            word = WORD.search(phrase)
            self.first.setdefault(word[0], []).append((phrase, word.start()))
        for rows in self.first.values():
            rows.sort(key=lambda row: len(row[0]), reverse=True)

    @classmethod
    def read(cls, folders):
        phrases, names, modules = set(), set(), set()
        for folder in folders:
            for where, inside, files in os.walk(folder):
                inside[:] = [d for d in inside if d not in ('__pycache__', 'language')]
                for name in files:
                    if not name.endswith('.py'):
                        continue
                    modules.add(name)
                    try:
                        with open(os.path.join(where, name), encoding='utf-8') as handle:
                            source = handle.read()
                        try:
                            calls = list(_calls(source))
                        except (ValueError, SyntaxError):
                            calls = _whole(source)
                    except (OSError, ValueError, SyntaxError):
                        continue
                    for call in calls:
                        for part in list(call.args) + [k.value for k in call.keywords]:
                            for word in ast.walk(part):
                                if isinstance(word, ast.Constant) and isinstance(word.value, str) and len(word.value) < 600:
                                    phrases.update(_pieces(word.value))
                                    if re.fullmatch(r'[a-z][a-z0-9]*(?:[_-][a-z0-9]+)*', word.value) and 2 < len(word.value) < 41:
                                        names.add(word.value)
        return cls(phrases, names, modules)

    def at(self, text, spot, word):
        """The longest known sentence that begins at this word, or ''."""
        for phrase, before in self.first.get(word, ()):
            start = spot - before
            if start < 0 or not text.startswith(phrase, start):
                continue
            end = start + len(phrase)
            if not (text[end:end + 1].isalnum() and phrase[-1].isalnum()) and not (start and text[start - 1].isalnum() and phrase[0].isalnum()):
                return start, end
        return None


SAFE = re.compile(r"""\s+|[-:;,.()=+/|<>\u2026\u00b7\u2014\u2013%*#!?]+
    |(?<![\w.])\d+(?:\.\d+)?(?:\s?(?:s|ms|sec|seconds|min|minutes|h|days|MB|KB|GB|kB|bytes|B|MB/s|Mbit/s|KB/s|%|x))?(?![\w.]*[^\W\d])
    |(?<!\w)HTTP(?:\s\d{3})?(?!\w)
    |(?<![\w.])(?:[A-Za-z_]+\.)*[A-Z][A-Za-z]*(?:Error|Exception|Timeout)(?!\w)
    |(?<!\w)(?:True|False|None)(?!\w)""", re.X)
UNIT = re.compile(r'\d\s?[A-Za-z%]')
PLACE = re.compile(r'(?i)\b(?:failed with code|error code|exit code|http|status|build|line|attempt|try)\W{0,3}$')      # a bare number says something harmless only here
BEFORE_NAME = re.compile(r'(?i)\b(?:for|title|titles|of|opened|opening|open|play|playing|played|named|called|show|film|movie|episode|season|id|tmdb|imdb|trakt|name)\W*$')


def _gap(text, before):
    """What stands between two known sentences: kept when it is only signs, numbers and names of errors; else a mark, with the signs round it."""
    spot, numbers = 0, []
    while spot < len(text):
        found = SAFE.match(text, spot)
        if not found or not found[0]:
            break
        if found[0][0].isdigit():
            numbers.append(found[0])
        spot = found.end()
    bare = [n for n in numbers if not UNIT.search(n)]      # 1234-5678, 123456: a code or a phone number looks like that
    odd = bool(bare) and not (len(bare) == 1 and re.fullmatch(r'\d{1,4}', bare[0]) and PLACE.search(before + text[:text.index(bare[0])]))
    if spot == len(text) and not odd and not (numbers and BEFORE_NAME.search(before)):
        return text
    kind = _kind(text, before)
    left, right = re.match(r'[\s:(=,\u2014\u00b7-]*', text)[0], ENDING.search(text)[0]      # how long it took and the name of an error are kept
    return left + mark(kind) + (right if len(left) + len(right) < len(text) else '')


ENDING = re.compile(r'(?:\s(?:in|after)\s\d+(?:\.\d+)?\s?m?s(?!\w))?(?:[\s:(\u2014-]+(?:[a-z_]+\.)*[A-Z][A-Za-z]*(?:Error|Exception|Timeout))?[\s:),;\u2014\u00b7-]*$')


def _kind(text, before):
    if LINK.search(text) or MAIL.search(text) or HOST.search(text) or _homes(text):
        return ADDRESS
    if any(p.search(text) for p in KEYS):
        return KEY
    return TITLE if MEDIA.search(text) or BEFORE_NAME.search(before) else OTHER


def rebuild(message, phrases):
    """One log message out of known words only; '' when there is no known sentence in it."""
    out, last, spot, known = '', 0, 0, False
    record = message.find('{')
    if record > 0 and message.rstrip().endswith('}'):
        try:
            facts = json.loads(message[record:])
        except ValueError:
            facts = None
        if isinstance(facts, dict):
            head, kept = rebuild(message[:record], phrases), _facts(facts, phrases)
            return '%s %s' % (head.strip(), kept) if head and kept else ''
    message = MARK.sub(' ', message.replace(OPEN, ' ').replace(SHUT, ' '))
    while True:
        word = WORD.search(message, spot)
        if not word:
            break
        found = phrases.at(message, word.start(), word[0])
        if found and found[0] >= last:
            out += _gap(message[last:found[0]], out) + message[found[0]:found[1]]
            last = spot = found[1]
            known = True
        else:
            spot = word.end()
    return re.sub(r'\s+', ' ', out + _gap(message[last:], out)).strip() if known else ''


FACTS = ('component', 'event', 'stage', 'state', 'page', 'reason', 'kind', 'result', 'phase', 'status', 'mode', 'type')
NUMBERS = re.compile(r'^(?:seconds|elapsed|took|ms|count|code|status|attempt|tries|bytes|size|build|[a-z_]+_(?:ms|seconds|bytes|count|code))$')


def _facts(record, phrases):
    out = []
    for name in sorted(record):
        value = record[name]
        if isinstance(value, str):
            ours = name == 'page' and value + '.py' in phrases.modules      # a page of ours goes by its file's name
            if name in FACTS and (ours or value in phrases.names or re.fullmatch(r'[A-Z][A-Za-z]*(?:Error|Exception)', value)):
                out.append('%s=%s' % (name, value))
        elif isinstance(value, (bool, int, float)) and NUMBERS.match(name) and abs(value) < (1000 if name.endswith(('code', 'status')) else 1e12):
            out.append('%s=%s' % (name, value))
    return ' '.join(out)


# ---- a whole log --------------------------------------------------------------------------------------------------------------------------------------------------------
STAMP = re.compile(r'^\d{4}-\d\d-\d\d (\d\d:\d\d:\d\d)\.\d+ T:\d+\s+(\w+) <[^>]*>: ?(.*)$')
FRAME = re.compile(r'^\s*File "([^"]+)", line (\d+), in ([A-Za-z_<>]\w*>?)')
RAISED = re.compile(r"^(?:Error Type: <class '(?:\w+\.)*(\w+)'>|(?:[a-z_]\w*\.)*([A-Z]\w*(?:Error|Exception|Timeout|Interrupt|Exit))(?::.*)?)$")
MOST = 600      # useful lines of one run, the newest


def log_lines(text, phrases, most=MOST):
    """-> ([line], how many were left out whole). The newest lines are kept. A line that says the same again and again is written the first and the last time, the last with its number:
    601 times "not found." took the room of everything else (a PC, 2026-12-31)."""
    out, left = [], 0
    for raw in str(text or '').splitlines():
        found = STAMP.match(raw)
        if found:
            clock, level, message = found.groups()
            said = rebuild(message, phrases)
            if said:
                out.append('%s %s%s' % (clock, level + ': ' if level in ('error', 'warning', 'fatal') else '', said))
            elif message.strip():
                left += 1
            continue
        frame, raised = FRAME.match(raw), RAISED.match(raw.strip())
        if frame and re.split(r'[/\\]', frame[1])[-1] in phrases.modules:
            out.append('  in %s, line %s' % (re.split(r'[/\\]', frame[1])[-1], frame[2]))
        elif raised:
            out.append('  ' + (raised[1] or raised[2]))
        elif raw.strip():
            left += 1
    return _once(out)[-most:], left


AGAIN = 3      # a line said more often than this is counted instead


def _once(lines):
    """`lines` without the repeats. The clock in front does not count, nor do numbers: "served in 31 ms" and "served in 47 ms" say the same."""
    def said(line):
        return line if line.startswith('  ') else re.sub(r'\d+(?:\.\d+)?', '#', line[9:])
    count, last = {}, {}
    for n, line in enumerate(lines):
        count[said(line)], last[said(line)] = count.get(said(line), 0) + 1, n
    out, begun = [], set()
    for n, line in enumerate(lines):
        what = said(line)
        if count[what] <= AGAIN or what not in begun or line.startswith('  '):
            out.append(line)
        elif last[what] == n:
            out.append('%s (%d times)' % (line, count[what]))
        begun.add(what)
    return out


# ---- what may never stand in the finished text ----------------------------------------------------------------------------------------------------------------------------
LINK = re.compile(r'(?i)(?<![a-z0-9])[a-z][a-z0-9+.-]{1,30}:(?://|\\\\|(?=\?xt))\S*|\bmagnet:\S*|\bwww\.\S+|(?<!\w)(?://|\\\\)[^\s/\\]\S*')
MAIL = re.compile(r'[^\s@<>"\'(]*@[^\s<>"\')]+')
HOST = re.compile(r'(?i)(?<![\w.-])(?:[^\W_](?:[\w-]*[^\W_])?\.)+(?!(?:py|log|txt|json|xml|zip)(?![\w-]))(?:[^\W\d_]{2,}|xn--[a-z0-9-]+)\.?(?::\d+)?(?![\w-])')
V4 = re.compile(r'(?<![\d.])(\d{1,3})[._-](\d{1,3})[._-](\d{1,3})[._-](\d{1,3})(?!\d)(?::\d+)?')
MAC = re.compile(r'(?i)(?<![0-9a-f:-])(?:[0-9a-f]{2}[:-]){5}[0-9a-f]{2}(?![0-9a-f])')
SIX = re.compile(r'[0-9A-Fa-f:]*:[0-9A-Fa-f:.]*(?:%\w+)?')
KEYS = (re.compile(r'(?i)\b(?:bearer|basic)\s+[^\s,;]+'),
        re.compile(r'(?i)\b(?:api[ _-]?key|key|token|secret|password|passwd|cookie|authorization|session|pin|code)\b(?:\W{1,3}(?:is|was)?\W{0,3})(?=[\w+/=.-]*\d)(?![1-5]\d\d\b)[\w+/=.-]{4,}'),
        re.compile(r'(?i)\b(?:password|passwd|secret|token|cookie)\s*[=:]\s*\S+'),
        re.compile(r'(?<![\w-])(?=[\w-]*\d)(?=[\w-]*[A-Za-z])[\w-]{20,}'), re.compile(r'(?<![\w+/])[A-Za-z0-9+/]{28,}={0,2}'), re.compile(r'(?i)(?<![0-9a-z])(?=[a-f]*\d)(?=\d*[a-f])[0-9a-f]{12,}(?![0-9a-z])'),
        re.compile(r'(?<!\w)\w{6,}\.\w{6,}\.[\w-]{6,}'), re.compile(r'(?<!\d)\d{10,}(?!\d)'))
MEDIA = re.compile(r'(?i)\.(?:mkv|mp4|avi|mov|m4v|wmv|m2ts|ts|webm|mpe?g|strm|srt|ass|sub|vtt|nfo|torrent|m3u8?|iso|flac|mp3|m4a|jpe?g|png|webp)(?!\w)|(?<![a-z0-9])s\d{1,2}[ ._]?e\d{1,3}(?!\d)|(?<!\d)(?:2160|1080|720|480)[pi](?![a-z])|\bblu-?ray\b|\bweb-?(?:dl|rip)\b|\bx26[45]\b')
PATH = re.compile(r'(?:(?<!\w)[A-Za-z]:|~|(?<![\w.<>/-]))[/\\][^\s/\\]+[/\\]|[\w.-]+[/\\][\w. -]+[/\\][\w.-]+|(?<!\w)(?i:file|special):')
TMDB = re.compile(r'(?i)\btt\d{6,}\b|\b(?:tmdb|imdb|tvdb|trakt|simkl)[ _-]?(?:id)?\W{0,3}\d+')
CANNOT = (MEDIA, PATH, TMDB)      # where one of these begins is known, not where the name round it ends: the line goes


def _homes(text):
    """Where IPv4 and IPv6 addresses stand: [(start, end)]."""
    out = [m.span() for m in V4.finditer(text) if all(int(n) < 256 for n in m.groups())] + [m.span() for m in MAC.finditer(text)]
    for run in SIX.finditer(text):
        a, b = run.span()
        if text[a:b].count(':') < 2 or ('::' in run[0] and text[b:b + 1].isalpha() and not run[0].count(':') > 2):      # CCurlFile::Open is no address
            continue
        for start in range(a, b):
            value = text[start:b].split('%')[0].rstrip('.')
            while value and not value.endswith('::') and value.endswith(':'):
                value = value[:-1]
            try:
                ipaddress.IPv6Address(value)
            except ValueError:
                continue
            if value != '::':
                out.append((start, b))
            break
    return out


def _plain(text):
    """The text as a person reads it: signs that cannot be seen go, wide letters become common ones."""
    return ''.join(' ' if unicodedata.category(c) in ('Cc', 'Zl', 'Zp') else c for c in unicodedata.normalize('NFKC', text) if unicodedata.category(c) != 'Cf')


def risky(text):
    """Whether one of the kinds stands in it (without the titles)."""
    return bool(any(p.search(text) for p in (LINK, MAIL, HOST) + KEYS + CANNOT) or _homes(text))


# ---- the titles this phone knows -------------------------------------------------------------------------------------------------------------------------------------------
TOKEN = re.compile(r'%[0-9A-Fa-f]{2}|[^\W_]+(?:[\'\u2019][^\W_]+)*')
OURS = {('kodi',), ('kodi', 'reimagined')}


def _fold(word):
    return ''.join(c for c in unicodedata.normalize('NFKD', word.replace('\u2019', '').replace("'", '')) if not unicodedata.combining(c)).casefold()


def _tokens(text):
    return [(_fold(m[0]), m.start(), m.end(), m[0]) for m in TOKEN.finditer(text) if m[0][0] != '%']


class Titles:
    """Finds the titles in a text, however they are written there: 'The Long Road', the.long.road, the%20long%20road, TheLongRoad."""

    def __init__(self, titles=()):
        self.first, self.joined = {}, set()
        for title in titles:
            words = tuple(w for w, _, _, _ in _tokens(str(title or '')))
            if not words or words in OURS or (len(words) == 1 and (len(words[0]) < 2 or words[0].isdigit() and len(words[0]) < 3)):
                continue
            self.first.setdefault(words[0], set()).add(words)
            if len(words) > 1 and len(''.join(words)) >= 8:
                self.joined.add(''.join(words))

    def spans(self, text):
        out, words, n = [], _tokens(text), 0
        while n < len(words):
            fits = [w for w in self.first.get(words[n][0], ()) if tuple(x[0] for x in words[n:n + len(w)]) == w
                    and (len(w) > 1 or not words[n][3].islower())]      # a title of one word ("Open") is told from the common word by its capital
            if fits:
                long = max(map(len, fits))
                out.append((words[n][1], words[n + long - 1][2]))
                n += long
            else:
                if words[n][0] in self.joined:
                    out.append(words[n][1:3])
                n += 1
        return out


# ---- the finished text -------------------------------------------------------------------------------------------------------------------------------------------------------
def _without(text, titles):
    """One line with everything taken out that can be: (text with marks, True) or ('', False) when it has to go."""
    text = ''.join(p if n % 2 else _plain(p) for n, p in enumerate(re.split('(%s[a-z]+%s)' % (OPEN, SHUT), text)))
    if any(p.search(MARK.sub(' ', text)) for p in CANNOT):
        return '', False
    for kind, pattern in ((ADDRESS, LINK), (ADDRESS, MAIL)):
        text = pattern.sub(mark(kind), text)
    for kind, find in ((ADDRESS, _homes), (TITLE, titles.spans)):
        text = _cut(text, find, kind)
    text = HOST.sub(mark(ADDRESS), text)
    for pattern in KEYS:
        text = pattern.sub(mark(KEY), text)
    return text, True


def _cut(text, find, kind):
    out = []
    for n, piece in enumerate(re.split('(%s[a-z]+%s)' % (OPEN, SHUT), text)):
        if not n % 2:
            for a, b in sorted(find(piece), reverse=True):
                piece = piece[:a] + mark(kind) + piece[b:]
        out.append(piece)
    return ''.join(out)


def bare(text):
    """The line as it stands in the file: nothing where something was taken out."""
    return re.sub(r'(?<=\S) {2,}', ' ', MARK.sub('', text)).rstrip()


def faults(text, titles):
    """The kinds of private data still in a text, also when it is written in code (%2E, %40)."""
    out = set()
    for seen in {text, _plain(text), unquote(text), unquote(unquote(text))}:
        for name, pattern in (('link', LINK), ('mail', MAIL), ('address', HOST), ('file', MEDIA), ('file', PATH), ('title', TMDB)):
            if pattern.search(seen):
                out.add(name)
        if any(p.search(seen) for p in KEYS):
            out.add('key')
        if _homes(seen):
            out.add('address')
        if titles.spans(seen):
            out.add('title')
    return sorted(out)


def finish(lines, titles):
    """The last look at the finished lines -> (lines with marks, how many were left out). Each is judged as it will stand in the file, and with the line before it."""
    out, left = [], 0
    for line in lines:
        text, fine = _without(line, titles)
        if not fine or faults(bare(text), titles):
            left += 1
        elif bare(text).strip():
            out.append(text)
    return out, left
