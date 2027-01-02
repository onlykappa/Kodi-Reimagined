"""What a game page shows for its streams (approved mockup docs/design/sports-streams-mockups.html, 5 frames, 2026-12-05). Free of Kodi, so it is tested here.

Rows lead with what matters: the picture (1080p, a small HD for 720p and up), speed bars, then "214 watching". A value that is not known is left out of the row,
never made up. The bars are how fast the stream really loaded when it was measured (sports_source_check: seconds of video that arrived per second spent downloading), or full when the
stream was played and kept real time; they are never the stream's bitrate. A Mb/s figure is not shown at all: it is how heavily the video is encoded, not how fast it arrives,
and a 720p stream at 1.4 Mb/s plays perfectly (ISSUE-628). The watchers only where the source says so (sports_source_rank.viewers), the picture only from the measurement or the source's own claim. No source names, no language. Every stream is ranked together by what is best (sports_source_rank.rank), whichever
scraper or add-on it came from.

The big button: "Finding a good stream" (not pressable) until a stream that loaded at GOOD_RATIO times real time or more (or that was played and kept real time) is ready, then Play with that stream's line under it, switching to a better one
if one turns up before it is pressed. SLOW_AFTER seconds with nothing that fast: "Play anyway" and an orange note. Streams that can only be judged by playing them (The Crew, The
Loop) cannot be measured: they are listed with what is known and play after the measurable ones are done.
"""
import re

import sports_source_check as check
import sports_source_rank as rank_mod
from reimagined_words import t, thousands

GOOD_RATIO = 2.0                              # a stream that loaded at twice real time or more is "good": Play turns white for it
SPEED_BARS = ((4.0, 3), (2.0, 2), (0.01, 1))  # (load ratio at or above, bars lit): green 3 (4x real time and up), yellow 2 (2x to under 4x), red 1 (under 2x). One place for the thresholds.
SLOW_AFTER = 20                               # seconds after the first stream was found before "Play anyway"
SETTLE = SLOW_AFTER                           # (kept for sports_game's found_at note)
TOP = 3                                       # rows shown before "Show N more"
HD_FROM = 720                                 # the small HD mark from this picture height
FINDING, STILL_LOOKING = 'Finding sources\u2026', 'Still looking. New ones are added as they arrive.'   # Windows mockup, frames 1 to 3
SIZE_CHECKING, SIZE_UNKNOWN = 'Checking size\u2026', 'Size unknown'   # the Windows row title while the size is not known yet / when it cannot be measured
_HEIGHT = re.compile(r'^(\d{3,4})p$')


def played(result):
    """True for a stream that was played and kept real time (a check that opened it like a Play tap, or watched it through the local proxy)."""
    return bool((result or {}).get('played'))


def bars_for(result):
    """0 to 3 lit bars: full for a stream that was played and kept up, else from how fast it really loaded; 0 when it was not measured."""
    result = result or {}
    if result.get('state') not in (check.WORKING, check.SLOW):
        return 0
    if played(result):
        return 3
    ratio = float(result.get('ratio') or 0)
    for floor, bars in SPEED_BARS:
        if ratio >= floor:
            return bars
    return 0


def is_good(result):
    result = result or {}
    return result.get('state') == check.WORKING and (played(result) or float(result.get('ratio') or 0) >= GOOD_RATIO)


def _height(source, result):
    height = int((result or {}).get('height') or 0)
    if height:
        return height
    m = _HEIGHT.match(str(source.get('quality') or '').strip())
    return int(m.group(1)) if m else rank_mod.claimed_height(source)


def speed_text(result):
    """'6.1 Mb/s': how fast this stream really downloaded in the check (bytes over seconds on this phone's line). Nothing for a stream that was not measured by
    downloading it (never checked, or played: no number is made up for those)."""
    result = result or {}
    if result.get('state') not in (check.WORKING, check.SLOW) or played(result):
        return ''
    mbps = float(result.get('mbps') or 0)
    return '' if mbps <= 0 else ('%d Mb/s' % round(mbps) if mbps >= 20 else '%.1f Mb/s' % mbps)


def _meta(people, result=None):
    return ' · '.join(x for x in (speed_text(result), t('%s watching') % thousands(people) if people else '') if x)


def _line(row):
    """'1080p · 6.1 Mb/s · 214 watching' for under the big button: only what is known."""
    return ' · '.join(x for x in (row['title'] if row['height'] else '', row['meta']) if x)


def build(sources, results, now, found_at, checking, wanted, searching=False, expanded=False, records=None, finished=False, desktop=False):
    """Rows, the button above them and the order Play follows.

    sources: the game's sources. results: {source key: saved check result}. checking: a check is running now. wanted: this page checks at all (setting, Wi-Fi, the game is on or
    close). finished: the checker ran out of sources to look at. found_at: when sources first appeared (None while none). Returns a dict: action ('finding' | 'play' | 'slow' | ''),
    action_text, note, note_tone ('' | 'slow'), rows, order, shown, more, count, head, bar (0-10 tenths of the checks done), best (the row Play uses, or -1).
    desktop: the Windows page (approved docs/design/windows-sports-sources-mockups.html, only ever passed on Windows): every working or checked row is shown, the count is
    "N found" while checking and "N found · M work" after, the ones that did not start are summed up as "1 more did not start. Show it" (shown at the end, pill 'dead', when
    expanded), and no line under Play."""
    out = {'action': '', 'action_text': '', 'note': '', 'note_tone': '', 'rows': [], 'order': [], 'shown': [], 'more': '', 'count': '', 'head': '', 'bar': 0, 'best': -1}
    if not sources:
        if searching:
            out.update(action='finding', action_text=t('Finding a good stream'), note=t('Play turns on as soon as a good one is ready'), head=t('Looking…'), bar=1)
            if desktop:   # the Windows mockup's first frame: "Finding sources…" over the "Looking for sources" card (drawn by the page), nothing under the button
                out.update(action_text=FINDING, note='', head='')
        return out
    results = results or {}
    import sports_source_probe as probe_mod
    ordered, _moved = rank_mod.rank(sources, results, records)
    current = None
    rows, dead = [], []
    for s in ordered:
        key = check.source_key(s)
        result = results.get(key)
        state = (result or {}).get('state')
        if state == check.DEAD:
            if desktop:
                height = _height(s, result)
                dead.append({'source': s, 'title': '%dp' % height if height else t('Stream'), 'height': height, 'hd': height >= HD_FROM, 'bars': 0, 'speed': '', 'watch': '', 'meta': t('Did not start'),
                             'pill': 'dead', 'measured': False, 'good': False, 'slow': False})
            continue                                   # a stream that did not answer is not listed: nothing useful to show for it
        measurable = bool(wanted) and probe_mod.checkable(s)
        if state in (check.WORKING, check.SLOW) or not measurable:
            pill = 'ready'                             # measured, or one that can only be judged by playing it: listed with what is known
        elif current is None and checking:
            pill, current = 'checking', s
        else:
            pill = 'waiting'
        height = _height(s, result)
        rows.append({'source': s, 'title': '%dp' % height if height else t('Stream'), 'height': height, 'hd': height >= HD_FROM, 'bars': bars_for(result), 'speed': speed_text(result), 'watch': t('%s watching') % thousands(rank_mod.viewers(s)) if rank_mod.viewers(s) else '',
                     'meta': _meta(rank_mod.viewers(s), result), 'pill': pill, 'measured': bool(bars_for(result)), 'good': is_good(result), 'slow': state == check.SLOW})
    out['rows'], out['order'] = rows, [r['source'] for r in rows]
    if not rows:
        return out
    pending = 0 if (finished and not checking) else sum(1 for r in rows if r['pill'] in ('checking', 'waiting'))   # PC #134: a check that stops early (enough good ones) left 'N ready · M checking' for ever
    ready = sum(1 for r in rows if r['pill'] == 'ready')
    done = ready + len([1 for s in ordered if (results.get(check.source_key(s)) or {}).get('state') == check.DEAD])
    out['bar'] = 10 if not pending else int(round(10.0 * done / max(1, len(ordered))))
    out['head'] = (t('%d ready · %d checking') % (ready, pending)) if pending else t('%d found') % len(rows)
    best = rows[0]
    waited = (now - found_at) if found_at is not None else 0
    measured = [r for r in rows if r['measured']]
    unmeasured = [r for r in rows if r['pill'] == 'ready' and not r['measured']]
    good = next((r for r in rows if r['good']), None)   # the best-ranked stream that was measured fast enough: Play uses it, the filled button marks it
    if good is not None:
        best = good
        out.update(action='play', action_text=t('Play'), note=_line(best))
    elif pending and waited < SLOW_AFTER and not finished:
        note = t('Best so far %s, still looking') % _line(measured[0]) if measured else t('Play turns on as soon as a good one is ready')
        out.update(action='finding', action_text=t('Finding a good stream'), note=note)
    elif measured:
        best = measured[0]
        if best['slow']:
            out.update(action='slow', action_text=t('Play anyway'), note=t('Slow · %s, may buffer') % _line(best), note_tone='slow')
        else:     # loaded, but not by a wide margin: no claim that it will buffer
            out.update(action='slow', action_text=t('Play anyway'), note=_line(best))
    elif unmeasured:
        best = unmeasured[0]
        out.update(action='play', action_text=t('Play'), note=_line(best))
    else:
        out.update(action='finding', action_text=t('Finding a good stream'), note=t('Play turns on as soon as a good one is ready'))
    out['best'] = rows.index(best)
    out['shown'] = rows if expanded or len(rows) <= TOP else rows[:TOP]
    out['count'] = out['head']
    out['more'] = '' if len(rows) <= TOP else t('Show fewer') if expanded else t('Show %d more') % (len(rows) - TOP)
    if desktop:
        for row in rows + dead:   # PC #139: rows said "Stream"; every row is titled by its picture size, or says why it has none (approved Windows sources mockup)
            if not row['height']:
                row['title'] = SIZE_CHECKING if row['pill'] in ('checking', 'waiting') else SIZE_UNKNOWN
        found = len(rows) + len(dead)
        out['head'] = out['count'] = (t('%d found') % found) if pending else t('%d found · %d work') % (found, len(rows))
        out['shown'] = rows + (dead if expanded else [])
        out['rows'] = out['shown']                     # the page maps a tapped row to its source through these (a row that did not start opens its own sheet)
        out['more'] = '' if not dead else t('Hide the ones that did not start') if expanded else t('%d more did not start. Show it' if len(dead) == 1 else '%d more did not start. Show them') % len(dead)
        if out['action'] == 'play':
            out['note'] = ''                           # no speed line under Play: the rows say it
        elif out['action'] == 'finding':
            out.update(action_text=FINDING, note=STILL_LOOKING)
    return out
