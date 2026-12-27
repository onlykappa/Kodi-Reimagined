"""Append words to the six language files (Version 1.3). Input: a JSON file of [English, Spanish, French, German, Italian, Portuguese] rows,
with an optional seventh item, the context. Rows already in the list are left alone.

    python scripts/words_add.py rows.json
"""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'migration/windows/ui'))
import reimagined_wordsui as wordsui
import reimagined_words as words

FIRST_ID = 30000


def quote(text):
    return '"%s"' % text.replace('\\', '\\\\').replace('"', '\\"').replace('\n', '\\n')


def add(rows):
    source = wordsui.LANGUAGE_DIR / words.ENGLISH / 'strings.po'
    known = words.index(source)
    number = max(list(known.values()) + [FIRST_ID - 1])
    new = []
    for row in rows:
        key = (row[0], row[6] if len(row) > 6 else '')
        if key not in known:
            number += 1
            known[key] = number
            new.append((number, key[1], row[:6]))
    for column, code in enumerate(words.NATIVE):
        path = wordsui.LANGUAGE_DIR / code / 'strings.po'
        text = path.read_text(encoding='utf-8')
        for ident, ctx, row in new:
            text = text.rstrip('\n') + '\n\n%smsgctxt "#%d"\nmsgid %s\nmsgstr %s\n' % (
                '#. ctx %s\n' % ctx if ctx else '', ident, quote(row[0]), quote('' if code == words.ENGLISH else row[column]))
        path.write_text(text, encoding='utf-8', newline='\n')
    return len(new)


if __name__ == '__main__':
    print('added', add(json.loads(Path(sys.argv[1]).read_text(encoding='utf-8'))))
