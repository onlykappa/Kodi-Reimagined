"""The anticipated-episodes bell on a show page (mockup board G, docs/design/favourites-import-bell-mockups.html).

The bell shows only for a show with an episode still to come. Tapping it opens a sheet with two switches kept per show in
episode_watch's registry: Alert me (a notification when an episode comes out) and Add to downloads automatically.
This module is the pure part: reading TMDb's show record, the wording, and the switches. bell_service() watches the open
show page and sets the window properties the skin's bell reads; anticipated_bell.py is the sheet.
"""
import datetime
import json
import os
import time
import urllib.parse
import urllib.request
import web_name

import episode_watch as watch
from reimagined_words import day_month, t, tmdb as words_tmdb

TMDB = 'https://api.themoviedb.org/3'
TTL = 6 * 3600
PROP_TMDB = 'KodiIOS.Bell.Tmdb'      # the show the bell below is for
PROP_NEXT = 'KodiIOS.Bell.Next'      # "Next: Season 5 · Episode 1 · Fri 21 Nov"
PROP_ON = 'KodiIOS.Bell.On'          # 'true' when either switch is on (the bell is filled)
PROP_DOT = 'KodiIOS.Bell.Dot'        # 'true' when the show is followed (a switch is on) and an episode has still to come: the bell's red dot
ENDED = ('Ended', 'Canceled')
RETURNING = ('Returning Series', 'In Production', 'Planned')   # TMDb's own word for a show that is still going
PROP_WAIT = 'KodiIOS.Bell.Wait'      # 'true' while the Next line is the gold "announced, no date" one
OUT_DAYS, MAX_OUT = 30, 2           # the sheet's OUT NOW: episodes out in the last 30 days, the newest two
MAX_AHEAD = 6                        # episodes the sheet lists


def _day(value):
    try:
        return datetime.date.fromisoformat(str(value))
    except (ValueError, TypeError):
        return None


def upcoming(details, today=None):
    """{'season', 'episode', 'date'} for the next episode still to come, or None (then there is no bell).

    TMDb's next_episode_to_air first; otherwise a season announced with a future date counts as its episode 1."""
    today = today or datetime.date.today()
    if not isinstance(details, dict):
        return None
    nxt = details.get('next_episode_to_air')
    if isinstance(nxt, dict):
        day = _day(nxt.get('air_date'))
        if day and day >= today and isinstance(nxt.get('season_number'), int) and nxt.get('season_number') >= 1:
            return {'season': nxt['season_number'], 'episode': int(nxt.get('episode_number') or 1), 'date': day.isoformat()}
    future = []
    for row in details.get('seasons') or []:
        day = _day(row.get('air_date'))
        if day and day >= today and isinstance(row.get('season_number'), int) and row['season_number'] >= 1:
            future.append((day, row['season_number']))
    if future:
        day, number = min(future)
        return {'season': number, 'episode': 1, 'date': day.isoformat()}
    return None


def waiting(details, today=None):
    """{'season': n} for a show that is still going and has another season announced with no date and no episode yet (TMDb lists the season without an air date), else None.
    A show with something dated to come is `upcoming`, not waiting; an ended or cancelled show never is."""
    today = today or datetime.date.today()
    if not isinstance(details, dict) or upcoming(details, today) or str(details.get('status') or '') in ENDED:
        return None
    rows = [r for r in details.get('seasons') or [] if isinstance(r, dict) and isinstance(r.get('season_number'), int) and r['season_number'] >= 1]
    last = max([r['season_number'] for r in rows if _day(r.get('air_date')) and _day(r.get('air_date')) <= today] or [0])
    nxt = details.get('next_episode_to_air')
    if isinstance(nxt, dict) and isinstance(nxt.get('season_number'), int) and nxt['season_number'] >= 1 and not _day(nxt.get('air_date')):
        return {'season': nxt['season_number']}
    undated = [r['season_number'] for r in rows if not _day(r.get('air_date')) and r['season_number'] > last]
    if undated:
        return {'season': min(undated)}
    if str(details.get('status') or '') in RETURNING:   # still going, nothing dated and no new season listed: waiting for one (owner, 2026-11-29: FROM "should be getting another season" but TMDb lists none yet)
        return {'season': last + 1, 'idle': True}
    return None


def waiting_label(wait):
    """The line under Download on the show page."""
    return t('Season %s announced \u00b7 Date to be announced') % wait['season']


def waiting_texts(wait):
    """(title, body) of the sheet's card."""
    if wait.get('idle'):
        return (t('Waiting for a new season'), t('TMDb has no new season or episode for this show yet. Alert me tells you when one appears.'))
    return (t('Season %s is announced') % wait['season'],
            t('No episodes or release date are out yet. We check again every day and tell you the moment one appears.'))


def label(info):
    """'Next: Season 5 · Episode 1 · Fri 21 Nov'."""
    day = _day(info.get('date'))
    when = ' · %s %s' % (t(day.strftime('%a')), day_month(day)) if day else ''
    return t('Next: Season %s · Episode %s%s') % (info['season'], info['episode'], when)


def ahead(details, fetch_season, today=None, limit=MAX_AHEAD):
    """The episodes still to come, soonest first: [{'season', 'episode', 'date', 'name'}]. `fetch_season(n)` returns TMDb's season record (episodes with air dates); a season that has
    only a date (no episode list yet) counts as its episode 1. Never more than `limit`; [] when nothing is to come."""
    today = today or datetime.date.today()
    if not isinstance(details, dict):
        return []
    numbers = []
    nxt = details.get('next_episode_to_air')
    if isinstance(nxt, dict) and isinstance(nxt.get('season_number'), int) and nxt['season_number'] >= 1:
        numbers.append(nxt['season_number'])
    for row in details.get('seasons') or []:
        day = _day(row.get('air_date'))
        n = row.get('season_number')
        if day and day >= today and isinstance(n, int) and n >= 1 and n not in numbers:
            numbers.append(n)
    out = []
    for n in sorted(numbers)[:3]:
        try:
            record = fetch_season(n) or {}
        except Exception:
            record = {}
        found = 0
        for ep in record.get('episodes') or []:
            day = _day(ep.get('air_date'))
            if day and day >= today:
                out.append({'season': n, 'episode': int(ep.get('episode_number') or 0), 'date': day.isoformat(), 'name': str(ep.get('name') or '').strip()})
                found += 1
        if not found:   # an announced season with no episode list yet
            season = next((r for r in details.get('seasons') or [] if r.get('season_number') == n), {})
            day = _day(season.get('air_date')) or (_day(nxt.get('air_date')) if isinstance(nxt, dict) and nxt.get('season_number') == n else None)
            if day and day >= today:
                out.append({'season': n, 'episode': int((nxt or {}).get('episode_number') or 1) if isinstance(nxt, dict) and nxt.get('season_number') == n else 1,
                            'date': day.isoformat(), 'name': '', 'premiere': not (isinstance(nxt, dict) and nxt.get('season_number') == n)})
    out.sort(key=lambda e: (e['date'], e['season'], e['episode']))
    seen, unique = set(), []
    for e in out:
        key = (e['season'], e['episode'])
        if key not in seen:
            seen.add(key)
            unique.append(e)
    return unique[:limit]


def released(details, fetch_season, today=None, days=OUT_DAYS, limit=MAX_OUT):
    """The episodes that came out in the last `days` days, newest first: [{'season', 'episode', 'date', 'name', 'runtime'}]. Read from the season TMDb says the last episode belongs to;
    when that season's list does not answer, the last episode alone. [] when nothing recent is out."""
    today = today or datetime.date.today()
    if not isinstance(details, dict):
        return []
    last = details.get('last_episode_to_air')
    if not (isinstance(last, dict) and isinstance(last.get('season_number'), int) and last['season_number'] >= 1):
        return []
    def fresh(day):
        return bool(day) and day <= today and (today - day).days <= days
    out = []
    try:
        record = fetch_season(last['season_number']) or {}
    except Exception:
        record = {}
    for ep in record.get('episodes') or []:
        day = _day(ep.get('air_date'))
        if fresh(day) and isinstance(ep.get('episode_number'), int):
            out.append({'season': last['season_number'], 'episode': ep['episode_number'], 'date': day.isoformat(), 'name': str(ep.get('name') or '').strip(), 'runtime': ep.get('runtime') or 0})
    if not out and fresh(_day(last.get('air_date'))):
        out.append({'season': last['season_number'], 'episode': int(last.get('episode_number') or 1), 'date': last['air_date'], 'name': str(last.get('name') or '').strip(), 'runtime': last.get('runtime') or 0})
    out.sort(key=lambda e: (e['date'], e['season'], e['episode']), reverse=True)
    return out[:limit]


def out_key(episode):
    return '%s:%s' % (episode['season'], episode['episode'])


def out_rows(episodes, today=None):
    """The sheet's OUT NOW rows: [{'title': 'Season 3 \u00b7 Episode 2', 'sub': 'Out today \u00b7 51m', 'season', 'episode', 'key'}]."""
    today = today or datetime.date.today()
    rows = []
    for e in episodes:
        day = _day(e.get('date'))
        if not day:
            continue
        n = (today - day).days
        when = t('Out today') if n <= 0 else t('Out yesterday') if n == 1 else t('Out %d days ago') % n
        run = ' \u00b7 %dm' % e['runtime'] if e.get('runtime') else ''
        rows.append({'title': t('Season %s \u00b7 Episode %s') % (e['season'], e['episode']), 'sub': when + run, 'season': str(e['season']), 'episode': str(e['episode']), 'key': out_key(e)})
    return rows


SEEN = os.path.join('addon_data', 'service.kodi.ios.bootstrap', 'bell-seen.json')


def seen_keys(profile, tmdb):
    """The out episodes of this show the person has already looked at (the bell's red dot is for the others)."""
    try:
        with open(os.path.join(profile, SEEN), encoding='utf-8') as handle:
            return set((json.load(handle) or {}).get(str(tmdb)) or [])
    except (OSError, ValueError, AttributeError):
        return set()


def mark_seen(profile, tmdb, keys):
    """Remember these out episodes as looked at (the sheet opening does this); a write that fails only means the dot shows again."""
    path = os.path.join(profile, SEEN)
    try:
        try:
            with open(path, encoding='utf-8') as handle:
                data = json.load(handle) or {}
        except (OSError, ValueError):
            data = {}
        data[str(tmdb)] = sorted(set(data.get(str(tmdb)) or []) | set(keys))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        temporary = path + '.tmp'
        with open(temporary, 'w', encoding='utf-8') as handle:
            json.dump(data, handle)
        os.replace(temporary, path)
        return True
    except OSError:
        return False


def in_days(day, today=None):
    """'today', 'tomorrow', 'in 6 days' for the sheet's chip."""
    today = today or datetime.date.today()
    n = (day - today).days
    return t('today') if n <= 0 else t('tomorrow') if n == 1 else t('in %d days') % n


def sheet_rows(episodes, today=None):
    """The sheet's list rows: [{'day', 'month', 'title', 'sub', 'chip', 'soon'}] (title 'Season 3 \u00b7 Episode 1', sub 'Friday \u00b7 Pilot')."""
    today = today or datetime.date.today()
    out = []
    for e in episodes:
        day = _day(e.get('date'))
        if not day:
            continue
        name = (e.get('name') or '').strip()
        generic = not name or name.lower().startswith('episode ')
        title, sub = t('Season %s \u00b7 Episode %s') % (e['season'], e['episode']), t(day.strftime('%A')) + ('' if generic else ' \u00b7 ' + name)
        if e.get('premiere'):   # a season with a date and no episode list yet (mockup state 3)
            title, sub = t('Season %s premieres') % e['season'], t('Episode list not out yet')
        out.append({'day': '%02d' % day.day, 'month': t(day.strftime('%b'), 'month').upper(), 'title': title,
                    'sub': sub, 'chip': in_days(day, today), 'soon': 'true' if (day - today).days <= 7 else ''})
    return out


def switches(profile, tmdb):
    alert, auto = watch.option(profile, tmdb, 'alert'), watch.option(profile, tmdb, 'auto')
    return {'alert': alert, 'auto': auto, 'on': alert or auto}


def rows(state):
    """Rows for the choice sheet: tap a row to flip its switch."""
    def row(label_, detail, on):
        return {'label': label_, 'detail': detail, 'switch': bool(on)}   # G3: a real switch, no On/Off tag
    return [row(t('Alert me'), t('A notification when a new episode comes out'), state['alert']),
            row(t('Add to downloads automatically'), t('Searches and downloads each one when it airs'), state['auto'])]


EPISODE_HOUR = 9   # an air date has no time of day: the phone's notification comes at 9:00 that morning


def episode_ident(tmdb, episode):
    return 'ep-%s-%s-%s' % (tmdb, episode['season'], episode['episode'])


def schedule_alerts(tmdb, title, episodes, on, notifier=None, today=None):
    """Alert me as real iPhone notifications: each dated episode still to come is handed to iOS for 9:00 on its air date (it shows with Kodi closed); switching the alert off cancels them.
    `notifier` is native_notify (tests pass a fake). Returns how many were scheduled."""
    if notifier is None:
        import native_notify as notifier
    today = today or datetime.date.today()
    count = 0
    for e in episodes:
        day = _day(e.get('date'))
        if not day:
            continue
        ident = episode_ident(tmdb, e)
        if on and day >= today:
            when = notifier.morning(day, EPISODE_HOUR)
            if day == today and when <= time.time():
                continue   # today's morning has passed: the in-app alert covers it
            count += 1 if notifier.send(title or t('New episode'), t('Season %s \u00b7 Episode %s is out today.') % (e['season'], e['episode']), when, ident) else 0
        else:
            notifier.cancel(ident)
    return count


def flip(profile, tmdb, title, which, info, preference=None, now=None, waiting=False):
    """Flip one switch ('alert' or 'auto') for a show whose next episode is `info`. Returns the new switches."""
    now_on = not watch.option(profile, tmdb, which)
    watch.set_option(profile, tmdb, title, which, now_on, floor=(info['season'], info['episode']),
                     preference=preference if which == 'auto' else None, now=now, waiting=waiting)
    return switches(profile, tmdb)


def alert_text(show, episode):
    """(title, text) of the notification for an episode that came out."""
    if episode.get('dated'):   # a season that was announced with nothing dated now has a date
        day = _day(episode.get('air_date'))
        return show.get('title') or t('New season'), t('Season %s has a date: %s.') % (episode.get('season_number'), t(day.strftime('%a')) + ' ' + day_month(day) if day else t('to be announced'))
    name = (episode.get('name') or '').strip()
    where = t('Season %s · Episode %s') % (episode.get('season_number'), episode.get('episode_number'))
    return show.get('title') or t('New episode'), t('%s%s is out now.') % (where, ' (%s)' % name if name and not name.lower().startswith('episode ') else '')


def _read(url):
    with web_name.urlopen(url, timeout=8) as response:
        return response.read(2 * 1024 * 1024)


class Lookup:
    """TMDb show records for the bell, kept for six hours so opening a show page again costs nothing."""

    def __init__(self, key, clock=time.time, fetch=None, fetch_season=None):
        self.key, self.clock, self.cache, self.records, self.seasons = key, clock, {}, {}, {}
        self.fetch = fetch or self._fetch
        self.fetch_season = fetch_season or self._fetch_season

    def _fetch(self, tmdb):
        url = '%s/tv/%s?%s' % (TMDB, tmdb, urllib.parse.urlencode({'api_key': self.key}))
        return words_tmdb(_read, url)

    def upcoming(self, tmdb, today=None):
        tmdb = str(tmdb)
        hit = self.cache.get(tmdb)
        if hit and self.clock() - hit[0] < TTL:
            return hit[1]
        details = self.fetch(tmdb)
        self.records[tmdb] = details
        info = upcoming(details, today)
        self.cache[tmdb] = (self.clock(), info)
        return info

    def _season(self, tmdb, n):
        kept = self.seasons.get((tmdb, n))
        if kept and self.clock() - kept[0] < TTL:
            return kept[1]
        record = self.fetch_season(tmdb, n)
        self.seasons[(tmdb, n)] = (self.clock(), record)
        return record

    def released(self, tmdb, today=None):
        """The episodes out in the last 30 days (newest two), [] when none."""
        tmdb = str(tmdb)
        self.upcoming(tmdb, today)
        return released(self.records.get(tmdb), lambda n: self._season(tmdb, n), today)

    def waiting(self, tmdb, today=None):
        """{'season': n} while the show has a season announced with nothing dated yet (see `waiting`), else None."""
        tmdb = str(tmdb)
        self.upcoming(tmdb, today)
        return waiting(self.records.get(tmdb), today)

    def episodes(self, tmdb, today=None):
        """The episodes still to come ([] when none); one more TMDb read per season the sheet lists, kept with the show's record."""
        tmdb = str(tmdb)
        self.upcoming(tmdb, today)
        details = self.records.get(tmdb)
        if details is None:
            return []
        def season(n):
            kept = self.seasons.get((tmdb, n))
            if kept and self.clock() - kept[0] < TTL:
                return kept[1]
            record = self.fetch_season(tmdb, n)
            self.seasons[(tmdb, n)] = (self.clock(), record)
            return record
        return ahead(details, season, today)

    def _fetch_season(self, tmdb, number):
        url = '%s/tv/%s/season/%s?%s' % (TMDB, tmdb, number, urllib.parse.urlencode({'api_key': self.key}))
        return words_tmdb(_read, url)


def bell_service(monitor, profile, window, getinfo, key_source, log=lambda *a, **k: None):
    """Keep the bell's window properties right for the show page that is open. `getinfo(label)` reads Kodi infolabels.
    A failed lookup only hides the bell: nothing else depends on it."""
    lookup = None
    shown = None
    while not monitor.waitForAbort(1.0):
        tmdb = (getinfo('Container(50).ListItem.Property(tvshow.tmdb_id)') or '').strip()
        content = getinfo('Container.Content')
        if not tmdb and content in ('seasons', 'episodes'):   # a downloaded show: its TMDb id is a property of the folder (KodiIOS.ShowTmdb), on its seasons page and on its episodes page
            tmdb = (getinfo('Container.Property(KodiIOS.ShowTmdb)') or '').strip()
        elif content != 'seasons':
            tmdb = ''
        if tmdb == shown:
            continue
        shown = tmdb
        info = wait = None
        out = []
        if tmdb.isdigit():
            try:
                if lookup is None:
                    key = key_source()
                    lookup = Lookup(key) if key else None
                info = lookup.upcoming(tmdb) if lookup else None
                wait = None if info or not lookup else lookup.waiting(tmdb)
                out = lookup.released(tmdb) if lookup else []
            except Exception as error:
                log('bell_lookup_failed', error=type(error).__name__)
        on = bool(tmdb.isdigit() and switches(profile, tmdb)['on'])
        if tmdb:
            log('bell_state', tmdb=tmdb, upcoming=bool(info), waiting=bool(wait), idle=bool(wait and wait.get('idle')), out=len(out), tracked=on)   # why a show has a bell or not, for the next log
        fresh = on and any(out_key(e) not in seen_keys(profile, tmdb) for e in out)   # tracked, and something out the person has not looked at: the red dot
        if info or wait or (on and out):   # the bell: something to come, a season announced with no date, or (tracked) something out
            if info:
                window.setProperty(PROP_NEXT, label(info))
                window.clearProperty(PROP_WAIT)
            elif wait and wait.get('idle'):   # nothing announced: the bell only, no Next line
                window.clearProperty(PROP_NEXT)
                window.clearProperty(PROP_WAIT)
            elif wait:
                window.setProperty(PROP_NEXT, waiting_label(wait))
                window.setProperty(PROP_WAIT, 'true')
            else:
                window.clearProperty(PROP_NEXT)
                window.clearProperty(PROP_WAIT)
            window.setProperty(PROP_ON, 'true' if on else '')
            if fresh:
                window.setProperty(PROP_DOT, 'true')
            else:
                window.clearProperty(PROP_DOT)
            window.setProperty(PROP_TMDB, tmdb)
        else:
            for name in (PROP_TMDB, PROP_NEXT, PROP_ON, PROP_DOT, PROP_WAIT):
                window.clearProperty(name)
