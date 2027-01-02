"""The phone's pages in the chosen language: every label that is exactly a word of the app's list becomes $ADDON[service.kodi.ios.bootstrap n], which Kodi
reads in its own language each time it loads the page. The same rules as the Windows build (migration/windows/ui/reimagined_wordsui.translate_page)."""
from html import unescape
import os
import re

import reimagined_words as words

ADDON = 'service.kodi.ios.bootstrap'
LIST = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'language', words.ENGLISH, 'strings.po')
# A label that is nothing but words, with the style tags and spaces around it kept.
_LABEL = re.compile(r'(<(label|label2|hinttext|altlabel|value)(?:\s[^>]*)?>)((?:\[[A-Za-z][^\]<]*\])*\s*)([^<\[\]$]+?)(\s*(?:\[/[^\]<]*\])*)(</\2>)')
# A label that mixes words with something Kodi fills in: the words between are looked up with ctx 'piece', all of them or none.
_MIXED = re.compile(r'(<(label|label2|hinttext|altlabel|value)(?:\s[^>]*)?>)([^<]+)(</\2>)')
_TOKEN = re.compile(r'(\$[A-Z]+\[(?:[^\[\]]|\[[^\[\]]*\])*\]|\[/?[A-Za-z][^\[\]]*\])')
_EDGES = re.compile(r'^([\s\u00b7\u2022()]*)(.*?)([\s\u00b7\u2022()]*)$', re.S)


def numbers(path=LIST):
    """{(English, ctx): number} of the add-on's English list, or {} when it is not the app's full list (the source tree keeps only the phone's own labels:
    the build adds the Windows add-on's words, scripts/phone_words.py)."""
    try:
        found = words.index(path)
    except OSError:
        return {}
    return found if ('Back', '') in found else {}


def _pieces(label, known):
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


def translate(xml, ids):
    """One page. A word that a condition compares a label with stays English, so the condition still holds."""
    known = {english: number for (english, ctx), number in ids.items() if not ctx}
    pieces = {english: number for (english, ctx), number in ids.items() if ctx == 'piece'}
    compared = set(re.findall(r'Label(?:\(\d+\))?(?:\.index\(\d+\))?,([^)\n<]+)\)', xml))

    def swap(match):
        word = unescape(match[4])
        if word not in known or word in compared:
            return match[0]
        return match[1] + match[3] + '$ADDON[%s %d]' % (ADDON, known[word]) + match[5] + match[6]

    def mixed(match):
        if '$' not in match[3] and not re.search(r'\d', match[3]):
            return match[0]
        return match[1] + (_pieces(match[3], pieces) or match[3]) + match[4]
    return _MIXED.sub(mixed, _LABEL.sub(swap, xml))


def pages(files, ids=None):
    """{relative path: bytes} of the portrait build with every .xml page translated."""
    ids = numbers() if ids is None else ids
    if not ids:
        return files
    return {name: translate(data.decode('utf-8', 'surrogateescape'), ids).encode('utf-8', 'surrogateescape') if name.endswith('.xml') else data
            for name, data in files.items()}
