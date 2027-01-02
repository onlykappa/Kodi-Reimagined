"""The person page (board person-01): what it says, which titles it shows, the page itself, and Back one step at a time."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import threading
import time
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
import shared_files

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(shared_files.path(d)) for d in ('migration/windows/service.kodi.windows.bootstrap', 'migration/windows/ui', 'migration/bundled-bootstrap/resources/lib')]
import person_data as pd
import person_page as pp
import person as ui
import show
import title

MONTHS = 'January February March April May June July August September October November December'.split()
month = lambda n: MONTHS[n - 1]
same = lambda text, ctx='': text


def film(n, votes, order=0, date='2010-01-01', **more):
    return dict({'media_type': 'movie', 'id': n, 'title': 'Film %d' % n, 'release_date': date, 'vote_count': votes, 'order': order, 'character': 'Someone'}, **more)


def series(n, votes, date='2008-01-01', **more):
    return dict({'media_type': 'tv', 'id': n, 'name': 'Show %d' % n, 'first_air_date': date, 'vote_count': votes, 'character': 'Someone'}, **more)


class Facts(unittest.TestCase):
    def test_alive_dead_and_unknown(self):
        data = {'birthday': '1956-03-07', 'place_of_birth': 'Los Angeles, California, USA'}
        self.assertEqual(pd.facts('Actor', data, (2026, 12, 27), same, month), 'Actor  \u00b7  Born March 7, 1956 (age 70)  \u00b7  Los Angeles, California')
        self.assertIn('(age 69)', pd.facts('Actor', data, (2026, 3, 6), same, month))
        gone = pd.facts('Actor', {'birthday': '1930-03-07', 'deathday': '2004-05-02'}, (2026, 1, 1), same, month)
        self.assertEqual(gone, 'Actor  \u00b7  March 7, 1930 to May 2, 2004')
        self.assertEqual(pd.facts('Production Design', {'birthday': None, 'place_of_birth': None}, (2026, 1, 1), same, month), 'Production Design')

    def test_read_more_only_when_the_story_is_longer_than_four_lines(self):
        self.assertEqual(pd.lines('Short.'), 1)
        self.assertGreater(pd.lines('A life story that goes on and on. ' * 30), pd.STORY_LINES)

    def test_the_number_from_what_the_row_gave(self):
        self.assertEqual(pd.number('', '17419'), '17419')
        self.assertEqual(pd.number('', '', 'plugin://x/?info=details&tmdb_type=person&tmdb_id=17419&a=1'), '17419')
        self.assertEqual(pd.number('', 'x'), '')


class Titles(unittest.TestCase):
    def test_newest_first_each_once_and_no_date_last(self):
        data = {'combined_credits': {'cast': [film(1, 5, date='2001-01-01'), film(2, 5, date=''), film(3, 5, date='2020-01-01'), film(1, 5, date='2001-01-01')]}}
        self.assertEqual([r['id'] for r in pd.titles(data, False)], [3, 1, 2])

    def test_top_three(self):
        cast = [film(1, 100, order=1), film(2, 9000, order=7), film(3, 500, order=0), series(4, 8000), series(5, 7000), film(6, 9999, order=0, character='Self'),
                series(7, 9999, genre_ids=[10767]), film(8, 50, order=2)]
        rows = pd.titles({'combined_credits': {'cast': cast}}, False)
        top = pd.best(rows, False, lambda ident: {4: 0, 5: 12}.get(ident))
        self.assertEqual([(r['kind'], r['id']) for r in top], [('tv', 4), ('movie', 3), ('movie', 1)])       # 5th name or lower, as themselves and talk shows are out

    def test_crew_uses_what_they_worked_on(self):
        data = {'combined_credits': {'cast': [film(1, 9)], 'crew': [film(2, 5, character=None, job='Director'), film(3, 7, character=None, job='Editor')]}}
        rows = pd.titles(data, True)
        self.assertEqual([r['id'] for r in pd.best(rows, True, None)], [3, 2])
        self.assertEqual({r['part'] for r in rows}, {'Director', 'Editor'})

    def test_three_titles_or_fewer_is_one_row(self):
        rows = pd.titles({'combined_credits': {'cast': [film(1, 1), series(2, 1)]}}, False)
        self.assertEqual({k: len(v) for k, v in pd.layout(rows, []).items()}, {'worked': 2, 'best': 0, 'films': 0, 'shows': 0})


class Loading(unittest.TestCase):
    def data(self, get, crew=False):
        return pp.Data('9', 'Name', 'photo', 'Costume' if crew else 'Walter White', crew, get, same, month, (2026, 12, 27), 'en')

    def test_no_internet_keeps_name_and_photo(self):
        def get(path, query):
            raise OSError('no internet')
        data = self.data(get)
        data.load()
        self.assertTrue(data.failed and data.ready.is_set())
        self.assertEqual((data.name, data.photo), ('Name', 'photo'))

    def test_one_failing_show_or_logo_does_not_spoil_the_page(self):
        def get(path, query):
            if path.startswith('/person/'):
                return {'name': 'Full Name', 'biography': '', 'combined_credits': {'cast': [film(n, n) for n in range(1, 4)] + [series(4, 99)]}}
            raise OSError('no')
        data = self.data(get)
        data.load()
        self.assertFalse(data.failed)
        self.assertEqual([r['id'] for r in data.rows['best']], [3, 2, 1])
        self.assertEqual((data.props['none'], data.props['more'], data.props['story']), ('1', '', 'No life story available yet.'))
        self.assertTrue(data.props['facts'].startswith('Actor'))

    def test_crew_are_named_by_their_job(self):
        data = self.data(lambda path, query: {'biography': 'x', 'combined_credits': {}}, crew=True)
        data.load()
        self.assertEqual(data.props['facts'], 'Costume')


class World:
    """One Kodi for several scripts: windows as a stack, the film page, the person pages. Pages are answered from `plan`; opening something runs the next script."""

    def __init__(self, window=('videos', 'show-A')):
        self.home, self.window, self.film_open, self.log, self.modal, self.lock = {}, window, None, [], 0, threading.RLock()

    def kodi(self, name, plan, inside=None):
        return FakeKodi(self, name, list(plan), inside or {})


class FakeKodi:
    def __init__(self, world, name, plan, inside):
        self.world, self.name, self.plan, self.inside = world, name, plan, inside

    now = staticmethod(time.time)

    def token(self):
        return self.name

    def get(self, key):
        return self.world.home.get(key, '')

    def set(self, key, value):
        self.world.home[key] = value

    def sleep(self, seconds):
        time.sleep(seconds / 60)
        return False

    def place(self):
        return self.world.window

    def busy(self):
        return self.world.modal > 0

    def page(self):
        self.world.modal += 1
        self.world.log.append('person ' + self.name)
        time.sleep(.02)
        self.world.modal -= 1
        return self.plan.pop(0) if self.plan else None

    def close_film(self):
        self.world.log.append('close film %s' % self.world.film_open)
        self.world.film_open = None

    def film(self, ident):
        assert self.world.film_open is None, 'two film pages at once'
        self.world.film_open = ident
        self.world.modal += 1
        self.world.log.append('film %s' % ident)
        inner = self.inside.get(ident)
        thread = threading.Thread(target=inner) if inner else None
        if thread:
            thread.start()
        while thread and thread.is_alive() and self.world.film_open == ident:
            time.sleep(.002)
        time.sleep(.01)
        if self.world.film_open == ident:
            self.world.film_open = None
        self.world.modal -= 1

    def film_again(self, under):
        self.world.log.append('again')
        self.film(under['id'])

    def show(self, ident):
        self.world.log.append('show %s' % ident)
        origin, self.world.window = self.world.window, ('videos', 'x?tmdb_id=%s' % ident)
        after = self.inside.get(ident, origin)
        threading.Timer(.08, lambda: setattr(self.world, 'window', after)).start()


class Back(unittest.TestCase):
    def test_a_film_and_back_twice(self):
        w = World()
        pp.Walk(w.kodi('P', [('movie', '1')])).run()
        self.assertEqual(w.log, ['person P', 'film 1', 'person P'])
        self.assertEqual(w.home[pp.HOLD], '')

    def test_from_a_film_page_to_a_person_to_a_film_to_a_person_and_all_the_way_back(self):
        w = World()
        inner = lambda: pp.Walk(w.kodi('Q', [('movie', '3')]), {'id': '2'}).run()
        w.film_open = '1'
        pp.Walk(w.kodi('P', [('movie', '2')], {'2': inner}), {'id': '1'}).run()
        self.assertEqual(w.log, ['person P', 'close film 1', 'film 2', 'person Q', 'close film 2', 'film 3', 'person Q', 'again', 'film 2', 'person P', 'again', 'film 1'])

    def test_a_show_and_back_from_the_videos_window_and_from_home(self):
        for origin in (('videos', 'show-A'), ('10000', '')):
            w = World(origin)
            pp.Walk(w.kodi('P', [('tv', '7')])).run()
            self.assertEqual(w.log, ['person P', 'show 7', 'person P'])

    def test_someone_who_went_elsewhere_is_left_alone(self):
        w = World()
        pp.Walk(w.kodi('P', [('tv', '7')], {'7': ('10000', '')})).run()
        self.assertEqual(w.log, ['person P', 'show 7'])
        self.assertTrue(w.home[pp.GONE])


class Page(unittest.TestCase):
    def setUp(self):
        self.root = ET.fromstring(ui.page())
        self.by = {c.get('id'): c for c in self.root.iter('control') if c.get('id')}

    def test_the_boards_places(self):
        column = self.by[str(ui.COLUMN)]
        heights = [int(c.findtext('height')) for c in column.findall('control')]
        self.assertEqual([sum(heights[:n]) for n in (1, 2, 3)], [540, 1034, 1590])
        for ident, step, count in ((ui.BEST, 600, 3), (ui.FILMS, 257, 7), (ui.SHOWS, 257, 7), (ui.WORKED, 257, 7)):
            row = self.by[str(ident)]
            layout = row.find('focusedlayout')
            picture = layout.find('control')
            self.assertEqual((int(layout.get('width')), int(row.findtext('width'))), (step, step * count))
            self.assertEqual((int(row.findtext('left')) + int(picture.findtext('left')), int(row.findtext('top')) + int(picture.findtext('top'))), (72, 68))
            for part in layout.iter('control'):
                self.assertGreaterEqual(int(part.findtext('left')), 0)
                self.assertLessEqual(int(part.findtext('top')) + int(part.findtext('height')), int(layout.get('height')))

    def test_the_story_stands_still_on_four_whole_lines(self):
        box = next(c for c in self.root.iter('control') if c.get('type') == 'textbox' and c.findtext('font') == 'wd_pe_bio')
        self.assertEqual(box.findtext('autoscroll'), 'false')       # else the skin's default scrolls it, half lines top and bottom
        self.assertEqual(int(box.findtext('height')), 4 * 41)

    def test_the_arrow_key_pass_leaves_the_start_on_back(self):
        """Seen on the PC, 2026-12-28: it moved the start to the hidden cross of the "Read more" card, and Down stood still."""
        import dpad
        fixed = ET.fromstring(dpad.fix(ui.page(), ui.NAME) or ui.page())
        self.assertEqual(fixed.findtext('defaultcontrol'), str(ui.BACK))

    def test_every_key_goes_to_something_that_exists(self):
        for control in self.by.values():
            for tag in ('onup', 'ondown', 'onleft', 'onright'):
                for move in control.findall(tag):
                    self.assertIn(move.text, self.by, control.get('id'))

    def test_the_keys_reach_every_button(self):
        """Sir, 2026-12-27: the arrow keys must work everywhere."""
        reach, todo = set(), [str(ui.BACK)]
        while todo:
            at = todo.pop()
            if at not in reach:
                reach.add(at)
                todo += [m.text for tag in ('onup', 'ondown', 'onleft', 'onright') for m in self.by[at].findall(tag)]
        self.assertTrue({str(i) for i in (ui.BACK, ui.MORE, ui.BEST, ui.FILMS, ui.SHOWS, ui.WORKED)} <= reach)

    def test_people_open_the_page_from_both_kinds_of_page(self):
        for xml, ident in ((show.show_row(0, 'cast', 'Starring', '', ''), 5301), (title.row(1, 'crew', 'Crew', False, movie=True), 5202)):
            clicks = [c.text for c in ET.fromstring(xml).iter('onclick')]
            self.assertEqual(clicks[-1 if ident == 5202 else [i for i, c in enumerate(clicks) if 'person' in c][-1]], 'RunScript(service.kodi.windows.bootstrap,person)')
            self.assertTrue(any('Container(%d).ListItem.Label]' % ident in c for c in clicks))
        self.assertNotIn('person)', show.show_row(2, 'similar', 'More Like This', '', ''))


if __name__ == '__main__':
    unittest.main()
