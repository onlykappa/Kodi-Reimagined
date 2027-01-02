"""The start page names every skin setting of the package before any script can ask for one.

Kodi makes an unknown skin setting the moment somebody asks for it, on the asking thread and without a lock, and starts its save timer then. When a script did that while the
app itself set another one, both stopped the same timer and Kodi closed (12 of 171 first starts, 2027-01-01). Startup.xml is read and run on Kodi's own thread before any
service starts. What it names is made there, off or empty as always; a setting that is there already keeps its value.

The list is made with the package (scripts/skin_setting_names.py) and lies beside this file. A package without one has the start page it always had."""
import json
from pathlib import Path
import re

FILE = 'setting_names.json'         # {"bools": [...], "texts": [...]}
AT_ONCE = 40                        # names in one line
OLD = re.compile(r'<onload condition="false \+ \[[^"]*\]">noop</onload>')


def load(folder=None):
    try:
        names = json.loads((Path(folder or Path(__file__).parent) / FILE).read_text(encoding='utf-8'))
        return names if names['bools'] + names['texts'] else None
    except (OSError, ValueError, KeyError, TypeError):
        return None


def lines(names):
    """Start lines that never do anything ("false and ..."): Kodi takes a whole condition apart before it asks whether it is true."""
    asked = ['Skin.HasSetting(%s)' % name for name in names['bools']] + ['Skin.String(%s)' % name for name in names['texts']]
    return ''.join('<onload condition="false + [%s]">noop</onload>' % ' | '.join(asked[at:at + AT_ONCE]) for at in range(0, len(asked), AT_ONCE))


def put(page, names):
    """The start page with these names in front of everything else it does."""
    if not names:
        return page
    page = OLD.sub('', page)
    opening = re.search(r'<window(?: [^>]*)?>', page)
    if not opening:
        raise ValueError('The start page has a new form')
    return page[:opening.end()] + lines(names) + page[opening.end():]
