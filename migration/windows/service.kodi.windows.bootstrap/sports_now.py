"""The game on the Playing on TV page (approved round 2, docs/design/windows-sports-now-mockups.html): the two teams side by side with their logos, each side's score, and in the
middle LIVE with the quarter and clock. The teams come from the game the Sports play started (sports_jet.remember_game); score and clock come from the same live score feed the
Sports page reads (sports_provider), asked again every few seconds. With no feed the line says just LIVE and the scores and clock are left out. Never raises."""
import json
import time

KEY = 'KodiIOS.SportsNowGame'
FRESH = 8 * 3600          # a remembered game older than this is not what is playing
EVERY = 4                 # seconds between feed reads


def recent(raw, now=None):
    """The remembered game dict from the Home property text, or None when there is none or it is old."""
    try:
        data = json.loads(raw or '{}')
        game = data.get('game')
        if isinstance(game, dict) and game.get('away') and game.get('home') and (now or time.time()) - float(data.get('at') or 0) < FRESH:
            return game
    except (ValueError, TypeError, AttributeError):
        pass
    return None


def team_name(team):
    team = team or {}
    return str(team.get('short') or team.get('name') or team.get('code') or '').strip()


def clock_text(text):
    """'Q4 · 1:03' -> 'Q4 1:03'; the feed's own wording otherwise (Half, Final...)."""
    return ' '.join(str(text or '').replace('·', ' ').split())


def static_props(game):
    away, home = game.get('away') or {}, game.get('home') or {}
    return {'pt.sport': '1', 'pt.s.away': team_name(away), 'pt.s.home': team_name(home),
            'pt.s.acode': str(away.get('code') or team_name(away))[:4].upper(), 'pt.s.hcode': str(home.get('code') or team_name(home))[:4].upper(),
            'pt.s.league': str(game.get('league') or ''), 'pt.s.alogo': '', 'pt.s.hlogo': '',
            'pt.s.ascore': '', 'pt.s.hscore': '', 'pt.s.clock': ''}


def live_props(game, games, now=None):
    """Score and clock for the page from the feed's live games (a list of dicts), matched by id, else by the two team names. Blank scores and clock when the game is not in the feed. The clock is
    the feed's own text counted down to this second while the game clock runs (sports_model.live_clock; the provider stamps clock_at and clock_running on every read), and it stops when the game
    clock stops (timeout, end of a period), so it follows ESPN instead of drifting and jumping back."""
    names = [str((game.get(s) or {}).get('name') or '').casefold() for s in ('away', 'home')]
    hit = None
    for known in games or []:
        if (game.get('id') and known.get('id') == game.get('id')) or [str((known.get(s) or {}).get('name') or '').casefold() for s in ('away', 'home')] == names:
            hit = known
            break
    if not hit:
        return {'pt.s.ascore': '', 'pt.s.hscore': '', 'pt.s.clock': ''}
    score = lambda side: '' if (hit.get(side) or {}).get('score') is None else str(hit[side]['score'])
    try:
        import sports_model
        text = sports_model.live_clock(hit, time.time() if now is None else now)
    except Exception:
        text = hit.get('clock')
    return {'pt.s.ascore': score('away'), 'pt.s.hscore': score('home'), 'pt.s.clock': clock_text(text),
            'pt.s.league': str(hit.get('league') or game.get('league') or '')}


def fetch_logos(game, profile, set_logo, log):
    """Both crests fetched at once; set_logo('alogo' or 'hlogo', file) the moment each is on disk."""
    import sports_opening
    urls = {side: sports_opening.crest_url(game.get(side) or {}) for side in ('away', 'home')}
    sports_opening.fetch_crests(profile, urls, lambda side, path: set_logo('alogo' if side == 'away' else 'hlogo', path), log)


def loop(game, show, running, log, get_games=None, wait=time.sleep, now=time.monotonic, clock=time.time):
    """Asks the live score feed again every EVERY seconds while running() and hands the props to show(); between reads the clock is recomputed every second (live_props counts it down while ESPN's
    clock runs). The read first asks the provider for a quick refresh of the leagues with a game on. A failed read keeps the last scores."""
    if get_games is None:
        def get_games():
            import sports_provider
            provider = sports_provider.get()
            try:
                provider.refresh()
            except Exception:
                pass
            return provider.live_games()
    said = False
    games = []
    next_read = 0.0
    while running():
        stamp = now()
        if stamp >= next_read:
            next_read = stamp + EVERY
            try:
                games = get_games()
            except Exception as error:
                if not said:
                    said = True
                    log('game card: feed unreadable (%s)' % type(error).__name__)
        try:
            props = live_props(game, games, clock())
            if not said:
                said = True
                log('game card: %s' % ('score and clock from the live feed' if props.get('pt.s.clock') or props.get('pt.s.ascore') else 'not in the live feed, just LIVE'))
            show(props)
        except Exception:
            pass
        for _ in range(4):
            if not running():
                return
            wait(0.25)
