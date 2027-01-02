"""What each source row on the game page says about the source (owner mockup, 2026-11-29: chips of the picture, a dot and a line of its track record, "Best" only from evidence).

All of it comes from what this phone has learned (sports_stream_health.Health: how often a source worked or failed, when, and the picture size, frame rate and bitrate Kodi reported once it
played). Nothing is guessed: a source that has not been played shows "Checked when played" and no measured chips; "Best" goes to one source that worked, with the best record and picture.
Free of Kodi, so it is tested here."""
import time

import sports_merge
import sports_stream_health as health_mod
from reimagined_words import say, t

GREEN, ORANGE, RED, GREY = 'green', 'orange', 'red', 'grey'
CHIP_KEYS = ('A', 'B', 'C')   # resolution, frame rate, bitrate: a row's chips keep that order


def ago_text(seconds):
    """'12 min ago' / '2 h ago' / 'yesterday' / '3 d ago' for the line under a source."""
    seconds = max(0, int(seconds))
    if seconds < 90:
        return t('just now')
    if seconds < 3600:
        return t('%d min ago') % (seconds // 60)
    if seconds < 86400:
        return t('%d h ago') % (seconds // 3600)
    if seconds < 2 * 86400:
        return t('yesterday')
    return t('%d d ago') % (seconds // 86400)


def check_heading(snap, running):
    """Beside "Sources": 'Checked 4 of 36' while it goes (or when it was left halfway), '3 best found' when it stopped with enough, '2 checked \u00b7 1 working' when every source
    was checked; None when there is nothing to say. Kept short: the line is about 22 letters wide."""
    if not snap or not snap.get('total'):
        return None
    if not snap.get('checked'):
        return t('Checked 0 of %d') % snap['total'] if running else None
    if snap.get('found', 0) >= snap.get('target', 3) and snap.get('finished'):
        return t('%d best found') % snap['found']
    if snap.get('finished'):
        return t('%d checked \u00b7 %d working') % (snap['checked'], snap['found'])
    return t('Checked %d of %d') % (snap['checked'], snap['total'])


def check_bar(snap, running):
    """(0-10, done): the progress bar is how many sources were checked out of all of them; it is full and green only when the check is finished (everything checked, or enough found)."""
    if not snap or not snap.get('total'):
        return '', ''
    if snap.get('finished'):
        return '10', 'true' if snap.get('found') else ''   # full, green only when something worked
    return str(max(0, min(10, int(round(10.0 * snap['checked'] / snap['total']))))), ''


def heading_text(searching, checked, now):
    """Beside "Sources": 'Checking…' while a search runs, then 'Based on past plays' (the rows say how each source did when it was played, not a test just now)."""
    if searching:
        return t('Checking…')
    return '' if checked is None else t('Based on past plays')


WHY_WORDS = {'stopped before picture': 'no picture appeared', 'timed out': 'too slow to start'}   # what the app logged, in words a person reads


def record(item, now=None):
    """(line, dot colour) from one source's record ({'ok','fail','ok_at','fail_at','why',...}); a source never played is 'Checked when played'.
    No "14 h ago" (owner, 2026-11-29): the count says it, and a failed last time says why."""
    item = item or {}
    worked, failed = int(item.get('ok') or 0), int(item.get('fail') or 0)
    total = worked + failed
    if not total:
        return t('Checked when played'), GREY
    last_ok, last_fail = float(item.get('ok_at') or 0), float(item.get('fail_at') or 0)
    if not failed:
        return t('Worked %d of %d') % (worked, total), GREEN
    if not worked:
        return t('Failed %d of %d') % (failed, total), RED
    if last_fail > last_ok:   # it has not worked since it last failed: say why
        why = str(item.get('why') or '').strip()
        why = say(WHY_WORDS.get(why, why))
        return t('Worked %d of %d%s') % (worked, total, ' \u00b7 ' + why if why else ''), ORANGE
    return t('Worked %d of %d') % (worked, total), (GREEN if worked / total >= .75 else ORANGE)


def chips(item, reported=''):
    """[(key, text, strong)]: 'A' the picture size ('1080p', measured, else what the add-on reports), 'B' '30 fps', 'C' '4.8 Mbps'. A size is strong (green) from 1080p up."""
    item = item or {}
    out = []
    height = int(item.get('height') or 0)
    if height:
        out.append(('A', '%dp' % height, height >= 1080))
    elif reported:
        text = str(reported).strip()
        out.append(('A', text, any(x in text.lower() for x in ('1080', '2160', '4k'))))
    if item.get('fps'):
        out.append(('B', '%d fps' % int(item['fps']), False))
    if item.get('kbps'):
        out.append(('C', '%.1f Mbps' % (float(item['kbps']) / 1000), False))
    return out


def check_line(result):
    """(line, dot colour) for a source the checker measured (sports_source_check), or None when it said nothing usable."""
    state = (result or {}).get('state')
    if state == 'working':
        return t('Working \u00b7 %.1f\u00d7 real time') % max(1.0, float(result.get('ratio') or 1.0)) if result.get('ratio') and result.get('ratio') != 1.0 else t('Working'), GREEN
    if state == 'slow':
        return t('Slow \u00b7 just under real time'), ORANGE
    if state == 'dead':
        return t('Not working \u00b7 %s') % say(str(result.get('why') or 'no video').strip() or 'no video'), RED
    return None


def sheet_rows(result, now=None):
    """The tap-a-source sheet (docs/design/source-check-mockups.html board 4): ('Checked 20 seconds ago', [(tone, label, value)] x4), tone ok / warn / bad / none.
    Found a stream, Playlist reads, Video arrives, Bitrate seen; what was not measured says '-' in grey."""
    now = time.time() if now is None else now
    state = (result or {}).get('state')
    if not result or state in (None, 'untested'):
        return t('Checked when you play it'), [('none', label, '\u2013') for label in (t('Found a stream'), t('Playlist reads'), t('Video arrives'), t('Bitrate seen'))]
    age = max(0, int(now - float(result.get('at') or now)))
    when = t('Checked %s') % (t('just now') if age < 5 else t('%d seconds ago') % age if age < 90 else ago_text(age))
    why = str(result.get('why') or 'no video').strip()
    height, fps, kbps, ratio = int(result.get('height') or 0), int(result.get('fps') or 0), float(result.get('kbps') or 0), float(result.get('ratio') or 0)
    if state == 'dead' and why == 'could not open':
        return when, [('bad', t('Found a stream'), t('could not open')), ('none', t('Playlist reads'), '\u2013'), ('none', t('Video arrives'), '\u2013'), ('none', t('Bitrate seen'), '\u2013')]
    found = ('ok', t('Found a stream'), '')
    playlist = ('ok', t('Playlist reads'), ' \u00b7 '.join(x for x in ('%dp' % height if height else '', '%d fps' % fps if fps else '') if x)) if height or fps else ('bad' if state == 'dead' else 'none', t('Playlist reads'), '\u2013')
    if state == 'working':
        arrives = ('ok', t('Video arrives'), t('%.1f\u00d7 real time') % ratio if ratio else t('yes'))
    elif state == 'slow':
        arrives = ('warn', t('Video arrives'), t('slower than real time'))
    else:
        arrives = ('bad', t('Video arrives'), say(why))
    rate = ('ok', t('Bitrate seen'), '%.1f Mbps' % (kbps / 1000)) if kbps else ('none', t('Bitrate seen'), '\u2013')
    return when, [found, playlist, arrives, rate]


def sheet_history(item, now=None):
    """The sheet of a source that is only judged when played (Crew, Loop): what this phone saw when it was played. None when it never was.
    ('From past plays', [(tone, label, value)] x4): how often it worked, the last play, the picture and the bitrate."""
    item = item or {}
    worked, failed = int(item.get('ok') or 0), int(item.get('fail') or 0)
    if not worked + failed:
        return None
    now = time.time() if now is None else now
    share = worked / (worked + failed)
    tone = 'ok' if share >= .75 else 'warn' if share >= .4 else 'bad'
    last_ok, last_fail = float(item.get('ok_at') or 0), float(item.get('fail_at') or 0)
    if last_fail > last_ok:
        why = say(WHY_WORDS.get(str(item.get('why') or '').strip(), str(item.get('why') or '').strip()))
        last = ('bad', t('Last play'), (t('failed \u00b7 ') + why) if why else t('failed'))
    else:
        last = ('ok', t('Last play'), t('worked \u00b7 ') + ago_text(now - last_ok) if last_ok else t('worked'))
    picture = ' \u00b7 '.join(x for x in ('%dp' % int(item['height']) if item.get('height') else '', '%d fps' % int(item['fps']) if item.get('fps') else '') if x)
    return t('From past plays'), [(tone, t('Worked'), t('%d of %d plays') % (worked, worked + failed)), last,
                               ('ok' if picture else 'none', t('Picture'), picture or '\u2013'),
                               ('ok' if item.get('kbps') else 'none', t('Bitrate seen'), '%.1f Mbps' % (float(item['kbps']) / 1000) if item.get('kbps') else '\u2013')]


def check_chips(result, fallback):
    """The chips from what the checker measured (picture size, frame rate, bitrate), else the ones already known."""
    out = []
    if (result or {}).get('height'):
        out.append(('A', '%dp' % result['height'], result['height'] >= 1080))
    if (result or {}).get('fps'):
        out.append(('B', '%d fps' % int(result['fps']), False))
    if (result or {}).get('kbps'):
        out.append(('C', '%.1f Mbps' % (float(result['kbps']) / 1000), False))
    return out or fallback


def arrange(sources, data, now=None, reorder=True, checks=None):
    """The sources in the order the page lists them, each with what its row says: [(source, info)], info = {'status','dot','chips','best'}.
    Best (one source at most) is the one that worked with the best score and is not known dead; it leads, the rest follow by score, a stable order for equal scores.
    `reorder=False` keeps the order given (nothing is known yet) and only fills in what each row says."""
    now = time.time() if now is None else now
    store = health_mod.Health(None, lambda: now)
    store.data = {str(k): v for k, v in (data or {}).items() if isinstance(v, dict)}
    quality = lambda source: sports_merge.quality_rank(source.get('quality'))
    ranked = sorted(sources, key=lambda s: -store.score(s.get('addon') or '', quality(s))) if reorder else list(sources)
    played = [s for s in ranked if (store.data.get(s.get('addon') or '') or {}).get('ok') and not store.dead(s.get('addon') or '')]
    best = played[0] if played else None
    if best is not None and reorder:
        ranked = [best] + [s for s in ranked if s is not best]
    import sports_source_check as sc
    fresh_checks = {}
    for source in ranked:
        result = (checks or {}).get(sc.source_key(source))
        if result and sc.fresh(result, now):
            fresh_checks[id(source)] = result
    working = [s for s in ranked if (fresh_checks.get(id(s)) or {}).get('state') == sc.WORKING]
    if working:   # measured beats remembered: the best Working source (picture, bitrate, speed) leads
        best = min(working, key=lambda s: sc.rank(fresh_checks[id(s)]))
        ranked = [best] + sorted([s for s in ranked if s is not best], key=lambda s: (0 if id(s) in fresh_checks and fresh_checks[id(s)].get('state') == sc.WORKING else 1,
                                                                                       sc.rank(fresh_checks[id(s)]) if id(s) in fresh_checks else (9,)))
    out = []
    for source in ranked:
        item = store.data.get(source.get('addon') or '')
        status, dot = record(item, now)
        chip_list = chips(item, source.get('quality') or '')
        result = fresh_checks.get(id(source))
        line = check_line(result)
        if line:
            status, dot = line
            chip_list = check_chips(result, chip_list)
        out.append((source, {'status': status, 'dot': dot, 'chips': chip_list, 'best': source is best}))
    return out
