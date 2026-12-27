"""The app's own words in the chosen language (Version 1.3). Python 3.8 compatible.

One list: the English text in the code is the key. The files are Kodi's own language files in the Windows add-on
(service.kodi.windows.bootstrap/resources/language/resource.language.*/strings.po), so Kodi picks the language and fills a missing
entry from English. Pages take their words from the same files with $ADDON (migration/windows/ui/wordsui.py).

t('Set up Kodi') answers in the chosen language on Windows. Anywhere else, and whenever anything is missing, it answers with the English
it was given: the phone never changes. `ctx` tells apart two meanings of the same English words.
Never compare a translated word in code; compare the English or an id before translating.
"""
import json
import os
import re

ADDON = 'service.kodi.windows.bootstrap'
SOURCE = 'resources/language/resource.language.en_gb/strings.po'
ENGLISH = 'resource.language.en_gb'
# the six languages, each by its own name (never translated)
NATIVE = {ENGLISH: 'English', 'resource.language.es_es': 'Español', 'resource.language.fr_fr': 'Français',
          'resource.language.de_de': 'Deutsch', 'resource.language.it_it': 'Italiano', 'resource.language.pt_pt': 'Português'}

_ENTRY = re.compile(r'(?:^#\. ctx (?P<ctx>[^\n]*)\n)?^msgctxt "#(?P<id>\d+)"\nmsgid (?P<msgid>"(?:[^"\\]|\\.)*")\nmsgstr (?P<msgstr>"(?:[^"\\]|\\.)*")', re.M)
_ids = None


def unquote(text):
    return re.sub(r'\\(.)', lambda m: {'n': '\n', 't': '\t'}.get(m.group(1), m.group(1)), text[1:-1])


def entries(path):
    """[(id, ctx, English, translation)] of one strings.po."""
    with open(path, encoding='utf-8') as handle:
        data = handle.read()
    return [(int(m['id']), m['ctx'] or '', unquote(m['msgid']), unquote(m['msgstr'])) for m in _ENTRY.finditer(data)]


def index(path):
    """{(English, ctx): id} of the English file."""
    return {(english, ctx): number for number, ctx, english, _ in entries(path)}


def _lookup(english, ctx):
    global _ids
    import xbmcaddon
    addon = xbmcaddon.Addon(ADDON)
    if _ids is None:
        _ids = index(os.path.join(addon.getAddonInfo('path'), SOURCE))
    number = _ids.get((english, ctx))
    return addon.getLocalizedString(number) if number is not None else ''


def t(english, ctx=''):
    if os.name != 'nt':
        return english
    try:
        return _lookup(english, ctx) or english
    except Exception:       # no Kodi (tests, build host), or the add-on is not there: English
        return english


_FILL = re.compile(r'%%|%[0-9.]*[dsf]')
_phrases = None          # [(longest fixed part, pattern, English)] of the list's sentences with something filled in, the longest first
_seen = {}               # line -> (English, what was filled in) or None: the same lines come back every second on a page that counts


def _made_phrases():
    """How each English sentence with a number or a name in it looks once filled in ('%d min left' is '[0-9]+ min left'). One with a name needs twelve letters of its
    own (eight with a mark no title has there, or in capitals: 'EPISODES %s'), one with only numbers two. That keeps names inside a line safe; it cannot tell the film '28 Days' from '28 days', so a title is never given to say()."""
    global _phrases
    if _phrases is None:
        out = []
        for source in {english for (english, ctx) in _ids if not ctx}:
            kinds = [k for k in _FILL.findall(source) if k != '%%']
            own = _FILL.sub('', source)
            letters = len(re.sub(r'[\W\d_]', '', own))
            marked = own.isupper() or re.search('[(:\u00b7]', own)
            if kinds and letters >= ((8 if marked else 12) if any(k.endswith('s') for k in kinds) else 2):
                parts = iter(_FILL.findall(source))
                shape = ''.join(re.escape(piece) + {'%': '%', 's': '(.+?)', 'd': '(-?[0-9]+)', 'f': '(-?[0-9.]+)', '': ''}[next(parts, '')[-1:]] for piece in _FILL.split(source))
                out.append((letters, max(_FILL.split(source), key=len), re.compile(shape, re.S), source))
        _phrases = [found[1:] for found in sorted(out, key=lambda p: (-p[0], p[3]))]
    return _phrases


def _sentence(text):
    """(English, what was filled in) when `text` is one of the list's sentences, else None. Looking for the fixed part first keeps this quick."""
    if text not in _seen:
        if len(_seen) > 2000:
            _seen.clear()
        _seen[text] = next(((source, found.groups()) for fixed, shape, source in _made_phrases() if fixed in text for found in [shape.fullmatch(text)] if found), None)
    return _seen[text]


def _say(text):
    local = _lookup(text, '')
    if local or (text, '') in _ids:
        return local or text
    found = _sentence(text)
    if not found:
        return text
    args = iter(found[1])
    return _FILL.sub(lambda m: '%' if m[0] == '%%' else next(args, ''), t(found[0]))


def say(text):
    """A finished English line the app keeps or passes on ('Reading from Google Drive \u00b7 about 5 min left'), in the chosen language. For lines that code reads or saves in
    English: they stay English there and are translated here, where they are shown. Never for a film, show or add-on name by itself. A part that is not in the list (a name, another add-on's words) stays as it is."""
    if os.name != 'nt' or not text:
        return text
    try:
        text = str(text)
        whole = _say(text)
        if whole != text or '\u00b7' not in text:
            return whole
        return ''.join(part if n % 2 else _say(part) for n, part in enumerate(re.split(r'(\s*\u00b7\s*)', text)))
    except Exception:
        return text


def day_month(when, form='%d %s'):
    """'14 Mar' of a time.struct_time or a date, with the month's short name in the chosen language. `form`: '%02d %s' for '04 Mar'."""
    day, month = (when.tm_mday, when.tm_mon) if hasattr(when, 'tm_mon') else (when.day, when.month)
    return form % (day, t(('Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec')[month - 1], 'month'))


def thousands(number):
    """1,615 as the chosen language writes it: 1.615 in German, 1 615 in French; unchanged in English."""
    return '{:,}'.format(number).replace(',', t(',', 'thousands'))


_ARG = re.compile(r'%[0-9.]*[ds]')


_cache = (None, [])      # (the language's Kodi name, its pairs): read once, not for every notice
_rules = (None, [])      # (the pairs they were made from, the rules)


def _pairs():
    """[(translated, English)] of the language in use, or [] (English, iPhone, no Kodi)."""
    global _cache
    if os.name != 'nt':
        return []
    try:
        import xbmc
        import xbmcaddon
        language = xbmc.getInfoLabel('System.Language')
        if _cache[0] != language:
            addon = xbmcaddon.Addon(ADDON)
            known = index(os.path.join(addon.getAddonInfo('path'), SOURCE))
            out = [(addon.getLocalizedString(number), english) for (english, _ctx), number in known.items()]
            _cache = (language, [(local, english) for local, english in out if local and local != english])
        return _cache[1]
    except Exception:
        return []


def _made(pairs):
    """[(translated, English, longest fixed part, pattern or None)], longest first."""
    global _rules
    if _rules[0] is not pairs:
        out = []
        for local, source in sorted(pairs, key=lambda p: -len(_ARG.sub('', p[0]))):
            pieces, kinds, pattern = _ARG.split(local), _ARG.findall(local), None
            if len(''.join(pieces).strip()) >= 8:      # shorter is too easy to find inside a longer line by chance
                pattern = re.escape(pieces[0])
                for n, kind in enumerate(kinds):
                    last = n == len(kinds) - 1 and not pieces[n + 1]
                    pattern += ('([0-9]+)' if kind.endswith('d') else '(.+)' if last else '(.+?)') + re.escape(pieces[n + 1])
                pattern = re.compile(pattern)
            out.append((local, source, max(pieces, key=len), pattern))
        _rules = (pairs, out)
    return _rules[1]


def english(text):
    """A message the app wrote in the chosen language, back in English, so code that reads its words (which notice is this?) still knows it.
    Parts it does not recognise (names, another add-on's words) stay as they are."""
    text = str(text or '')
    pairs = _pairs() if text else []
    for local, source, fixed, pattern in _made(pairs) if pairs else []:
        if text == local:
            return source
        if pattern is None or fixed not in text:
            continue

        def back(match, source=source):
            args = iter(match.groups())
            return _ARG.sub(lambda m: next(args, m.group(0)), source)
        text = pattern.sub(back, text)
    return text


def current(xbmc):
    """The language in use (its add-on id), English when Kodi does not say."""
    try:
        reply = xbmc.executeJSONRPC('{"jsonrpc":"2.0","id":1,"method":"Settings.GetSettingValue","params":{"setting":"locale.language"}}')
        return json.loads(reply)['result']['value'] or ENGLISH
    except Exception:
        return ENGLISH


# --- film and show details (Version 1.3) ------------------------------------------------------------------------------
TMDB_CODES = {'resource.language.es_es': 'es-ES', 'resource.language.fr_fr': 'fr-FR', 'resource.language.de_de': 'de-DE',
              'resource.language.it_it': 'it-IT', 'resource.language.pt_pt': 'pt-PT'}
_code = (None, '')       # (the language's Kodi name, its TMDb code)


def tmdb_language():
    """'es-ES' for TMDb in the chosen language; '' for English, the iPhone or no Kodi: the request is then what it always was."""
    global _code
    if os.name != 'nt':
        return ''
    try:
        import xbmc
        name = xbmc.getInfoLabel('System.Language')
        if _code[0] != name:
            _code = (name, TMDB_CODES.get(current(xbmc), ''))
        return _code[1]
    except Exception:
        return ''


def _fill(data, english):
    """Put the English text wherever the chosen language has none. Lists of episodes and results are matched by number or id."""
    for key in ('overview', 'name', 'title', 'tagline'):
        if not data.get(key) and english.get(key):
            data[key] = english[key]
    for key, ident in (('episodes', 'episode_number'), ('results', 'id'), ('movie_results', 'id'), ('tv_results', 'id')):
        other = {row.get(ident): row for row in english.get(key) or []}
        for row in data.get(key) or []:
            if row.get(ident) in other:
                _fill(row, other[row.get(ident)])


def _lacking(data):
    rows = [row for key in ('episodes', 'results', 'movie_results', 'tv_results') for row in data.get(key) or []]
    return any('overview' in row and not row['overview'] for row in rows + [data])


def tmdb(get, url):
    """TMDb's answer for `url` (get(url) returns the text) in the chosen language, English where a text is missing."""
    code = tmdb_language()
    if not code:
        return json.loads(get(url))
    data = json.loads(get('%s&language=%s' % (url, code)))
    if _lacking(data):
        try:
            _fill(data, json.loads(get(url)))
        except Exception:       # the chosen language's answer is still good
            pass
    return data


def language_line(xbmc):
    """'Language: English', in the language in use."""
    ident = current(xbmc)
    return t('Language: %s') % NATIVE.get(ident, ident.rsplit('.', 1)[-1])
