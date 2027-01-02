"""Words in the generated pages (Version 1.3): X('Get started') is '$ADDON[service.kodi.windows.bootstrap 30002]', which Kodi turns into the
chosen language each time it loads the page, so a language change needs no regeneration. A word missing from the English file stops the build."""
from html import unescape
from pathlib import Path
import re
import sys
sys.path.append(str(Path(__file__).resolve().parents[3] / 'scripts'))
import shared_files

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(shared_files.LIB))
import reimagined_words as words

ADDON = 'service.kodi.windows.bootstrap'      # these pages are Windows' own, wherever they are made (words.ADDON is the phone's on GitHub's Linux)
LANGUAGE_DIR = HERE.parent / ADDON / 'resources/language'
_ids = None


def X(english, ctx=''):
    global _ids
    if _ids is None:
        _ids = words.index(LANGUAGE_DIR / 'resource.language.en_gb/strings.po')
    return '$ADDON[%s %d]' % (ADDON, _ids[(english, ctx)])


def maybe(english, ctx=''):
    """A word that may not be ours (a row or tile name a person can change): translated when it is in the list, else as it is."""
    try:
        return X(english, ctx)
    except KeyError:
        return english


def widest(english, size, bold=True):
    """The width of this word in its longest language, for a box drawn at a fixed width."""
    import notifications_skin
    number = int(X(english).rsplit(' ', 1)[1][:-1])
    return int(max(notifications_skin.text_width({n: text or source for n, _, source, text in words.entries(LANGUAGE_DIR / code / 'strings.po')}[number], size, bold)
                   for code in words.NATIVE)) + 1


# A label that is nothing but words, with the style tags and spaces around it kept.
_LABEL = re.compile(r'(<(label|label2|hinttext|altlabel|value)(?:\s[^>]*)?>)((?:\[[A-Za-z][^\]<]*\])*\s*)([^<\[\]$]+?)(\s*(?:\[/[^\]<]*\])*)(</\2>)')


# A label that mixes words with something Kodi fills in ("Ends at $INFO[..]", "11 add-ons update with .."): the parts Kodi fills in and the style tags stay, and the words
# between them are looked up with ctx 'piece'. All of them or none: a label with one word missing stays English as a whole.
_MIXED = re.compile(r'(<(label|label2|hinttext|altlabel|value)(?:\s[^>]*)?>)([^<]+)(</\2>)')
_TOKEN = re.compile(r'(\$[A-Z]+\[(?:[^\[\]]|\[[^\[\]]*\])*\]|\[/?[A-Za-z][^\[\]]*\])')
_EDGES = re.compile(r'^([\s\u00b7\u2022()]*)(.*?)([\s\u00b7\u2022()]*)$', re.S)


def _pieces(label, known):
    """The label with its words replaced, or None when it has no words or one of them is not listed."""
    out, found = [], False
    for n, part in enumerate(_TOKEN.split(label)):
        before, word, after = _EDGES.match(part).groups()
        if n % 2 or not re.search(r'[^\W\d_]', word):
            out.append(part)
            continue
        number = known.get(unescape(word))
        if number is None:
            count = re.match(r'\d+\s+', word)
            number = known.get(unescape(word[count.end():])) if count else None
            if number is None:
                return None
            before += count[0]
        found = True
        out.append('%s$ADDON[%s %d]%s' % (before, ADDON, number, after))
    return ''.join(out) if found else None


def translate_page(xml):
    """One finished page: every label, hint and variable value that is exactly a word in the list reads from the list. A word that a condition compares a label with
    stays English, so the condition still holds. Labels that mix words with a value go through _pieces."""
    X('Back')
    known = {english: number for (english, ctx), number in _ids.items() if not ctx}
    compared = set(re.findall(r'Label(?:\(\d+\))?(?:\.index\(\d+\))?,([^)\n<]+)\)', xml))

    def swap(match):
        word = unescape(match[4])
        if word not in known or word in compared:
            return match[0]
        return match[1] + match[3] + '$ADDON[%s %d]' % (ADDON, known[word]) + match[5] + match[6]
    pieces = {english: number for (english, ctx), number in _ids.items() if ctx == 'piece'}

    def mixed(match):
        if '$' not in match[3] and not re.search(r'\d', match[3]):
            return match[0]
        return match[1] + (_pieces(match[3], pieces) or match[3]) + match[4]
    return _MIXED.sub(mixed, _LABEL.sub(swap, xml))


def translate_skin(skin):
    """The last step of building the Windows pages: translate_page over every page of the skin copy. It answers with the names of the pages it changed."""
    changed = []
    for path in sorted((Path(skin) / '1080i').glob('*.xml')):
        xml = path.read_bytes().decode('utf-8', 'surrogateescape')
        new = translate_page(xml)
        if new != xml:
            path.write_bytes(new.encode('utf-8', 'surrogateescape'))
            changed.append(path.name)
    return changed


def english(xml):
    """The page as it reads in English (tests and pictures): every $ADDON of ours replaced by its English words, XML-escaped."""
    from xml.sax.saxutils import escape
    by_id = {number: text for number, _, text, _ in words.entries(LANGUAGE_DIR / 'resource.language.en_gb/strings.po')}
    return re.sub(r'\$ADDON\[%s (\d+)\]' % re.escape(ADDON), lambda m: escape(by_id[int(m[1])]), xml)


def read_in_english(module, *names):
    """For tests of a moved page: these functions of the generator then answer with the English words (test_words.py reads every language)."""
    for name in names:
        setattr(module, name, lambda *args, f=getattr(module, name), **kwargs: english(f(*args, **kwargs)))
