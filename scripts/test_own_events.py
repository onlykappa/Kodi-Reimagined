"""Golf and F1 (one named event, no second team) are matched to a site's events by name, sport, time and session (owner, 2026-12-05)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'migration', 'bundled-bootstrap', 'resources', 'lib'))
import own_sources as o  # noqa: E402

NOW = 1_800_000_000


def f1(clock='Race', start=NOW):
    return {'id': 'espn:F1:1', 'league': 'F1', 'league_name': 'Formula 1', 'sport': 'Motorsport', 'state': 'live', 'title': 'Las Vegas Grand Prix',
            'away': {'name': 'Las Vegas Grand Prix'}, 'home': {'name': ''}, 'start': start, 'clock': clock}


def golf(start=NOW):
    return {'id': 'espn:PGA:9', 'league': 'PGA', 'league_name': 'PGA Tour', 'sport': 'Golf', 'state': 'live', 'title': 'The Sentry',
            'away': {'name': 'The Sentry'}, 'home': {'name': ''}, 'start': start, 'clock': 'Round 2'}


def ev(title, league='', start=NOW, **kw):
    return dict({'title': title, 'league': league, 'start': start, 'ref': 'r'}, **kw)


class Events(unittest.TestCase):
    def test_a_race_is_found_by_its_venue(self):
        self.assertEqual(len(o.pick(f1(), [ev('Formula 1: Las Vegas GP - Race', 'F1')], now=NOW)), 1)

    def test_another_venue_is_not_this_race(self):
        self.assertEqual(o.pick(f1(), [ev('Formula 1: Monza GP - Race', 'F1')], now=NOW), [])

    def test_a_practice_stream_is_not_offered_for_the_race(self):
        self.assertEqual(o.pick(f1('Race'), [ev('F1 Las Vegas Grand Prix Practice 2', 'F1')], now=NOW), [])
        self.assertEqual(len(o.pick(f1('Practice 2'), [ev('F1 Las Vegas Grand Prix Practice 2', 'F1')], now=NOW)), 1)

    def test_a_golf_tournament_is_found_by_name(self):
        self.assertEqual(len(o.pick(golf(), [ev('PGA Tour: The Sentry - Round 2', 'Golf')], now=NOW)), 1)
        self.assertEqual(o.pick(golf(), [ev('PGA Tour: The Masters - Round 2', 'Golf')], now=NOW), [])

    def test_an_old_or_far_event_is_not_matched(self):
        self.assertEqual(o.pick(golf(), [ev('PGA Tour: The Sentry', 'Golf', start=NOW - 9 * 86400)], now=NOW), [])

    def test_a_listing_with_no_time_matches_only_a_live_game(self):
        e = ev('F1 Las Vegas Grand Prix', 'F1', start=None, live_only=True)
        self.assertEqual(len(o.pick(f1(), [e], now=NOW)), 1)
        g = f1(); g['state'] = 'upcoming'
        self.assertEqual(o.pick(g, [e], now=NOW), [])

    def test_another_sport_with_the_same_word_is_not_matched(self):
        self.assertEqual(o.pick(f1(), [ev('Las Vegas Raiders vs Denver Broncos', 'NFL')], now=NOW), [])

    def test_a_tournament_on_its_third_day_is_still_live_but_not_after_a_week(self):
        e = [ev('PGA Tour: The Sentry - Round 3', 'Golf', start=NOW - 2 * 86400)]
        self.assertEqual(len(o.pick(golf(start=NOW - 2 * 86400), e, now=NOW)), 1)
        self.assertEqual(o.pick(golf(start=NOW - 9 * 86400), [ev('PGA Tour: The Sentry', 'Golf', start=NOW - 9 * 86400)], now=NOW), [])

    def test_a_race_a_day_away_is_not_searched_for_yet(self):
        g = f1(start=NOW + 30 * 3600); g['state'] = 'upcoming'
        self.assertEqual(o.pick(g, [ev('Formula 1: Las Vegas GP', 'F1', start=NOW + 30 * 3600)], now=NOW), [])

    def test_a_fight_listed_by_last_names_is_found(self):
        g = {'id': 'espn:UFC:3', 'league': 'UFC', 'sport': 'Combat sports', 'state': 'live', 'away': {'name': 'Israel Adesanya'}, 'home': {'name': 'Roman Kopylov'}, 'start': NOW}
        self.assertEqual(len(o.pick(g, [ev('UFC Fight Night: Adesanya vs. Kopylov', 'UFC', start=NOW + 3600)], now=NOW)), 1)
        self.assertEqual(len(o.pick(g, [ev('UFC Fight Night: Adesanya vs. Kopylov', 'UFC', start=None, live_only=True)], now=NOW)), 1)
        self.assertEqual(o.pick(g, [ev('UFC Fight Night: Smith vs. Jones', 'UFC', start=NOW)], now=NOW), [])
        self.assertEqual(o.pick(g, [ev('UFC Fight Night: Adesanya vs. Kopylov', 'UFC', start=NOW + 3 * 86400)], now=NOW), [])

    def test_team_games_still_match_by_two_teams(self):
        g = {'id': 'espn:NBA:5', 'league': 'NBA', 'sport': 'Basketball', 'state': 'live', 'away': {'name': 'Los Angeles Lakers'}, 'home': {'name': 'Boston Celtics'}, 'start': NOW}
        self.assertEqual(len(o.pick(g, [ev('Boston Celtics vs Los Angeles Lakers', 'NBA')], now=NOW)), 1)


if __name__ == '__main__':
    unittest.main()
