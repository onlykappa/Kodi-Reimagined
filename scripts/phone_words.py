"""The phone add-on's language files: the app's own words (the Windows add-on's six strings.po, reimagined_words.py) plus the few labels of the phone's own
settings.xml. Where both use one number, the phone's label keeps it (settings.xml names it) and the Windows entry moves to a free number: words are found by
their English, so the number does not matter to them.

It matters to the pages: after an update Kodi goes on showing the pages it has read, with the old numbers in them, next to the new list, until the app starts again (Sir's iPhone,
build 1388, 2026-12-31: "Where downloads go" read "Kodi can scan its own files and folders"). So a number keeps its meaning for good: a row of phone_strings.json keeps its
place, a new row goes to the END, none is taken out, and phone_numbers.json holds what every number means. After adding rows: python scripts/phone_words.py"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WINDOWS = ROOT / 'migration/windows/service.kodi.windows.bootstrap/resources/language'
PHONE = ROOT / 'migration/bundled-bootstrap/resources/language/resource.language.en_gb/strings.po'
MOVED = 7000        # added to a Windows number the phone already uses
# [en, es, fr, de, it, pt(, ctx)]: words only the phone has, and shorter translations for its narrow spots
EXTRA = Path(__file__).with_name('phone_strings.json')
EXTRA_ID = 60000
NUMBERS = Path(__file__).with_name('phone_numbers.json')        # [number, English, ctx] as in build 1388, the first that went to people by these numbers, and every new one since
COLUMNS = ('en_gb', 'es_es', 'fr_fr', 'de_de', 'it_it', 'pt_pt')

_ENTRY = re.compile(r'(?:^#\. [^\n]*\n)*^msgctxt "#(\d+)"\nmsgid ("(?:[^"\\]|\\.)*")\nmsgstr ("(?:[^"\\]|\\.)*")\n?', re.M)


def merged(code):
    """The strings.po text of one language for the phone."""
    text = _shorter(code, (WINDOWS / code / 'strings.po').read_text(encoding='utf-8'))
    own = [(int(n), english) for n, english, _ in _ENTRY.findall(PHONE.read_text(encoding='utf-8'))]
    taken = {n for n, _ in own}
    local = {english: translated for _, english, translated in _ENTRY.findall(text) if translated != '""'}
    text = _ENTRY.sub(lambda m: m.group(0) if int(m.group(1)) not in taken else m.group(0).replace('"#%s"' % m.group(1), '"#%d"' % (int(m.group(1)) + MOVED), 1), text)
    rows = ''.join('\nmsgctxt "#%d"\nmsgid %s\nmsgstr %s\n' % (n, english, '""' if code.endswith('en_gb') else local.get(english, '""')) for n, english in own)
    return text.rstrip('\n') + '\n' + rows + _extra(code, text + rows)


def _rows():
    return [(row, row[6] if len(row) > 6 else '') for row in json.loads(EXTRA.read_text(encoding='utf-8'))]


def _shorter(code, text):
    """The phone's narrow rows and buttons: its own translation replaces the Windows one for the words listed in phone_strings.json."""
    column = COLUMNS.index(code.rsplit('.', 1)[-1])
    if not column:
        return text
    own = {(row[0], ctx): row[column] for row, ctx in _rows()}

    def swap(m):
        key = (json.loads(m.group(2)), _context(m.group(0)))
        if key not in own:
            return m.group(0)
        start, end = m.start(3) - m.start(0), m.end(3) - m.start(0)
        return m.group(0)[:start] + _quote(own[key]) + m.group(0)[end:]
    return _ENTRY.sub(swap, text)


def _extra(code, have):
    """The phone-only words of one language. One the Windows list has is left to it, unless a build already went out with its number: a page may still ask for that.
    An empty row is a place without a word (migration/android/words.py)."""
    given = {number: (english, ctx) for number, english, ctx in json.loads(NUMBERS.read_text(encoding='utf-8'))}
    known = {(json.loads(m.group(2)), _context(m.group(0))) for m in _ENTRY.finditer(have)}
    column = COLUMNS.index(code.rsplit('.', 1)[-1])
    out = ''
    for number, (row, ctx) in enumerate(_rows(), EXTRA_ID):
        if row[0] and ((row[0], ctx) not in known or given.get(number) == (row[0], ctx)):
            out += '\n%smsgctxt "#%d"\nmsgid %s\nmsgstr %s\n' % ('#. ctx %s\n' % ctx if ctx else '', number, _quote(row[0]), _quote(row[column] if column else ''))
    return out


def _quote(text):
    return '"%s"' % text.replace('\\', '\\\\').replace('"', '\\"').replace('\n', '\\n')


def _context(entry):
    found = re.search(r'^#\. ctx ([^\n]*)$', entry, re.M)
    return found.group(1) if found else ''


def install(addon):
    """Write them into the phone add-on at `addon`. A missing language stops the build: without the English list the pages would quietly stay untranslated."""
    lost = [code for code in COLUMNS if not (WINDOWS / ('resource.language.' + code) / 'strings.po').is_file()]
    if lost:
        raise FileNotFoundError('The phone\'s words are missing: ' + ', '.join(lost))
    for folder in sorted(WINDOWS.iterdir()):
        target = Path(addon) / 'resources/language' / folder.name / 'strings.po'
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(merged(folder.name), encoding='utf-8', newline='\n')


def numbers():
    """{number: (English, ctx)} that belong to the phone: its settings labels, the Windows words these moved, and the rows of phone_strings.json that have one."""
    found = {int(m.group(1)): (json.loads(m.group(2)), _context(m.group(0))) for m in _ENTRY.finditer(merged('resource.language.en_gb'))}
    own = {int(n) for n, _, _ in _ENTRY.findall(PHONE.read_text(encoding='utf-8'))}
    return {n: word for n, word in sorted(found.items()) if n in own or n - MOVED in own or n >= EXTRA_ID}


def keep():
    """Write the new numbers into phone_numbers.json. A number that is there already is never changed here."""
    rows = json.loads(NUMBERS.read_text(encoding='utf-8'))
    have = {row[0] for row in rows}
    new = [[n, *word] for n, word in numbers().items() if n not in have]
    NUMBERS.write_text('[\n' + ',\n'.join(json.dumps(row, ensure_ascii=False) for row in sorted(rows + new)) + '\n]\n', encoding='utf-8', newline='\n')
    return new


if __name__ == '__main__':
    print('%d new numbers' % len(keep()))
