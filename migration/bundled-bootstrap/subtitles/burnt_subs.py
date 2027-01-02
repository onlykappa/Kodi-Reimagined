"""Releases with subtitles burned into the picture (owner log d4104513: a 4K "Alvin and the Chipmunks" with Chinese subtitles in the video, only avoidable by changing quality).
Burned subtitles cannot be turned off, so such a release is only used when nothing else is left. Judged from the release name; a name that says nothing is trusted."""
import re

MARK = re.compile(
    r'(?<![a-z0-9])(?:hc|hardsubs?|hardsubbed|hard[ ._-]?coded|hard[ ._-]?subs?|korsub|chs|cht|chs[ ._-]?eng|chi[ ._-]?eng|big5|gb[ ._-]?(?:big5|jpn?)|(?<=[\[(])gb(?=[\])])'
    r'|(?:chinese|korean|japanese|thai|vietnamese|arabic|russian|indonesian)[ ._-]?(?:sub|subs|subbed|subtitles?)'
    r'|(?:sub|subs)[ ._-]?(?:chinese|korean|japanese)|chinese[ ._-]?(?:and|\+|&)[ ._-]?english)(?![a-z0-9])', re.I)
CJK = re.compile(u'[一-鿿぀-ヿ가-힯]')


def burnt(name):
    text = str(name or '')
    return bool(MARK.search(text) or CJK.search(text))


def without(items, log=None):
    """The rows without burned subtitles; every row when they all have them (better than nothing)."""
    rows = list(items)
    clean = [i for i in rows if not burnt(i.get('name'))]
    if clean and len(clean) < len(rows) and log:
        try:
            log('skipped %d source(s) with subtitles burned into the picture' % (len(rows) - len(clean)))
        except Exception:
            pass
    return clean or rows
