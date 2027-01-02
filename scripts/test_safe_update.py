"""Safe update on the PC (safe_update.py, safeupdatepage.py; boards settings-32 and settings-33) with a made-up installer: what each card says, what every press does, and that the
setup copy is never touched by the cards after a failed update. No Kodi, no network, no installer."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the real engine
import hashlib
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path
from xml.etree import ElementTree
import shared_files

ROOT = Path(__file__).resolve().parents[1]
BOOT = ROOT / 'migration/windows/service.kodi.windows.bootstrap'
for folder in (shared_files.LIB, ROOT / 'migration/windows/ui', BOOT):
    sys.path.insert(0, str(folder))
import safe_update as s
import safeupdatepage as page
import setup_copy

FOUND = {'number': 300, 'name': 'Version 1.6', 'url': 'x', 'size': 488000000, 'sha256': 'a' * 64, 'notes': 'n'}


class Ops(object):
    """The made-up world. `during`: {step: what the person does while it runs}; `bad`: {step: what goes wrong}."""
    def __init__(self, **bad):
        self.bad, self.did, self.during, self.said, self.page = bad, [], {}, [], None

    def step(self, name):
        self.did.append(name)
        if name in self.during:
            self.during[name](self.page)
        wrong = self.bad.get(name)
        if isinstance(wrong, Exception):
            raise wrong
        return wrong

    def releases(self): self.step('releases'); return ['r']
    def mine(self, found): return 'Version 1.5'
    def newest(self, found): return None if self.bad.get('newest') == 'none' else dict(FOUND)

    def save(self, progress):
        wrong = self.step('save')
        if progress(7, 10):
            return {'ok': False, 'error': 'stopped'}
        return {'ok': False, 'error': wrong} if wrong else {'ok': True, 'copy': 'COPY'}

    def fetch(self, update, progress):
        self.step('fetch')
        return None if progress(303e6, 488e6) else 'FILE'

    def good(self, path, update): return self.step('good') is None
    def install(self, path, note): self.note = note; self.step('install')
    def forget(self, copy): self.did.append('forget ' + copy)
    def remove(self, path): self.did.append('remove ' + path)
    def quit(self): self.did.append('quit')
    def load(self, copy): return self.step('load')
    def report(self): self.did.append('report')
    def done(self): self.did.append('done')
    def log(self, text): self.said.append(text)


class Case(unittest.TestCase):
    def make(self, ops, kind=s.Update, *first):
        self.props, self.states, self.aims, self.parts, self.closed = {}, [], [], [], []

        def paint(props):
            if 'up.state' in props:
                self.props = {}
                self.states.append(props['up.state'])
            self.props.update(props)
        ops.page = kind(*(first + (ops, paint, self.aims.append, self.parts.append, lambda work: work(), lambda: self.closed.append(True))))
        ops.page.open()
        return ops.page

    def go(self, **bad):
        ops = Ops(**bad)
        one = self.make(ops)
        one.press(s.NOW)
        return ops, one


class TheUpdate(Case):
    def test_saved_first_then_downloaded_checked_and_only_then_installed(self):
        ops, _ = self.go()
        self.assertEqual(self.states, ['checking', 'ready', 'saving', 'fetching', 'closing'])
        self.assertEqual(ops.did, ['releases', 'save', 'fetch', 'good', 'install', 'quit'])
        self.assertEqual(ops.note, {'build': 300, 'to': '1.6', 'from': '1.5', 'copy': 'COPY'})

    def test_the_words_of_the_cards(self):
        ops = Ops()
        one = self.make(ops)
        self.assertEqual((self.props['up.name'], self.props['up.size'], self.props['up.heading']), ('Version 1.6', '488 MB', 'New since Version 1.5'))
        seen = []
        ops.during = {'good': lambda p: seen.append(dict(self.props))}
        one.press(s.NOW)
        self.assertEqual((seen[0]['up.title'], seen[0]['up.done']), ('Downloading Version 1.6', '303 of 488 MB'))

    def test_nothing_newer_and_no_connection(self):
        one = self.make(Ops(newest='none'))
        self.assertEqual((self.props['up.state'], self.aims[-1]), ('current', s.AGAIN))
        one.press(s.AGAIN)
        self.assertEqual(self.states, ['checking', 'current'] * 2)
        ops = Ops(releases=OSError('https://secret'))
        one = self.make(ops)
        self.assertEqual(self.props['up.state'], 'nocheck')
        self.assertNotIn('secret', ' '.join(ops.said))
        ops.bad = {}
        one.press(s.TRY)
        self.assertEqual(self.props['up.state'], 'ready')

    def test_no_room_starts_nothing_and_can_be_tried_again(self):
        ops, one = self.go(save='room')
        self.assertEqual((self.props['up.state'], self.aims[-1]), ('noroom', s.ROOM_TRY))
        self.assertNotIn('fetch', ops.did)
        ops.bad = {}
        one.press(s.ROOM_TRY)
        self.assertEqual(self.props['up.state'], 'closing')

    def test_everything_that_goes_wrong_ends_in_did_not_finish_and_leaves_no_copy_or_file(self):
        for bad, gone in (({'save': 'failed'}, []), ({'fetch': OSError('C:/secret')}, ['forget COPY']), ({'good': 'no'}, ['remove FILE', 'forget COPY']),
                          ({'install': OSError('C:/secret')}, ['remove FILE', 'forget COPY'])):
            with self.subTest(bad=bad):
                ops, one = self.go(**bad)
                self.assertEqual((self.props['up.state'], self.props['up.sub']), ('failed', 'Nothing was changed.'))
                self.assertEqual([x for x in ops.did if ' ' in x], gone)
                self.assertNotIn('quit', ops.did)
                self.assertNotIn('secret', ' '.join(ops.said))
                ops.bad = {}
                one.press(s.TRY)
                self.assertEqual(self.props['up.state'], 'closing')

    def test_a_file_that_fails_its_check_is_never_run(self):
        ops, _ = self.go(good='no')
        self.assertNotIn('install', ops.did)

    def test_cancel_and_back_stop_the_download_and_show_the_version_again(self):
        for step in ('fetch', 'good'):
            for press in (lambda p: p.press(s.STOP), lambda p: p.leave()):
                ops = Ops()
                one = self.make(ops)
                ops.during = {step: press}
                one.press(s.NOW)
                self.assertEqual((self.props['up.state'], self.props['up.name'], self.closed), ('ready', 'Version 1.6', []))
                self.assertIn('forget COPY', ops.did)
                self.assertNotIn('install', ops.did)

    def test_back_while_saving_closes_the_page_once_the_saving_has_stopped(self):
        ops = Ops()
        one = self.make(ops)
        ops.during = {'save': lambda p: p.leave()}
        one.press(s.NOW)
        self.assertEqual(self.closed, [True])
        self.assertNotIn('fetch', ops.did)

    def test_no_way_out_while_the_installer_starts(self):
        ops = Ops()
        one = self.make(ops)
        ops.during = {'install': lambda p: (p.leave(), p.press(s.LEAVE), p.press(s.STOP), p.press(s.CLOSE))}
        one.press(s.NOW)
        self.assertEqual((self.closed, ops.did[-1]), ([], 'quit'))

    def test_a_button_of_another_card_does_nothing(self):
        ops = Ops()
        one = self.make(ops)
        for ident in (s.TRY, s.STOP, s.ROOM_TRY, s.AGAIN, s.COPY_LEAVE):
            one.press(ident)
        self.assertEqual((self.states, self.closed), (['checking', 'ready'], []))
        one.press(s.LATER)
        self.assertEqual(self.closed, [True])


class TheNextStart(Case):
    NOTE = {'build': 300, 'to': '1.6', 'copy': 'COPY'}

    def after(self, ops, **more):
        return self.make(ops, s.Afterwards, dict(self.NOTE, went_back=True, **more), 'Version 1.5')

    def test_what_it_has_to_say(self):
        self.assertEqual(s.outcome({}, 299), '')
        self.assertEqual(s.outcome(self.NOTE, 300), s.UPDATED)
        self.assertEqual(s.outcome(self.NOTE, 299), s.FAILED)
        self.assertEqual(s.outcome(dict(self.NOTE, went_back=True, copy_loaded=True), 299), s.BACK)
        self.assertEqual(s.outcome(dict(self.NOTE, went_back=True), 299), s.NOCOPY)      # nothing is claimed that was not said
        self.assertEqual(s.updated(self.NOTE), ('Updated to Version 1.6', 'Everything is as you left it.'))

    def test_the_note_is_whole_or_not_there(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, s.NOTE)
            self.assertEqual(s.read(tmp), {})
            s.write(tmp, self.NOTE)
            self.assertEqual((s.read(tmp), os.listdir(tmp)), (self.NOTE, [s.NOTE]))
            for text, card in (('copy loaded', s.BACK), ('copy not loaded', s.NOCOPY), ('', s.NOCOPY)):
                Path(tmp, s.RESULT).write_text(text, encoding='utf-8')
                self.assertEqual(s.outcome(s.read(tmp), 299), card)
            s.answered(tmp)
            self.assertEqual((os.listdir(tmp), s.read(tmp)), ([], {}))
            for text in ('{"build": 3', '[]', '{"build": "3"}'):
                Path(path).write_text(text, encoding='utf-8')
                self.assertEqual(s.read(tmp), {})

    def test_the_names_are_the_installer_s_too(self):
        import windows_installer_safe as inst
        self.assertEqual((inst.RESULT, inst.STARTED.rsplit('\\', 1)[1]), ('portable_data\\' + s.RESULT, s.STARTED))
        with tempfile.TemporaryDirectory() as tmp:
            data = os.path.join(tmp, 'data')
            self.assertEqual([s.started(data, 300), s.started(data, 300), s.started(data, 299)], [True, False, True])      # once per build
            self.assertEqual(Path(data, s.STARTED).read_text(encoding='utf-8'), '299')

    def test_went_back(self):
        ops = Ops()
        one = self.after(ops, copy_loaded=True)
        self.assertEqual((self.props['up.title'], self.props['up.later'], self.aims), ('Went back to Version 1.5', 'Check for updates will offer Version 1.6 again.', [s.BACK_REPORT]))
        one.press(s.BACK_REPORT)
        self.assertEqual((ops.did, self.closed), (['report'], []))
        one.leave()      # Escape is Close
        self.assertEqual((ops.did, self.closed), (['report', 'done'], [True]))

    def test_the_copy_could_not_be_loaded_wants_a_choice(self):
        ops = Ops(load=False)
        one = self.after(ops)
        self.assertEqual((self.props['up.title'], self.aims), ('Back on Version 1.5', [s.COPY_TRY]))
        one.leave()
        one.press(s.LEAVE)
        self.assertEqual((ops.did, self.closed), ([], []))
        one.press(s.COPY_TRY)
        one.press(s.COPY_REPORT)
        self.assertEqual((self.props['up.state'], ops.did, self.closed), ('nocopy', ['load', 'report'], []))
        ops.bad = {'load': OSError('x')}
        one.press(s.COPY_TRY)
        self.assertEqual(self.props['up.state'], 'nocopy')
        ops.bad = {'load': True}
        one.press(s.COPY_TRY)
        self.assertEqual(self.props['up.title'], 'Went back to Version 1.5')

    def test_kodi_closing_for_the_copy_takes_no_more_presses(self):
        ops = Ops()
        one = self.after(ops)
        one.press(s.COPY_TRY)
        one.press(s.COPY_LEAVE)
        self.assertEqual((ops.did, self.closed), (['load'], []))

    def test_every_choice_leaves_the_copy_as_it_is(self):
        with tempfile.TemporaryDirectory() as tmp:
            user, store = os.path.join(tmp, 'userdata'), os.path.join(tmp, 'copies')
            os.makedirs(user)
            Path(user, 'favourites.xml').write_text('old', encoding='utf-8')
            copy = setup_copy.save(user, store, reserve=0)['copy']
            state = lambda: {str(f.relative_to(copy)): (hashlib.sha256(f.read_bytes()).hexdigest(), f.stat().st_mtime_ns) for f in Path(copy).rglob('*') if f.is_file()}
            whole = state()
            Path(user, 'favourites.xml').write_text('new', encoding='utf-8')
            for running, want in ((True, 'nocopy'), (False, 'back')):      # once it cannot be loaded, once it can
                ops = Ops()
                ops.load = lambda where: setup_copy.put_back(where, user, lambda: running, reserve=0)['ok']
                one = self.make(ops, s.Afterwards, {'build': 300, 'to': '1.6', 'copy': copy, 'went_back': True}, 'Version 1.5')
                one.press(s.COPY_REPORT)
                one.press(s.COPY_TRY)
                self.assertEqual((self.props['up.state'], state()), (want, whole))
                one.press(s.COPY_LEAVE if running else s.BACK_CLOSE)
                self.assertEqual((self.closed, state()), ([True], whole))
            self.assertEqual(Path(user, 'favourites.xml').read_text(encoding='utf-8'), 'old')


class TheCopyCanBeStopped(unittest.TestCase):
    def test_progress_counts_and_true_leaves_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            user, store = os.path.join(tmp, 'userdata'), os.path.join(tmp, 'copies')
            os.makedirs(user)
            for n in range(3):
                Path(user, '%d.xml' % n).write_bytes(b'x' * 10)
            seen = []
            self.assertTrue(setup_copy.save(user, store, reserve=0, progress=lambda done, total: seen.append((done, total)))['ok'])
            self.assertEqual(seen, [(0, 30), (10, 30), (20, 30)])
            before = os.listdir(store)
            self.assertEqual(setup_copy.save(user, store, reserve=0, progress=lambda done, total: done > 5), {'ok': False, 'error': 'stopped'})
            self.assertEqual(os.listdir(store), before)


class ThePage(unittest.TestCase):
    def setUp(self):
        self.root = ElementTree.fromstring(page.xml().split('?>', 1)[1])

    def test_ids_and_states_are_the_same_on_both_sides(self):
        ids = {int(c.get('id')) for c in self.root.iter('control') if c.get('id')}
        buttons = {c.get('id'): c for c in self.root.iter('control') if c.get('type') == 'button'}
        for state, first in s.FIRST.items():
            if not first:
                continue
            self.assertIn(first, ids)
            if first != s.LEAVE:
                self.assertIn(state, ' '.join(v.text for v in buttons[str(first)].findall('visible')))
        self.assertEqual((page.BAR, page.CANCEL), (s.BAR, s.STOP))
        self.assertTrue({s.ROOM_CLOSE, s.BACK_CLOSE, s.COPY_REPORT, s.COPY_LEAVE, s.BAR} <= ids)
        self.assertEqual({page.SAVING, page.FETCHING} | set(page.CARDS), {s.SAVING, s.FETCHING, s.CLOSING, s.NOROOM, s.BACK, s.NOCOPY})

    def test_every_property_is_cleared_between_cards(self):
        self.assertEqual(set(re.findall(r'Property\((up\.\w+)\)', page.xml())), set(s.KEYS))

    def test_the_cards_fit_and_stay_apart(self):
        for state in page.CARDS:
            spots = [int(e.text) for e in ElementTree.fromstring('<a>%s</a>' % page._card(state)).iter('top')]
            self.assertGreaterEqual(min(spots), page.TOP)
            self.assertLessEqual(max(spots) + page.BTN_H, 1060)

    def test_all_words_are_in_six_languages(self):
        fixed = [w for card in page.CARDS.values() for w in [card[4]] + ([card[5][1]] if card[5] else []) + [b[1] for b in card[6]]] + list(page.TITLES.values()) + list(page.READY_WORDS)
        fixed += re.findall(r"\bt\('([^']+)'\)", (BOOT / 'safe_update.py').read_text(encoding='utf-8'))
        for code in ('de_de', 'es_es', 'fr_fr', 'it_it', 'pt_pt'):
            text = (BOOT / ('resources/language/resource.language.%s/strings.po' % code)).read_text(encoding='utf-8')
            for word in fixed:
                word = word.replace('\\u2026', '\u2026').replace('\\u00b7', '\u00b7')
                self.assertRegex(text, r'msgid "%s"\nmsgstr "[^"]' % re.escape(word), (code, word))

    def test_nothing_opens_it_yet(self):
        for name in ('service.py', 'updater.py'):
            self.assertNotRegex((BOOT / name).read_text(encoding='utf-8'), r'safe_update\.(?!started\()|IOSSafeUpdate')      # only the note that this build has started well


if __name__ == '__main__':
    unittest.main()
