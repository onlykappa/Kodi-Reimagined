"""Report a problem on a phone (approved board v1.5/mobile-13). Sir's rule first: the finished file has no mail address, no address of a device at home, no film title, no key, token or link.
Every sample here is made up. Nothing is sent, no site is asked, no real log is read."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import errno
import ast
import json
import re
import sys
import tempfile
import time
import types
import unittest
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from unittest import mock
import shared_files

ROOT = Path(__file__).resolve().parents[1]
BOOT = shared_files.BOOT
sys.path[:0] = [str(BOOT / 'resources/lib'), str(BOOT)]
import portrait
import report_page as runner
import report_phone_page as layout
import report_privacy as privacy
import report_rules as rules
import report_share
import settings_page

P = types.SimpleNamespace(**dict(vars(portrait), settings_page=settings_page))
TITLES = ('The Long Road', 'Amélie Zwei', 'Quorra', 'Mr. Pebble\u2019s Garden', '1917', 'Night: Part Two')
KEY = 'a1b2c3d4e5f6a7b8c9d0e1f2a3b4c5d6'
SAMPLES = {      # kind: (what must be gone, the words round it in a log)
    'mail': ('jo.bloggs@example.com', 'jo+tv@mail.example.co.uk', 'jo@localhost', 'jo%40example.com'),
    'home IPv4': ('192.168.1.20', '10.0.0.4:8009', '172.16.5.9', '127.0.0.1', '169.254.3.3', '192-168-1-20', '100.64.0.7'),
    'home IPv6': ('fe80::1', 'fe80::1c2d:3eff:fe4f:5a6b%en0', '[fd12:3456:789a::1]:8080', '::1', '2001:db8:0:0:1:2:3:4', '::ffff:192.168.1.9', 'host:fe80::9'),
    'home name': ('Living-Room.local', 'jos-iphone.local', 'nas.lan', 'router.home.arpa', 'tv.fritz.box:8080', 'a0:b1:c2:d3:e4:f5'),
    'link': ('https://site.example/watch?v=abc', 'http://192.168.1.2/The.Long.Road.mkv', 'magnet:?xt=urn:btih:' + KEY, 'plugin://plugin.video.x/?title=Quorra', 'smb://nas/films',
             'www.example.org/x', '//cdn.example.net/file', 'api.example.com', 'https%3A%2F%2Fsite.example%2Fx', 'rtsp://cam/1', 'stremio://x/y'),
    'key': (KEY, 'Bearer abc.def-123', 'api_key=xy12zz', 'token: 9f8e7d6c5b4', 'password = hunter2xyz', 'password=correcthorse', 'eyJhbGciOi.eyJzdWIiOi.c2lnbmF0dXJl', 'AbCdEf0123456789GhIjKl', 'using key 1a2b3c4'),
    'title': ('The Long Road', 'the.long.road.2019.1080p.mkv', 'the%20long%20road', 'TheLongRoad', 'THE LONG ROAD', 'the_long_road', 'Amelie Zwei', 'Am\u00e9lie Zwei', 'Ame\u0301lie Zwei', 'Quorra', 'Mr. Pebble\'s Garden',
              '1917', 'Night - Part Two', 'The\u200b Long Road'),
    'file': ('/var/mobile/Documents/Some Unknown Film.mkv', '/storage/emulated/0/Movies/Unknown.S01E02.mp4', 'C:\\Users\\Jo\\film.srt', 'Unknown.Film.2160p.BluRay', 'tt0111161', 'tmdb 278'),
}
OURS = ("def f(name):\n    xbmc.log('Kodi iOS Play on TV: opened %s in %.1f s' % (name, 2), xbmc.LOGINFO)\n    log(f'no source found for {name}')\n"
        "    diagnostics.event(write, 'player', 'first_frame', seconds=2)\n    log('Request to %s timed out' % name)\n    t('Living Room Songs')\n")


def phrases():
    with tempfile.TemporaryDirectory() as folder:
        (Path(folder) / 'made_up.py').write_text(OURS, encoding='utf-8')
        return privacy.Phrases.read([folder])


PHRASES = phrases()


def stamped(*messages, level='info'):
    return ''.join('2026-12-28 10:03:%02d.123 T:123    %s <general>: %s\n' % (n % 60, level, m) for n, m in enumerate(messages))


def report(this='', before='', about=('Kodi Reimagined 1.5 \u00b7 build 245', 'iOS 18.2 \u00b7 iPhone'), providers=(), titles=TITLES):
    return rules.make((before, this), about, list(providers), titles, PHRASES)


class NothingPrivate(unittest.TestCase):
    def absent(self, piece, text, kind):
        for part in {piece, piece.strip('[]'), piece.casefold()}:
            self.assertNotIn(part.casefold(), text.casefold(), kind)

    def test_every_kind_is_gone_from_the_finished_file(self):
        """In our own sentence, in Kodi's, alone, at the ends, twice, in quotes and brackets, and in a sentence the app does not know."""
        for kind, samples in SAMPLES.items():
            for piece in samples:
                log = stamped(*(m % {'x': piece} for m in ('Kodi iOS Play on TV: opened %(x)s in 2.0 s', 'no source found for %(x)s', '%(x)s Request to %(x)s timed out', 'Request to "%(x)s" timed out',
                                                          'Request to (%(x)s) timed out', 'CCurlFile::Open - <%(x)s> failed with code 404', '%(x)s', 'something else about %(x)s here')))
                text = report(log, log).text()
                self.absent(piece, text, kind)
                self.assertIn('no source found for', text)      # the sentence itself is kept
                self.assertIn('timed out', text)

    def test_the_last_look_finds_every_kind_by_itself(self):
        """faults() and finish() do not lean on the first step: a private word put into finished lines is found there too."""
        titles = privacy.Titles(TITLES)
        for kind, samples in SAMPLES.items():
            for piece in samples:
                for line in ('10:03:01 opened %s today' % piece, piece, '(%s)' % piece, 'x=%s' % piece if kind != 'title' else piece + '.'):
                    self.assertTrue(privacy.faults(line, titles), (kind, line))
                    lines, left = privacy.finish([line], titles)
                    self.assertTrue(left or not lines or privacy.MARK.search(lines[0]), (kind, line))
                    for text in lines:
                        self.assertEqual(privacy.faults(privacy.bare(text), titles), [])
                        self.absent(piece, privacy.bare(text), kind)

    def test_a_title_nobody_knows_is_gone_too(self):
        """Titles the phone has no list of (searched for, never kept) go because only known sentences stay."""
        log = stamped('Kodi iOS Play on TV: opened Some Unseen Picture in 2.0 s', 'no source found for up and away', 'no source found for 300', 'no source found for 2012',
                      'no source found for Living Room Songs', 'Request to Kodi iOS Some Unseen Picture timed out', 'Some Unseen Picture: no source found for it')
        text = report(log, titles=()).text()
        for piece in ('Unseen', 'Picture', 'up and', 'away', '300', '2012', 'Living Room', 'for it'):
            self.assertNotIn(piece, text)
        self.assertIn('opened in 2.0 s', text)

    def test_a_line_without_a_known_sentence_is_left_out_and_counted(self):
        text = report(stamped('Some Unseen Picture', 'no source found for x', 'hello there general')).text()
        self.assertIn('could not be checked: 2 lines', text)
        self.assertNotIn('hello', text)

    def test_a_line_said_again_and_again_leaves_room_for_the_others(self):
        """A PC, 2026-12-31: 601 of 1078 lines said "not found."."""
        row = lambda second, text: '2026-12-31 08:%02d:%02d.000 T:1    info <general>: %s' % (second // 60, second % 60, text)
        text = '\n'.join([row(0, 'Starting Kodi')] + [row(n, 'EXCEPTION Thrown in %d ms' % n) for n in range(1, 1200)] + [row(1201, 'Out of memory'), row(1202, 'Out of memory')])
        lines, left = privacy.log_lines(text, PHRASES)
        self.assertEqual((len(lines), left), (5, 0))
        self.assertEqual([privacy.bare(x) for x in (lines[0], lines[2], lines[3])], ['08:00:00 Starting Kodi', '08:19:59 EXCEPTION Thrown (1199 times)', '08:20:01 Out of memory'])
        self.assertEqual(privacy.finish(lines, privacy.Titles())[1], 0)

    def test_the_sentences_are_read_one_time(self):
        import threading
        asked = []

        def read():
            asked.append(1)
            time.sleep(0.05)
            if len(asked) == 1:
                raise OSError('a disk that is busy')
            return 'sentences'
        get = privacy.once(read)
        self.assertRaises(OSError, get)      # a failed reading is not kept
        got = []
        threads = [threading.Thread(target=lambda: got.append(get())) for _ in range(5)]
        [x.start() for x in threads], [x.join() for x in threads]
        self.assertEqual((got, len(asked)), (['sentences'] * 5, 2))

    def test_lines_that_run_on_and_errors(self):
        log = stamped('EXCEPTION Thrown (PythonToCppException) : -->Python callback/script returned the following error<--', level='error') + (
            " - NOTE: IGNORING THIS CAN LEAD TO MEMORY LEAKS!\nError Type: <class 'ValueError'>\nError Contents: bad file The Long Road\nTraceback (most recent call last):\n"
            '  File "/var/mobile/x/made_up.py", line 12, in run\n    play("Quorra")\n  File "/var/mobile/The Long Road.py", line 3, in run\nurllib.error.URLError: <jo@example.com>\n')
        text = report(log).text()
        self.assertIn('10:03:00 error: EXCEPTION Thrown', text)
        self.assertIn('    ValueError', text)
        self.assertIn('    in made_up.py, line 12', text)
        self.assertIn('    URLError', text)
        for piece in ('Long Road', 'Quorra', 'example', '/var'):
            self.assertNotIn(piece, text)

    def test_the_apps_own_records_keep_only_plain_facts(self):
        record = {'component': 'player', 'event': 'first_frame', 'seconds': 2, 'title': 'Quorra', 'reason': 'Some Unseen Picture', 'tmdb': 278, 'launch': KEY, 'show': 'up'}
        text = report(stamped('Kodi iOS diagnostic ' + json.dumps(record), 'Kodi iOS Play on TV: ' + json.dumps(record))).text()
        self.assertNotIn('Quorra', text)
        self.assertNotIn('278', text)
        self.assertNotIn(KEY, text)

    def test_a_bare_number_stays_only_in_a_known_place(self):
        """A sign-in code, a pairing code and a phone number look like any other number."""
        words = privacy.Phrases(('Opening stream', 'failed with code', 'started in', 'Kodi iOS build'), (), ())
        for secret in ('1234-5678', '123456', '1234', '+49 170 1234567', '(555) 010-9999', '555 0199', '12 34 56'):
            for sentence in ('Opening stream %s', 'failed with code %s-1', 'Opening stream 3 s %s', '%s Opening stream'):
                said = privacy.rebuild(sentence % secret, words)
                self.assertIsNone(re.search(r'\d{2,}', said), (sentence % secret, said))
        self.assertEqual(privacy.rebuild('failed with code 28', words), 'failed with code 28')
        self.assertEqual(privacy.rebuild('started in 2.4 s', words), 'started in 2.4 s')
        self.assertEqual(privacy.rebuild('Kodi iOS build 1379', words), 'Kodi iOS build 1379')
        said = privacy.rebuild('Opening stream ' + json.dumps({'code': 123456, 'status': 403}), words)
        self.assertNotIn('123456', said)
        self.assertIn('status=403', said)

    def test_a_page_of_ours_keeps_its_name_and_nothing_else_does(self):
        """Which page was open says most about a fault; it is only kept when a file of ours has that name."""
        words = privacy.Phrases(('Kodi iOS diagnostic',), ('open',), ('saved_links_page.py',))
        said = lambda page: privacy.rebuild('Kodi iOS diagnostic ' + json.dumps({'event': 'open', 'page': page}), words)
        self.assertIn('page=saved_links_page', said('saved_links_page'))
        self.assertNotIn('page', said('quorra'))

    def test_other_ways_in(self):
        """The version lines and the providers' names pass the same look."""
        made = report(about=['Kodi Reimagined 1.5', 'iOS 18.2 on Jos-iPhone.local'], providers=[('Rutor', 'Did not answer'), ('jo@example.com', 'Did not answer'), ('Quorra shop', 'Refused this phone')])
        text = made.text()
        self.assertIn('Rutor: Did not answer', text)
        for piece in ('.local', 'jo@', 'Quorra'):
            self.assertNotIn(piece, text)

    def test_a_mark_in_the_log_cannot_be_forged(self):
        self.assertNotIn('Quorra', report(stamped('no source found for \ue000title\ue001Quorra\ue000title\ue001')).text())

    def test_nothing_is_saved_shown_or_shared_when_the_last_look_finds_something(self):
        made = report(stamped('no source found for x'))
        made.sections[1][1].append('10:05:00 opened Quorra')
        with tempfile.TemporaryDirectory() as folder:
            for work in (made.text, lambda: rules.save(made, folder), lambda: rules.view(made, 900, 30)):
                with self.assertRaises(rules.Unclean) as said:
                    work()
                self.assertNotIn('Quorra', str(said.exception))      # the error names the kind, not the word
            self.assertEqual(list(Path(folder).iterdir()), [])

    def test_plain_words_are_kept(self):
        titles = privacy.Titles(TITLES)
        for line in ('10:03:01 CCurlFile::Open failed with code 403', 'Kodi Reimagined 1.5 \u00b7 build 245', 'iOS 18.2.1 \u00b7 iPhone', 'Torlock: Refused this phone', '10:03:01 opened in 2.0 s (12.5 MB/s)',
                     'in made_up.py, line 1200', 'quorra', 'No source for the test title', '111477: Refused this phone', 'component=player event=first_frame seconds=2'):
            self.assertEqual(privacy.faults(line, titles), [], line)

    def test_reading_only_the_log_calls_finds_what_reading_everything_finds(self):
        """All files parsed whole took 20 s on a PC (2026-12-30). A part of our real files, and the odd ways to write a call."""
        odd = r"""
def log(text='not a call (', level=1): pass
class EventLog(object): pass
# log('a comment is no call at all')
note = "log('text in a string is no call')"
log ('Opening the first page (%s' % len('of ( many'), level=note('second sentence here'))
xbmc.log('''Three quotes ) stand
around this one''' + ")" + r'raw text stays \\')   # and log(
trace(['list of words', {'some key': (f'made of {len(note)} pieces', b'x')}], *more, **{'extra words': 1})
log('said before').debug('said after that')
self.write_event(
    'on its own line',
)
"""
        words = lambda calls: sorted(w.value for c in calls for part in list(c.args) + [k.value for k in c.keywords] for w in ast.walk(part) if isinstance(w, ast.Constant) and isinstance(w.value, str))
        self.assertIn('second sentence here', words(privacy._calls(odd)))
        for source in [odd] + [p.read_text(encoding='utf-8') for p in sorted(BOOT.rglob('*.py'))[::7]]:
            self.assertEqual(sorted(set(words(privacy._calls(source)))), sorted(set(words(privacy._whole(source)))))

    def test_the_apps_own_code_has_no_private_word_in_its_sentences(self):
        """The sentences read from the real code: none of them is one of the kinds."""
        found = privacy.Phrases.read([str(BOOT)])
        rows = [phrase for group in found.first.values() for phrase, _ in group]
        self.assertGreater(len(rows), 800)
        tests = privacy.Titles(rules.known_titles(tempfile.gettempdir() + '/not-there'))
        self.assertEqual([p for p in rows if privacy.risky(p) or tests.spans(p)], [])


class TheFile(unittest.TestCase):
    def test_what_is_in_it(self):
        text = report(stamped('no source found for x'), stamped('Request to x timed out', level='warning'), providers=[('Torlock', 'Refused this phone')]).text()
        spots = [text.index(name) for name in rules.SECTIONS]
        self.assertEqual(spots, sorted(spots))
        self.assertIn('10:03:00 warning: Request to timed out', text)
        self.assertIn('Torlock: Refused this phone', text)
        self.assertIn('None are failing right now', report().text())
        self.assertIn('it could not be read', report().text())      # no log there: said, not hidden
        self.assertNotRegex(text, '[\ue000\ue001]')

    def test_it_is_saved_under_a_free_name(self):
        made = report(stamped('no source found for x'))
        with tempfile.TemporaryDirectory() as folder:
            where = _os.path.join(folder, 'Kodi reports')
            one, two = rules.save(made, where, 1798452000), rules.save(made, where, 1798452000)
            self.assertRegex(_os.path.basename(one), r'^kodi-report-2026-12-2\d\.zip$')
            self.assertTrue(two.endswith('-2.zip'))
            self.assertEqual(sorted(_os.listdir(where)), sorted(map(_os.path.basename, (one, two))))
            with zipfile.ZipFile(one) as pack:
                self.assertEqual(pack.namelist(), ['kodi-report.txt'])
            self.assertEqual(rules.inside(one), made.text())

    def test_no_room_leaves_nothing_behind(self):
        with tempfile.TemporaryDirectory() as folder:
            with mock.patch.object(rules.zipfile.ZipFile, 'writestr', side_effect=OSError(errno.ENOSPC, 'full')), self.assertRaises(OSError) as said:
                rules.save(report(), folder)
            self.assertEqual(_os.listdir(folder), [])
        self.assertEqual(rules.why(said.exception), ('There is no room left on this phone.', 'Free some space, then try again.'))
        self.assertEqual(rules.why(PermissionError(13, 'no'))[0], 'Kodi may not use the folder.')
        self.assertEqual(rules.why(rules.Unclean())[0], 'Something private could not be taken out.')

    def test_the_folder_and_the_phone(self):
        self.assertEqual(rules.folder('/var/x/Documents/.kodi', False).replace('\\', '/'), '/var/x/Documents/Kodi reports')
        self.assertEqual(rules.folder('/data/x', True), '/storage/emulated/0/Download/Kodi reports')
        self.assertEqual((rules.place(False), rules.place(True)), ('Files \u203a Kodi \u203a Kodi reports', 'Downloads \u203a Kodi reports'))
        self.assertEqual(rules.system_line('iOS 18.2 (kernel: Darwin 24.2.0)', False, 'iPhone15,2'), 'iOS 18.2 \u00b7 iPhone')
        self.assertEqual(rules.system_line('Jo\u2019s phone, Android 15 API level 35', True), 'Android 15 \u00b7 phone')
        self.assertEqual(rules.system_line('', False, 'iPad13,1'), 'iPad')

    def test_failing_providers(self):
        row = lambda name, state, **more: dict({'name': name, 'state': state, 'off': False, 'record': {}}, **more)
        self.assertEqual(rules.failing([row('Torlock', 'blocked'), row('Rutor', 'broken'), row('Off', 'blocked', off=True), row('Fine', 'working'), row('New', 'unchecked'), row('Rest', 'resting'),
                                        row('Site.to', 'failed', record={'verdict': 'no-answer'})]),
                         [('Torlock', 'Refused this phone'), ('Rutor', 'No source for the test title'), ('Site', 'Did not answer')])

    def test_the_titles_the_phone_knows(self):
        with tempfile.TemporaryDirectory() as profile:
            folder = Path(profile) / 'addon_data/service.kodi.ios.bootstrap/deep'
            folder.mkdir(parents=True)
            (folder / 'a.json').write_text(json.dumps({'rows': [{'title': 'Quorra', 'name': 'Rutor', 'more': {'showtitle': 'Night: Part Two'}}]}), encoding='utf-8')
            (folder / 'b.json').write_text('{broken', encoding='utf-8')
            ask = lambda text: json.dumps({'result': {'movies': [{'title': 'From Library', 'label': 'x'}]}} if 'GetMovies' in text else {'error': {}})
            found = rules.known_titles(profile, ask)
        self.assertTrue({'Quorra', 'Night: Part Two', 'From Library', 'Heat'} <= found)
        self.assertNotIn('Rutor', found)

    def test_what_is_in_it_on_the_page(self):
        made = report(stamped('no source found for Quorra', 'Request to [http://x.example/] timed out'))
        rows = rules.view(made, 900, 30)
        labels = [r['label'] for r in rows]
        self.assertIn('10:03:00 no source found for [COLOR FF8E8E93]a title[/COLOR]', labels)
        self.assertTrue(any('an address' in x for x in labels))
        self.assertEqual([r['label'] for r in rows if r['kind'] == 'cap'], ['The log \u00b7 the run before', 'The log \u00b7 this run', 'The version', 'Failing providers'])
        for row in rows:
            self.assertLessEqual(rules.text_width(row['label'].replace('[COLOR FF8E8E93]', '').replace('[/COLOR]', ''), 30), 900)
        long = rules.wrapped('x' * 300 + ' end', 400, 30)
        self.assertEqual(''.join(long).replace('end', '').replace(' ', ''), 'x' * 300)


class Ops:
    android = False
    width = 900

    def __init__(self, folder, log):
        self.where, self.log_text, self.said, self.shared, self.answer, self.bad = folder, log, [], [], True, []

    def log(self, text): self.said.append(text)
    def logs(self): return '', self.log_text
    def about(self): return ['Kodi Reimagined 1.5', 'iOS 18.2 \u00b7 iPhone']
    def providers(self): return self.bad
    def failing(self): return bool(self.bad)
    def titles(self): return TITLES
    def phrases(self): return PHRASES
    def folder(self): return self.where
    def size(self, path): return _os.path.getsize(path)

    def share(self, path):
        self.shared.append(path)
        return self.answer


class ThePage(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.ops, self.props, self.rows, self.closed, self.words, self.work = Ops(self.folder.name, stamped('no source found for Quorra')), {}, [], [], [], []
        self.page = runner.Page(self.ops, lambda p: setattr(self, 'props', p), lambda r: setattr(self, 'rows', r), lambda: self.closed.append(1), lambda *a: self.words.append(a), self.work.append)
        self.page.draw()

    def made(self):
        self.page.press(layout.MAIN)
        self.work.pop()()
        self.page.draw()

    def test_from_the_page_to_the_file(self):
        self.assertEqual((self.props['rp.title'], self.props['rp.main'], self.props['rp.l2']), ('Report a problem', 'Make the file', 'None are failing right now'))
        self.page.press(layout.MAIN)
        self.assertEqual((self.props['rp.state'], self.props['rp.step'], _os.listdir(self.folder.name)), ('making', '0', []))
        self.work.pop()()
        self.assertTrue(self.page.draw())
        self.assertRegex(self.props['rp.line'], r'^kodi-report-\d{4}-\d\d-\d\d\.zip \u00b7 1 KB$')
        self.assertEqual((self.props['rp.head'], self.props['rp.place']), ('Saved', 'Files \u203a Kodi \u203a Kodi reports'))
        self.assertEqual(self.ops.shared, [])      # nothing goes anywhere by itself
        self.page.press(layout.SECOND)
        self.assertEqual((self.props['rp.state'], self.props['rp.title'], bool(self.rows)), ('inside', 'In the file', True))
        self.page.back()
        self.assertEqual((self.props['rp.state'], self.closed), ('saved', []))
        self.page.press(layout.MAIN)
        self.assertEqual(len(self.ops.shared), 1)
        self.assertEqual(self.words, [])
        self.page.back()
        self.assertEqual(self.closed, [1])

    def test_a_build_that_cannot_share_says_where_the_file_is(self):
        self.made()
        self.ops.answer = False
        self.page.press(layout.MAIN)
        self.assertIn('Files \u203a Kodi', self.words[0][0])
        self.page.press(layout.PLACE)
        self.assertEqual(len(self.words), 2)

    def test_a_changed_file_is_not_shared(self):
        self.made()
        with zipfile.ZipFile(self.page.work.path, 'w') as pack:
            pack.writestr('kodi-report.txt', 'opened Quorra')
        self.page.press(layout.MAIN)
        self.assertEqual((self.ops.shared, self.props['rp.state']), ([], 'failed'))

    def test_leaving_does_not_stop_it(self):
        self.page.press(layout.MAIN)
        self.page.back()
        self.assertEqual(self.closed, [1])
        self.work.pop()()
        self.assertEqual(len(_os.listdir(self.folder.name)), 1)

    def test_could_not_save_then_again(self):
        with mock.patch.object(rules.zipfile.ZipFile, 'writestr', side_effect=OSError(errno.ENOSPC, 'full')):
            self.made()
        self.assertEqual((self.props['rp.head'], self.props['rp.line'], self.props['rp.sent'], self.props['rp.second']),
                         ('Could not save the file', 'There is no room left on this phone.', 'Nothing was sent.', 'Close'))
        self.assertEqual(self.ops.said, ['Report a problem: not saved (OSError)'])
        self.made()
        self.assertEqual(self.props['rp.state'], 'saved')

    def test_the_words_of_each_phone(self):
        self.assertEqual(layout.words('start')['rp.l1'], 'Kodi Reimagined 1.5 and your iPhone')
        self.assertEqual(layout.words('start', android=True)['rp.l1'], 'Kodi Reimagined 1.5 and your iPhone')      # the Android copy's own words make it "your phone" (android_payload.py)
        for state in layout.STATES:
            said = ' '.join(layout.words(state, android=True).values()).replace('your iPhone', 'your phone')
            for word in ('iPhone', 'iOS', 'P2P', 'orrent', 'Elementum'):
                self.assertNotIn(word, said)


class Sharing(unittest.TestCase):
    def test_iphone(self):
        import native_open
        asked = []

        class Call:
            def __call__(self, path): asked.append(path); return 1
        self.addCleanup(native_open.use, None)
        native_open.use(types.SimpleNamespace(kodi_open_url=None))
        self.assertFalse(report_share.share(__file__, False))
        native_open.use(types.SimpleNamespace(kodi_share_file=Call()))
        self.assertTrue(report_share.share(__file__, False))
        self.assertEqual(asked, [__file__.encode()])
        self.assertFalse(report_share.share(__file__ + '.gone', False))

    def test_android(self):
        for answer, want in (('', False), ('failed', False), ('asked', True)):
            home, ran = {}, []
            window = types.SimpleNamespace(clearProperty=lambda k: home.pop(k, None), getProperty=lambda k: home.get(k, ''))
            xbmc = types.SimpleNamespace(sleep=lambda n: None, executebuiltin=lambda text: (ran.append(text), home.update({report_share.ANSWER: answer})))
            with mock.patch.dict(sys.modules, {'xbmc': xbmc, 'xbmcgui': types.SimpleNamespace(Window=lambda n: window)}):
                self.assertEqual(report_share.share(__file__, True), want)
            self.assertEqual(ran, ['ReimaginedShare("%s")' % __file__])


class TheDrawing(unittest.TestCase):
    def test_the_window(self):
        files = layout.files(P)
        root = ET.fromstring(files[P.FOLDER + '/' + layout.WINDOW])
        text = files[P.FOLDER + '/' + layout.WINDOW].decode()
        ids = [c.get('id') for c in root.iter('control') if c.get('id')]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertTrue({str(i) for i in (layout.BACK, layout.MAIN, layout.SECOND, layout.PLACE, layout.LIST)} <= set(ids))
        self.assertNotIn('!(', text)
        for key in layout.KEYS:      # every word that is set is drawn
            self.assertIn('Property(%s)' % key, text)

    def test_the_buttons_end_above_the_foot_of_a_home_button_phone(self):
        root = ET.fromstring(layout.page(P))
        ends = [int(a.get('end').split(',')[1]) for a in root.iter('animation') if a.get('effect') == 'slide' and 'rp.state' in (a.get('condition') or '')]
        self.assertEqual(len(ends), 3)
        self.assertLess(ends[0] + 128, 1920 - 60)
        self.assertLess(max(ends[1:]) + 2 * 128 + layout.GAP, 1920 - 60)


if __name__ == '__main__':
    unittest.main()
