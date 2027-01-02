"""Version 1.3: one word list. Every language has every entry, with the same placeholders, and English stays the source."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import ast
import importlib.util
from pathlib import Path
import re
import sys
import unittest
from unittest import mock
import xml.etree.ElementTree as ET
import shared_files

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'migration/windows/ui'))
import reimagined_wordsui as wordsui
import reimagined_words as words
import home
sys.path.append(str(ROOT / 'migration/windows/service.kodi.windows.bootstrap'))
import set_specs
import notifications_skin

# The generators whose words are all in the list. A page joins when it is moved; its words are then checked for what was left behind and for room.
# generator: the functions that draw its pages ('pages' answers with every page at once)
MOVED = {'onboarding': ('pages',), 'home': ('home_xml',), 'setpage': ('page',), 'setcontrols': ('choice', 'number', 'ask')}
NAMES = {'This product uses the TMDB API but is not endorsed or certified by TMDB.', '· simkl.com', '· introdb.app',      # the credits (board v1.5/credits-01): TMDB's own wording stays English
         'Trakt', 'Simkl', 'AllDebrid', 'TorBox', 'Real-Debrid', 'Premiumize'}      # never translated
SIZES = {name: (size, 'Bold' in font) for name, font, size in home.FONTS}

# Run-time modules that call t() themselves (the Settings modules translate where a row or a pop-up is drawn instead).
SAID_AT_SOURCE = ['bundled-bootstrap/resources/lib/firstrun.py']

CODES = tuple(words.NATIVE)
PLACEHOLDER = re.compile(r'%(?:\d\$)?[sd%]|\{[^}]*\}|\$[A-Z]+\[[^\]]*\]|\[/?[A-Z]+[^\]]*\]')


def load(code):
    return words.entries(wordsui.LANGUAGE_DIR / code / 'strings.po')


# Words put into pages while the app runs: (English, box width, font size, bold, lines). A finished row's word stands after a tick (255 of 300).
RUN_TIME = (
    # the VPN reminder (board addon-windows-08): the card, its buttons and the row on the add-on's page
    ('Use a VPN with %s?', 1040, 40, True, 2), ("%s gets its videos from other people's computers (torrents). They can see your home address, and no VPN seems to be on.", 1040, 28, False, 4),
    ('Turn on your VPN app, then come back', 1040, 40, True, 2), ('Kodi cannot turn your VPN on for you. When it is on, press Check again.', 1040, 28, False, 4),
    ('Still not seen. Turn it on, then press Check again.', 890, 24, False, 1), ('Turn on my VPN first', 1000, 30, True, 1), ('Stream directly anyway', 1000, 30, True, 1),
    ("Don't ask again for %s", 1040, 30, True, 1), ('Check again', 490, 30, True, 1), ('Ask before %s plays without a VPN.', 624, 24, False, 1), ('%s plays without asking.', 624, 24, False, 1),
    # the update card, 1120 wide: titles at wd_v12_title (40), the line under them at wd_v12_body (33)
    ('Downloading %s', 1120, 40, True, 1), ('Restarting to update', 1120, 40, True, 1), ('Update did not finish', 1120, 40, True, 1),
    ('Kodi closes and opens again in a minute or two', 1120, 33, False, 1), ('Kodi closes, updates and opens again by itself', 1120, 33, False, 1),
    ('Welcome to Kodi Reimagined', 1200, 64, True, 1), ('Films, shows and live sports in one place. Sign in to the services you use and you are ready in about two minutes.', 900, 26, False, 3),
    ('Get started', 460, 26, True, 1), ('I already have a backup \u00b7 Restore', 600, 26, False, 1), ('Language: %s', 480, 26, False, 1),
    ('Add key', 260, 26, True, 1), ('Sign in', 260, 26, True, 1), ('In use \u2713', 260, 26, True, 1), ('Signed in \u2713', 260, 26, True, 1), ('Choose \u203a', 300, 26, True, 1),
    ('Continue', 560, 32, True, 1), ('Skip for now', 560, 32, True, 1), ('Skip the rest', 560, 26, False, 1), ("I'll do this later", 560, 26, False, 1), ('%d of %d done', 560, 26, True, 1),
    ('In use', 260, 26, True, 1), ('Signed in', 255, 26, True, 1), ('Key saved', 255, 26, True, 1), ('Your Drive', 255, 26, True, 1), ('Allowed', 255, 26, True, 1), ('Saved %s', 270, 26, True, 1),
    ('Premiumize cloud', 270, 26, True, 1), ('Downloads go here', 560, 22, False, 1), ('Lets the app confirm your VPN', 560, 22, False, 1),
)


def generator(name):
    spec = importlib.util.spec_from_file_location('words_' + name, ROOT / 'migration/windows/ui' / (name + '.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def pages_of(name):
    """{page: XML} of one moved generator."""
    module, out = generator(name), {}
    for function in MOVED[name]:
        drawn = getattr(module, function)()
        out.update(drawn if isinstance(drawn, dict) else {'%s.%s' % (name, function): drawn})
    return out


def labels():
    """(page, control, label) of every label of the moved pages."""
    for name in MOVED:
        for window, xml in pages_of(name).items():
            for control in ET.fromstring(xml.encode('utf-8')).iter('control'):
                label = control.findtext('label')
                if label:
                    yield window, control, label


class Words(unittest.TestCase):
    def test_ids_and_english_keys_are_unique(self):
        english = load(words.ENGLISH)
        self.assertEqual(len({n for n, _, _, _ in english}), len(english))
        self.assertEqual(len({(e, c) for _, c, e, _ in english}), len(english))

    def test_every_language_has_every_entry(self):
        english = {n: e for n, _, e, _ in load(words.ENGLISH)}
        for code in CODES:
            if code == words.ENGLISH:
                continue
            rows = load(code)
            self.assertEqual({n: e for n, _, e, _ in rows}, english, code)
            self.assertEqual([n for n, ctx, _, text in rows if not (text if ctx == 'thousands' else text.strip())], [], code)

    def test_placeholders_match(self):
        for code in CODES:
            for number, _, english, text in load(code):
                if text:
                    self.assertEqual(sorted(PLACEHOLDER.findall(text)), sorted(PLACEHOLDER.findall(english)), '%s %d' % (code, number))

    def test_no_words_are_left_behind_on_the_moved_pages(self):
        left = []
        for window, _, label in labels():
            bare = re.sub(r'\$(?:ADDON|INFO|LOCALIZE)\[[^\]]*\]|\[/?[A-Z]+[^\]]*\]', '', label)
            if re.search(r'[^\W\d_]', bare) and bare.strip() not in NAMES:
                left.append((window, label))
        self.assertEqual(left, [])

    def test_every_language_fits(self):
        """A one-line label fits its box, and a wrapped one its lines (measured a little wider than Inter draws). Shorten the translation, not the font."""
        tables = {code: {n: (text or english) for n, _, english, text in load(code)} for code in CODES}
        over = []
        for window, control, label in labels():
            if '$ADDON' not in label or '$INFO' in label or not all((control.findtext(tag) or '').isdigit() for tag in ('width', 'height')):
                continue
            size, bold = SIZES.get(control.findtext('font'), (26, True))
            width, height = int(control.findtext('width')), int(control.findtext('height'))
            for code, table in tables.items():
                text = re.sub(r'\$ADDON\[\S+ (\d+)\]', lambda m: table[int(m[1])], label)
                bold_here = bold or '[B]' in text
                text = re.sub(r'\[/?[A-Z]+[^\]]*\]', '', text)
                if control.findtext('wrapmultiline') == 'true' or control.get('type') == 'textbox':
                    room = max(1, int(height // (size * 1.21)))
                    used = notifications_skin.lines_in(text, size, width, 99, bold_here)
                    if used > room:
                        over.append('%s %s: %d lines in %d: %s' % (code[-5:], window, used, room, text))
                elif notifications_skin.text_width(text, size, bold_here) > width:
                    over.append('%s %s: %d > %d: %s' % (code[-5:], window, notifications_skin.text_width(text, size, bold_here), width, text))
        self.assertEqual(over, [])

    def test_every_word_id_in_the_pages_is_in_every_file(self):
        """A missing id shows nothing at all in Kodi."""
        tables = {code: {n for n, _, _, _ in load(code)} for code in CODES}
        used = set()
        for name in MOVED:
            for xml in pages_of(name).values():
                used.update(int(n) for n in re.findall(r'\$ADDON\[%s (\d+)\]' % re.escape(wordsui.ADDON), xml))
        self.assertTrue(used)
        for code, have in tables.items():
            self.assertEqual(used - have, set(), code)

    def test_every_settings_word_is_in_the_list(self):
        have = {e for _, ctx, e, _ in load(words.ENGLISH) if not ctx}
        said = []
        for page in set_specs.PAGES.values():
            said.append(page['title'])
            for entry in page['sections']:
                said.append(entry[0])
                body = entry[1]
                if isinstance(body, dict):
                    said.append(body['soon'])
                    continue
                for row in body:
                    said += [row.get('label'), row.get('help'), row.get('value')] + list((row.get('names') or {}).values())
        brands = {'Pluto TV', 'Plex', 'Samsung TV Plus', 'The Roku Channel', 'Tubi'}
        self.assertEqual(sorted({w for w in said if w and w not in have and w not in brands}), [])

    def test_words_set_at_run_time_fit_too(self):
        over = []
        for code in CODES:
            table = {e: (x or e) for _, c, e, x in load(code) if not c}
            for english, width, size, bold, lines in RUN_TIME:
                text = table[english].replace('%s', '23 Sept.').replace('%d', '4')
                if lines > 1:
                    if notifications_skin.lines_in(text, size, width, 99, bold) > lines:
                        over.append('%s: %s' % (code[-5:], text))
                elif notifications_skin.text_width(text, size, bold) > width:
                    over.append('%s: %d > %d: %s' % (code[-5:], notifications_skin.text_width(text, size, bold), width, text))
        self.assertEqual(over, [])

    def test_the_finished_pages_are_translated_and_conditions_keep_their_english(self):
        page = ('<control><label>[B]Settings[/B]</label><label>Name of a film</label><label>Movies</label>'
                '<visible>String.IsEqual(ListItem.Label,Movies)</visible><label>$INFO[ListItem.Label]</label></control>')
        done = wordsui.translate_page(page)
        self.assertRegex(done, r'<label>\[B\]\$ADDON\[\S+ \d+\]\[/B\]</label>')
        self.assertIn('<label>Name of a film</label><label>Movies</label>', done)
        self.assertEqual(wordsui.english(done), page)
        self.assertEqual(wordsui.translate_page(done), done)

    def test_no_listed_word_is_said_bare_by_a_translated_module(self):
        """In a module that translates what it says, a word in the list inside a function is inside t(): an if/else branch too."""
        have = {e for _, ctx, e, _ in load(words.ENGLISH) if not ctx}
        left = []
        for path in SAID_AT_SOURCE:
            tree = ast.parse(shared_files.path(path).read_text(encoding='utf-8'))
            for function in (n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)):
                inside = set()
                for node in ast.walk(function):
                    if isinstance(node, ast.Call) and getattr(node.func, 'id', getattr(node.func, 'attr', '')) == 't':
                        inside.update(id(n) for n in ast.walk(node))
                    elif isinstance(node, ast.Compare):
                        inside.update(id(n) for n in ast.walk(node))
                    elif isinstance(node, ast.Subscript):
                        inside.update(id(n) for n in ast.walk(node.slice))
                    elif isinstance(node, ast.Dict):
                        inside.update(id(n) for n in node.keys if n is not None)
                    elif isinstance(node, ast.Call) and getattr(node.func, 'attr', '') == 'get' and node.args:
                        inside.add(id(node.args[0]))
                left += ['%s:%d %s' % (path, n.lineno, n.value) for n in ast.walk(function)
                         if isinstance(n, ast.Constant) and n.value in have and id(n) not in inside and n.value not in NAMES]
        self.assertEqual(sorted(set(left)), [])

    def test_without_kodi_the_english_is_returned(self):
        self.assertEqual(words.t('Get started'), 'Get started')



def _unbound_calls(node, bound, path, bad):
    own=set(bound)
    stack=list(ast.iter_child_nodes(node)); inner=[]
    while stack:
        n=stack.pop()
        if isinstance(n,(ast.FunctionDef,ast.ClassDef,ast.Lambda)):
            if getattr(n,'name','')=='t' and not isinstance(node,ast.ClassDef): own.add('t')
            inner.append(n); continue
        if isinstance(n,(ast.Import,ast.ImportFrom)) and any((a.asname or a.name)=='t' for a in n.names): own.add('t')
        if isinstance(n,ast.Name) and n.id=='t' and isinstance(n.ctx,ast.Store): own.add('t')
        if isinstance(n,ast.arg) and n.arg=='t': own.add('t')
        if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id=='t': inner.append(('call',n.lineno))
        stack.extend(ast.iter_child_nodes(n))
    for x in inner:
        if isinstance(x,tuple):
            if 't' not in own: bad.append((path,x[1]))
        else: _unbound_calls(x, bound if isinstance(node,ast.ClassDef) else own, path, bad)


def _hidden_calls(path, tree):
    """t('...') in a function that also gives the name t to something else (a loop over torrents): Python then stops at the first call. A comprehension has its own names."""
    bad, inner = [], (ast.FunctionDef, ast.ClassDef, ast.Lambda, ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)
    for function in ast.walk(tree):
        if not isinstance(function, ast.FunctionDef):
            continue
        stack, stored, called = list(function.body), any(a.arg == 't' for a in function.args.args), []
        while stack:
            n = stack.pop()
            stored = stored or isinstance(n, ast.Name) and n.id == 't' and isinstance(n.ctx, ast.Store)
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == 't' and n.args:
                called.append(n.lineno)
            if not isinstance(n, inner):
                stack.extend(ast.iter_child_nodes(n))
        if stored:
            bad += [(path, line) for line in called]
    return bad


class Imports(unittest.TestCase):
    def test_no_function_hides_the_word_function_behind_a_name_of_its_own(self):
        bad = []
        for path in (p for _, p in shared_files.walk()):
            if 'preserved' not in path.parts:
                bad += _hidden_calls(path.name, ast.parse(path.read_text(encoding='utf-8')))
        self.assertEqual(bad, [])

    def test_every_file_that_calls_t_can_see_it(self):
        """A page that calls t() without importing it, or that reuses the name t for something else, stops at run time."""
        bad = []
        for path in (p for _, p in shared_files.walk()):
            if 'preserved' in path.parts:
                continue
            _unbound_calls(ast.parse(path.read_text(encoding='utf-8')), set(), path.name, bad)
        self.assertEqual(bad, [])


class TurnedBack(unittest.TestCase):
    """A notice is kept in the chosen language; reimagined_words.english() lets the code that reads its words still know it."""

    def test_messages_come_back_in_english(self):
        import reimagined_words as words
        root = Path(__file__).resolve().parents[1] / 'migration/windows/service.kodi.windows.bootstrap/resources/language'
        for code in ('es_es', 'fr_fr', 'de_de', 'it_it', 'pt_pt'):
            rows = words.entries(root / ('resource.language.%s/strings.po' % code))
            pairs = [(local, english) for _, _, english, local in rows if local and local != english]
            with mock.patch.object(words, '_pairs', lambda: pairs):
                for english in ('A source is ready. Tap to play.', 'Starts in %d minutes.', 'Removed %d duplicate source%s from the list'):
                    local = dict((e, l) for l, e in pairs).get(english)
                    if local:
                        filled = lambda text: text.replace('%d', '7').replace('%s', 's')
                        self.assertEqual(words.english(filled(local)), filled(english), code)
                self.assertEqual(words.english('Man of Steel (2013)'), 'Man of Steel (2013)', code)


# real titles, among them the ones closest to our own sentences: numbers of days and seconds, "Waiting for ...", "Finding ...", one-word names that are also button words
TITLES = ("Avatar: The Way of Water", "Waiting for Guffman", "Waiting for Forever", "Looking for Eric", "Looking for Mr. Goodbar", "Finding Nemo", "Searching for Bobby Fischer",
          "28 Days", "28 Days Later", "28 Weeks Later", "30 Days of Night", "7 Days in Entebbe", "Six Days Seven Nights", "127 Hours", "48 Hrs.", "24", "1917", "300", "9 to 5", "21 Jump Street",
          "12 Angry Men", "10 Things I Hate About You", "3 Days to Kill", "13 Reasons Why", "Gone in 60 Seconds", "50 First Dates", "One Pace", "The 100", "Station 19", "Season of the Witch",
          "Speed", "Saw", "Up", "Home", "Free Guy", "Stopped", "Paused", "Next", "Ready or Not", "Ready Player One", "Get Out", "Click", "Unknown", "Missing", "Taken", "Alive", "Live",
          "Movies, Games and Videos", "Signed, Sealed, Delivered", "No Good Deed", "No Country for Old Men", "Not Another Teen Movie", "Source Code", "Connected", "Lost", "Lost in Translation",
          "Naruto Shippuuden", "The Office (US)", "Playing for Keeps", "Playing with Fire", "The Last of Us", "Love, Death & Robots", "50/50", "Se7en", "S.W.A.T.", "Good Will Hunting",
          "Umbrella", "Elementum", "The Crew", "The Loop", "TMDb Helper", "YouTube", "Prime Video")
# English lines with a name in them: the name must come out as it went in, in every language
WITH_A_NAME = ("%s is not Some Film (wrong year). The download was stopped and removed; choose another version.", "%s did not answer. Others are used, and it is tried again in about 5 min.",
               "%s could not fetch this torrent (refused).")


class FinishedLines(unittest.TestCase):
    """say(): a line the app finished in English, translated where it is shown."""

    def setUp(self):
        import types
        self.root = Path(__file__).resolve().parents[1]
        self.texts, base = {}, self.root / 'migration/windows/service.kodi.windows.bootstrap'
        addon = types.SimpleNamespace(getAddonInfo=lambda _what: str(base), getLocalizedString=lambda number: self.texts.get(number, ''))
        for patcher in (mock.patch.object(words, 'os', types.SimpleNamespace(name='nt', path=words.os.path)), mock.patch.object(words, '_ids', None), mock.patch.object(words, '_phrases', None),
                        mock.patch.object(words, '_seen', {}), mock.patch.dict(sys.modules, {'xbmcaddon': types.SimpleNamespace(Addon=lambda _ident: addon)})):
            patcher.start()
            self.addCleanup(patcher.stop)

    def language(self, code):
        rows = words.entries(self.root / ('migration/windows/service.kodi.windows.bootstrap/resources/language/resource.language.%s/strings.po' % code))
        self.texts.clear()
        self.texts.update({number: local for number, _, _, local in rows})

    def test_a_finished_line_is_translated_with_its_numbers(self):
        self.language('de_de')
        for line, shown in (('about 5 min left', 'noch etwa 5 Min.'), ('about 3 h 10 min left', 'noch etwa 3 Std. 10 Min.'), ('Reading from Google Drive \u00b7 about 5 min left',
                            words.t('Reading from Google Drive') + ' \u00b7 noch etwa 5 Min.'), ('Nobody knows this line', 'Nobody knows this line'), ('', '')):
            self.assertEqual(words.say(line), shown)
        self.language('fr_fr')          # the same line again after a change: what was found is kept, not its translation
        self.assertEqual(words.say('about 5 min left'), 'environ 5 min restantes')

    def test_a_name_inside_a_line_stays_as_it_is(self):
        for code in ('es_es', 'fr_fr', 'de_de', 'it_it', 'pt_pt'):
            self.language(code)
            for line in WITH_A_NAME:
                for title in TITLES:
                    shown = words.say(line % title)
                    self.assertIn(title, shown, code)
                    self.assertNotEqual(shown, line % title, code)

    def test_a_title_is_not_taken_for_a_sentence_of_ours(self):
        """By itself a title can still be one of our lines ('Speed', '28 Days'), so the next test keeps titles away from say(); these are the only ones here."""
        self.language('de_de')
        words.say('about 5 min left')
        same = {title for title in TITLES if words._sentence(title)}
        self.assertLessEqual(same, {'28 Days'})

    def test_no_page_gives_say_a_title(self):
        bad = []
        for path in (p for _, p in shared_files.walk()):
            text = path.read_text(encoding='utf-8')
            if 'preserved' in path.parts or 'reimagined_words import' not in text or 'say' not in text:
                continue
            tree = ast.parse(text)
            if not any(isinstance(n, ast.ImportFrom) and n.module == 'reimagined_words' and any(a.name == 'say' for a in n.names) for n in ast.walk(tree)):
                continue
            for call in ast.walk(tree):
                if isinstance(call, ast.Call) and isinstance(call.func, ast.Name) and call.func.id == 'say':
                    named = {n.value for n in ast.walk(call) if isinstance(n, ast.Constant)} | {n.id for n in ast.walk(call) if isinstance(n, ast.Name)}
                    if named & {'title', 'name', 'show', 'showtitle', 'label', 'head'}:
                        bad.append((path.name, call.lineno))
        self.assertEqual(bad, [])

    def test_a_finished_download_clears_its_rows_in_every_language(self):
        """The row is kept in the language it was shown in. Compared as English text it stayed for ever beside "Saved to this PC"."""
        import notices
        for code in ('es_es', 'fr_fr', 'de_de', 'it_it', 'pt_pt'):
            self.language(code)
            rows = words.entries(self.root / ('migration/windows/service.kodi.windows.bootstrap/resources/language/resource.language.%s/strings.po' % code))
            pairs = [(local, english) for _, _, english, local in rows if local and local != english]
            with mock.patch.object(words, '_pairs', lambda: pairs):
                kept = {'title': words.t('Update ready'), 'text': 'x'}
                saving = {'title': words.t('Saving to This PC'), 'text': words.t('%s \u00b7 It is in Library when it finishes') % 'Waiting for Guffman (1996)'}
                left = notices.ended_download([saving, kept], words.t('Saved to this PC'), words.t('%s \u00b7 in Library') % 'Waiting for Guffman (1996)')
                self.assertEqual(left, [kept], code)

    def test_a_sign_in_problem_keeps_its_yellow_dot_in_every_language(self):
        sys.path.insert(0, str(self.root / 'migration/windows/service.kodi.windows.bootstrap'))
        import events_page
        for code in ('es_es', 'fr_fr', 'de_de', 'it_it', 'pt_pt'):
            self.language(code)
            rows = words.entries(self.root / ('migration/windows/service.kodi.windows.bootstrap/resources/language/resource.language.%s/strings.po' % code))
            title = {english: local for _, _, english, local in rows}['Sign in to Google Drive again']
            self.assertNotEqual(title, 'Sign in to Google Drive again')
            with mock.patch.object(words, '_pairs', lambda: [(title, 'Sign in to Google Drive again')]):
                self.assertEqual([events_page.dot_for({'kind': 'problem', 'title': x}) for x in (title, 'Rio')], ['yellow', 'red'], code)

    def test_a_long_list_of_unknown_lines_is_quick(self):
        import time
        self.language('de_de')
        words.say('about 5 min left')          # the sentences are made once
        began = time.perf_counter()
        for n in range(1000):
            words.say('Some Show Nobody Knows %d.2160p.WEB-DL' % n)
        first = time.perf_counter() - began
        began = time.perf_counter()
        for n in range(1000):
            words.say('Some Show Nobody Knows %d.2160p.WEB-DL' % n)
        self.assertLess(first, 1.5)            # about 0.1 s here; every sentence tried in full took 0.6 s
        self.assertLess(time.perf_counter() - began, 0.2)


if __name__ == '__main__':
    unittest.main()
