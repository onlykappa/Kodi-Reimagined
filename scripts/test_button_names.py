"""A name survives the way from a page's button to our script. Kodi 21.3 (utils/ExecString.cpp, SplitParams) drops the value of title="Big Buck Bunny": what arrives is `title=`.
"title=Big Buck Bunny", the quotes round the whole parameter, arrives whole, and that is what $ESCINFO[ListItem.Title,title=] writes (Android 11, 2026-12-31: Download ended as "unsupported")."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import re
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

import shared_files

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'migration/windows/ui'), str(shared_files.LIB)]
import show            # noqa: E402
import test_portrait   # noqa: E402  the skin its tests build the phone's pages in
import title           # noqa: E402

NAME = 'Tom, Dick & "Harry" (Part 1] \\ two'
ADDRESS = 'plugin://x/?info=play&name=A, "B" (C)'
LABEL = re.compile(r'\$(ESC)?(?:INFO|VAR)\[((?:[^\[\]]|\[[^\[\]]*\])*)\]')
# A line for the log only (open_timing.TAP): a title with a comma shortens it, nothing is stored from it.
LOG_ONLY = 'SetProperty(KodiIOS.EpisodeTap,'


def kodi_split(text):
    """Kodi's own rule, step by step."""
    out, word, quoted, was_escaped, depth, blank = [], '', False, False, 0, 0

    def finished(word):
        word = word[:blank] if blank else word
        if len(word) > 1 and word[0] == word[-1] == '"':
            return word[1:-1]
        first = word.find('"')
        if len(word) > 3 and word[-1] == '"' and 1 < first < len(word) - 1 and word[first - 1] == '=':
            return word[:first]                       # name="value": everything from the first quote on is erased
        return word
    for at, char in enumerate(text):
        escaped = was_escaped = at > 0 and text[at - 1] == '\\' and not was_escaped
        if quoted:
            quoted = not (char == '"' and not escaped)
        else:
            quoted = char == '"' and not escaped
            depth += (char == '(') - (char == ')' and depth > 0)
            if char == ',' and not depth:
                out.append(finished(word))
                word, blank = '', 0
                continue
        if char in '"\\' and escaped:
            word = word[:-1] + char
            continue
        if char == ' ' and not quoted:
            if not word:
                continue
            blank = blank or len(word)
        else:
            blank = 0
        word += char
    word = finished(word)
    return out + [word] if word or out else out


def value(label):
    if re.search(r'Title$', label):
        return NAME
    return ADDRESS if re.search(r'Path\)?$|Property\(.*[Pp]ath\)$', label) else '7'


def filled(text, escape=True):
    """The text with every label filled in as Kodi does (GUIInfoLabel.cpp); escape=False: as it is meant to arrive."""
    def one(found):
        label, *around = found.group(2).split(',')
        before, after = [part.replace('$COMMA', ',') for part in (around + ['', ''])[:2]]
        whole = before + value(label) + after
        return '"%s"' % whole.replace('\\', '\\\\').replace('"', '\\"') if escape and found.group(1) else whole
    return LABEL.sub(one, text)


def meant(inner):
    """The parameters as they are written, cut at the commas outside the labels."""
    labels = []
    bare = LABEL.sub(lambda found: labels.append(found.group(0)) or '\0%d\0' % (len(labels) - 1), inner)
    back = [re.sub('\0(\\d+)\0', lambda n: labels[int(n.group(1))], part) for part in bare.split(',')]
    return [filled(part, escape=False) for part in back]


def arrives(action):
    return kodi_split(filled(action[action.index('(') + 1:action.rindex(')')]))


class Names(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        phone = test_portrait.PortraitTests('test_every_xml_parses')
        phone.setUp()
        try:
            pages = {name: data.decode('utf-8') for name, data in test_portrait.portrait.portrait_files(phone.skin, phone.profile).items() if name.endswith('.xml')}
        finally:
            phone.tearDown()
        cls.actions = {(name, e.text.strip()) for name, text in pages.items() for e in ET.fromstring(text).iter() if e.tag.startswith('on') and '$ESC' in (e.text or '')}
        film = ET.fromstring(title.info_xml().split('\n', 1)[1])
        cls.actions |= {('Windows film', e.text.strip()) for e in film.iter() if e.tag.startswith('on') and '$ESC' in (e.text or '')}
        cls.actions |= {('Windows show', show.FAVOURITE), ('Windows show', show.BELL)}

    def test_kodis_rule(self):
        self.assertEqual(kodi_split('download,kind=movie,title="Big Buck Bunny",year=2008'), ['download', 'kind=movie', 'title=', 'year=2008'])
        self.assertEqual(kodi_split('download,"title=Big, \\"Buck\\" (Bunny" , year=2008'), ['download', 'title=Big, "Buck" (Bunny', 'year=2008'])

    def test_every_button_hands_over_what_it_shows(self):
        lost = []
        for page, action in sorted(self.actions):
            if action.startswith(LOG_ONLY):
                continue
            want = meant(action[action.index('(') + 1:action.rindex(')')])
            if arrives(action) != want:
                lost.append((page, action))
        self.assertEqual(lost, [])

    def test_the_buttons_looked_at_are_all_there(self):
        calls = ' '.join(action for page, action in self.actions)
        for what in ('download,kind=movie', 'download,kind=season,', 'anticipated_bell,', 'favourite,kind=media,', 'favourite,'):
            self.assertIn(what, calls)
        for page in ('Windows film', 'Windows show', 'portrait/DialogVideoInfo.xml', 'portrait/MyVideoNav.xml'):
            self.assertTrue([1 for name, action in self.actions if name == page and 'RunScript(' in action], page)

    def test_no_source_writes_the_form_that_loses_it(self):
        """Also for a page this test does not build."""
        bad = []
        for folder in ('migration/bundled-bootstrap', 'migration/windows'):
            for file in sorted((ROOT / folder).rglob('*')):
                if file.suffix in ('.py', '.xml', '.json'):
                    for number, line in enumerate(file.read_text(encoding='utf-8', errors='replace').splitlines(), 1):
                        if re.search(r'[(,][\w.%]+=\$ESC(INFO|VAR)\[|^[\s\'"]*[\w.%]+=\$ESC(INFO|VAR)\[', line):
                            bad.append('%s:%d' % (file.relative_to(ROOT).as_posix(), number))
        self.assertEqual(bad, [])


if __name__ == '__main__':
    unittest.main()
