"""What Settings › Library › Library status shows (library_page.py draws it, library_status.py runs it).

Pure functions over prepare_downloads.library_view(): the list rows of each section, the page's summary text and one
video's details with what can be done about it. No Kodi imports, so it is tested on its own.
"""
import re
import device_words
from reimagined_words import day_month, english, say, t
GB = 1024 ** 3
SECTIONS = (('preparing', 'Preparing now'), ('downloading', 'Downloading'), ('waiting', 'Waiting'),
            ('ready', 'Ready for Kodi and AirPlay'), ('kept', 'Kept as it is'))
# Owner (build 160): "make it look nice and it needs to be in like a folder so ready will show 7 then if i tap it it shows
# the movies". All shows what is happening now (preparing, downloading) as rows and the rest as folders.
FOLDERS = (('waiting', 'Waiting', 'clock-rotate-left.png', 'FFBF5AF2'), ('ready', 'Ready for Kodi and AirPlay', 'circle-check.png', 'FF30D158'),
           ('kept', 'Kept as it is', 'folder.png', 'FF8E8E93'))
SHOWN = {'ready': ('ready',), 'waiting': ('waiting',), 'kept': ('kept',),
         'working': ('preparing', 'downloading'), 'todo': ('preparing', 'waiting', 'kept'), 'downloading': ('downloading',)}
TITLES = {'all': 'Library status', 'ready': 'Ready', 'waiting': 'Waiting', 'kept': 'Kept as it is', 'todo': 'To do',
          'downloading': 'Downloading'}
DOT = '[COLOR %s]●[/COLOR]'
FETCH_HINT = 'Rarely cached quality: can take a long time. Cancel and pick another if it stays at 0%.'
NOTE = 'Kodi prepares one video at a time. Uploads and preparation pause or slow down while a video plays.'


def ring_name(pct):
    """The ring texture for a percentage (skin_textures draws ring_00..ring_20)."""
    return 'ring_%02d.png' % max(0, min(20, int(round((pct or 0) / 5.0))))


def _positions(items):
    for n, item in enumerate(items):
        item['props']['pos'] = ('only' if len(items) == 1 else 'first' if n == 0 else 'last' if n == len(items) - 1 else 'mid')
    return items


def _video(r):
    props = {'kind': 'row', 'state': r['state'], 'id': r['id'], 'pct': str(r.get('pct', '')),
             'ring': ring_name(r.get('pct')), 'warn': 'true' if r.get('warn') else ''}
    return {'kind': 'row', 'label': r['title'], 'label2': say(r['sub']), 'props': props, 'row': r}


def _folder_line(key, rows):
    """The line under a folder: what is in it, in a few words."""
    titles = [r['title'] for r in rows]
    if key == 'waiting':
        first = rows[0]
        why = say(first['sub'].split(' · ')[0]) if first['state'] != 'waiting' else t('next')
        return '%s · %s%s' % (first['title'], why, t(' and %d more') % (len(rows) - 1) if len(rows) > 1 else '')
    shown = ', '.join(titles[:2])
    return shown + (t(' and %d more') % (len(titles) - 2) if len(titles) > 2 else '')


_SHOW_SEASON = (re.compile(r'^(?P<show>.+?)\s+·\s+S(?P<s>\d+)\s*E(?P<e>\d+)\b'), re.compile(r'^S(?P<s>\d+)\s*E(?P<e>\d+)\s+·\s+(?P<show>.+)$'))


def season_of(title):
    """(show, season, episode) from a status row's title ('Show · S2 E48' or 'S2 E48 · Show'), or None."""
    for pattern in _SHOW_SEASON:
        m = pattern.match(str(title or '').strip())
        if m:
            return m.group('show').strip(), int(m.group('s')), int(m.group('e'))
    return None


def season_name(show, season, arc_title=None):
    """'Show · Season 2'; for One Pace the arc's name when `arc_title(season)` knows it (ISSUE-501)."""
    arc = arc_title(season) if arc_title and show.lower() == 'one pace' else ''
    return '%s \u00b7 %s' % (show, arc or t('Season %d') % season)


def group_seasons(items, ready_rows=(), arc_title=None):
    """ISSUE-501 (owner: "if I download a season it should say blank left of blank, instead of one at a time"): the episodes of one show season that
    are downloading or waiting become one row, 'Show · Season 2' with '3 of 10 episodes'. Two or more episodes make a season; a lone episode stays as
    it is. `ready_rows` (the library's finished rows) give the episodes already done. The row stands where its first episode stood (a downloading
    one first) and keeps that episode's actions; the ring shows the whole season's share."""
    groups, order = {}, []
    for n, item in enumerate(items):
        if item.get('kind') != 'row' or item['props'].get('state') in ('preparing', 'ready', 'kept', 'problem', 'space'):
            continue
        found = season_of(item.get('label'))
        if found:
            key = (found[0].lower(), found[1])
            if key not in groups:
                groups[key] = []
                order.append(key)
            groups[key].append(n)
    done = {}
    for r in ready_rows or ():
        found = season_of(r.get('title'))
        if found:
            done[(found[0].lower(), found[1])] = done.get((found[0].lower(), found[1]), 0) + 1
    drop, out = set(), list(items)
    for key in order:
        members = groups[key]
        if len(members) < 2:
            continue
        lead = min(members, key=lambda n: (0 if items[n]['props'].get('state') in ('downloading', 'uploading') else 1, n))
        first = season_of(items[lead].get('label'))
        total = len(members) + done.get(key, 0)
        finished = done.get(key, 0)
        share = (finished * 100.0 + sum(float(items[n]['props'].get('pct') or 0) for n in members)) / total
        merged = dict(items[lead], props=dict(items[lead]['props']))
        merged['label'] = season_name(first[0], first[1], arc_title)
        parts = str(items[lead].get('label2') or '').split(' \u00b7 ')
        count = t('%d of %d episodes') % (finished, total)
        merged['label2'] = ' \u00b7 '.join(parts[:1] + [count] + parts[1:]) if parts and parts[0] else count
        merged['props'].update(pct=str(int(round(share))), ring=ring_name(share), season_group='true')
        out[lead] = merged
        drop.update(n for n in members if n != lead)
    return [item for n, item in enumerate(out) if n not in drop]


def list_items(view, filter_key='all'):
    """[{kind: row|folder|foot, label, label2, props}] for list 9300, in order. One layout draws them all (Kodi's
    conditional item layouts follow global conditions, not each item, so the kind is a property its parts show by)."""
    rows = view['rows']
    # DEC-047 board A (owner, 2026-11-14: "we have a section for it elsewhere so it can be removed entirely"): ready videos
    # are no longer listed here; Library › Movies and TV Shows list them with their quality and state.
    keys = ('downloading','waiting','kept') if filter_key == 'all' else SHOWN.get(filter_key, ()) if filter_key != 'ready' else ()
    out = []
    headings = {key: t(value) for key, value in dict(SECTIONS, preparing=t('WORKING ON NOW'), downloading=t('DOWNLOADING TO GOOGLE DRIVE'), waiting=t('UP NEXT')).items()}
    for key in keys:
        for n,r in enumerate(rows[key]):
            v = _video(r)
            v['props']['section'] = headings[key].upper() if n == 0 else ''
            v['props']['pos'] = 'only' if len(rows[key])==1 else 'first' if n==0 else 'last' if n==len(rows[key])-1 else 'mid'
            v['props']['number'] = str(n+1) if key == 'waiting' else ''
            if key == 'kept' and 'Being replaced' in english(r.get('sub','')):
                v['label2'] = t('Being replaced by the new download above')
            out.append(v)
    for item in out:
        item.setdefault('props', {'kind': item['kind']})
        item['props'].setdefault('kind', item['kind'])
    return out


POOL_OF = {'downloading': 'down', 'uploading': 'down', 'ready': 'ready', 'kept': 'kept'}


def pools(items):
    """Build 194: list_items() split into the page's row groups (library_page.POOLS): {'down'|'next'|'kept'|'ready': [item]},
    each with its card position ('only', 'first', 'mid', 'last') and, for Up next, its number."""
    out = {}
    for item in items:
        if item.get('kind') != 'row':
            continue
        state = item['props'].get('state', '')
        if state == 'preparing':
            continue
        pool='next' if (item.get('row') or {}).get('queued_transfer') else POOL_OF.get(state, 'next')
        out.setdefault(pool, []).append(dict(item, props=dict(item['props'])))
    for key, rows in out.items():
        for n, item in enumerate(rows):
            item['props']['pos'] = 'only' if len(rows) == 1 else 'first' if n == 0 else 'last' if n == len(rows) - 1 else 'mid'
            item['props']['number'] = (t('Next') if n == 0 else str(n + 1)) if key == 'next' else ''   # the mockup: the first says Next, the rest are numbered
            if key == 'ready':
                item['label2'] = ready_quality(item.get('row') or {})
            elif item.get('label2'):
                item['label2'] = item['label2'][:1].upper() + item['label2'][1:]
    return out


def ready_quality(row):
    """Board 1's right-hand note on a ready row ('4K HDR', '1080p'): the picture only, never the size."""
    sub = str(row.get('sub') or '')
    first = sub.split(' · ')[0] if sub else ''
    return {'2160p': '4K', '4k': '4K'}.get(first.lower(), first) if first and not first.endswith('GB') else ''


def speed_left(job):
    """('4.8 MB/s', '· 6 min left') for the working card's second row; ('', '') with no measured speed yet."""
    import work_state
    if not job or job.get('state') not in work_state.MOVING or float(job.get('rate') or 0) <= 0:
        return '', ''
    left = work_state.left(job.get('eta_s')) if job.get('eta_s') else ''
    return work_state.speed(job.get('rate')), ('· ' + left) if left else ''


def segments(counts, width, gap):
    """[(x, w)] for the summary bar's four segments (ready, working, up next, kept), sized by count with `gap` units
    between the ones that show; zero-count segments get width 0."""
    shown = [c for c in counts if c > 0]
    total = sum(shown)
    if not total:
        return [(0, 0)] * len(counts)
    room = width - gap * (len(shown) - 1)
    out, x, used = [], 0, 0
    last = max(i for i, c in enumerate(counts) if c > 0)
    for i, c in enumerate(counts):
        if c <= 0:
            out.append((x, 0))
            continue
        w = room - used if i == last else max(8, int(round(room * c / float(total))))
        out.append((x, w))
        x += w + gap
        used += w
    return out


def page_properties(view, checking=False, index=None):
    """Window properties for the page's top: subtitle, ring, headline and legend. index: the Library index (DEC-052):
    "84 of 87 ready" and the Ready / Working / Kept tiles are its counts, the numbers every Library page shows."""
    rows = view['rows']
    counts = {'ready': view['ready'], 'working': len(rows['preparing'])+len(rows['downloading']),
              'next': len(rows['waiting']), 'kept': view['kept']}
    index = index if index is not None else (view.get('model') or {}).get('library_index')
    if index is not None:
        import library_index
        c = library_index.counts(index)
        counts = {'ready': c['ready'], 'working': c['working'], 'next': 0,
                  'kept': c['kept']}
        view = dict(view, ready=c['ready'], total=c['total'], pct=round(100 * c['ready'] / max(1, c['total'])))
        try:   # PC #124: "0 of 0 ready" with a finished movie on Drive: say what the index held
            import xbmc
            xbmc.log('Kodi iOS Library index: total=%d ready=%d working=%d kept=%d problems=%d videos=%d' % (
                c['total'], c['ready'], c['working'], c['kept'], c['problems'], len((index or {}).get('videos', []))), xbmc.LOGINFO)
        except Exception:
            pass
    if view.get('pc_ready') and index is not None:      # saved to This PC: ready in Library, not in the Drive index (without an index the view's own counts already hold them)
        counts['ready'] += view['pc_ready']
        view = dict(view, ready=view['ready'] + view['pc_ready'], total=view['total'] + view['pc_ready'])
        view['pct'] = round(100 * view['ready'] / max(1, view['total']))
    peers = 0
    try:   # Windows: downloads from peers are not in the Drive index, so "0 Working" and "Not checked yet" stood above a working row (PC 2026-12-19)
        import peer_view
        if peer_view.windows():
            peers = sum(1 for r in rows['downloading'] if r.get('peer') or r.get('peer_line'))
            if index is not None:
                counts['working'] += peers
    except Exception:
        peers = 0
    total = sum(counts.values())
    eta = sum(float(r.get('eta_s') or 0) for group in rows.values() for r in group)
    props = {'sub': t('Kodi Downloads on Google Drive · ')+((t('waiting for videos to finish…') if checking == 'waiting' else t('checking now…')) if checking else view['checked']),
             'headline': t('%d of %d ready')%(view['ready'],view['total']) if view['total'] else (t('%d downloading from peers')%peers if peers else t('Not checked yet')),
             'ring': ring_name(view['pct']), 'pct': str(view['pct']), 'legend': ''}
    import work_state
    remaining=work_state.remaining_text(view.get('model')) if 'model' in view else (t('about %s')%minutes_text(eta) if eta else '')
    props['remaining']=t('%s to go')%say(remaining) if remaining else ''
    if index is not None and c['problems']:   # 80 + 27 is not 120 when 13 need the owner: the headline's right-hand note says so (owner, 2026-11-30)
        props['remaining']=t('%d need you')%c['problems']
    cumulative=0
    for key,n in counts.items():
        cumulative+=n
        props['count.'+key]=str(n)
        props['summary.'+key]=str(100*cumulative/max(1,total))
    return props


def short_eta(text):
    """'about 25 min left' as 'about 25 min' (the fact is already called Time left)."""
    text = str(text or '')
    return say(text[:-5] if text.endswith(' left') else text)


CONV, DOWN = 'FFBF5AF2', 'FF0A84FF'
FACTS = 5


def film_text(done, total):
    """'46 of 148 min of the film' ('' while the film's length is unknown)."""
    try:
        done, total = float(done or 0), float(total or 0)
    except (TypeError, ValueError):
        return ''
    return t('%d of %d min of the film') % (done // 60, round(total / 60)) if total > 0 else ''


def clock_text(seconds, now=None):
    """'4:35 PM' when something `seconds` from now ends ('' when unknown or more than a day away)."""
    import time as _time
    try:
        seconds = float(seconds or 0)
    except (TypeError, ValueError):
        return ''
    if seconds <= 0 or seconds > 86400:
        return ''
    t = _time.localtime((_time.time() if now is None else now) + seconds)
    return _time.strftime('%I:%M %p', t).lstrip('0')


def day_text(when, now=None):
    """'Today', 'Yesterday' or '6 Nov' ('' when unknown)."""
    import time as _time
    if not when:
        return ''
    now = _time.time() if now is None else now
    a, b = _time.localtime(when), _time.localtime(now)
    days = (_time.mktime(b[:3] + (0, 0, 0, 0, 0, -1)) - _time.mktime(a[:3] + (0, 0, 0, 0, 0, -1))) // 86400
    return t('Today') if days == 0 else t('Yesterday') if days == 1 else day_month(a)


def minutes_text(seconds):
    m = int(max(0, seconds) // 60)
    return t('under a minute') if m < 1 else t('%d min') % m if m < 60 else t('%d h %d min') % (m // 60, m % 60)


def picture_text(probe, kept=False):
    """'4K HDR', 'HD' ... from the native probe; kept=True adds ', kept as 4K HDR' (the picture is not made smaller)."""
    if not probe:
        return ''
    w = int(probe.get('width') or 0)
    res = '4K' if w >= 3000 else 'HD' if w >= 1200 else 'SD' if w else ''
    what = ' '.join(x for x in (res, 'HDR' if probe.get('hdr') else '') if x)
    return t('%s, kept as %s') % (what, what) if kept and what else what


QUICKER = ('Find a version without converting', 'quicker')


def matches_job(job, row):
    """Only conversions may borrow library metadata by title. Transfer rows carry their own job key."""
    import work_state
    if row.get('work_key'):
        return tuple(row['work_key']) == work_state.job_key(job)
    same_id=bool(job.get('id') and row.get('id') and str(job['id'])==str(row['id']))
    return same_id or (job.get('kind') in ('conv','repack') and bool(job.get('title')) and job['title']==row.get('title'))


def details(row, view):
    """One video's details sheet: title, status (tone ok|warn|plain), quality, up to 4 facts and up to 2 actions
    (label, request) where request is prepare_downloads.request's action, or None."""
    size = row.get('size') or 0
    on_drive = (t('On Google Drive'), '%.1f GB' % (size / GB)) if size else None
    folder = (t('Folder'), row.get('folder') or 'Kodi Downloads') if row.get('folder') else None
    state = 'ready' if row.get('ready_now') else row['state']
    sheet = {'title': row['title'], 'quality': '', 'facts': [], 'actions': [], 'tone': 'plain', 'status': row.get('sub', ''),
             'bar': '', 'bar_tint': ''}
    # Build 177 (owner-approved movie sheet): a live speed card for anything moving, and rows that each answer one
    # question. "On Google Drive" (the original's size) and "Speed: 1.8 GB read" are gone (owner: they "dont make sense").
    sheet['card'] = ''
    sheet['step'] = str(row.get('step') or '')
    if state == 'ready':
        probe = row.get('probe') or {}
        sheet.update(status=t('Ready on iPhone and Apple TV'), tone='ok', quality=t('Seeks straight away over AirPlay'),
                     facts=[f for f in ((t('Kodi'), t('Opens in about 1 s') if not row.get('repack') else t('Ready to play')),
                                        ('AirPlay', t('Ready, seeks instantly')),
                                        (t('Picture'), picture_text(probe, kept=False) or row.get('sub', '')),
                                        (t('Sound and subtitles'), probe.get('audio_description') or t('See playback options'))) if f],
                     actions=[(t('Play'), 'play'), (t('Play on TV'), 'tv')])
        if row.get('stream_only'):
            sheet.update(status=t('Ready to stream'),quality=t('Original file · No background conversion'),
                         facts=[(t('Picture'),t('Original quality')),
                                (t('Faster opening'),t('Queued') if row.get('repack') else t('Checked') if probe.get('fast_open') else t('Not checked yet')),
                                ('AirPlay',t('Prepared during playback if needed')),(t('On Google Drive'),t('Original file kept'))])
    elif state == 'preparing':
        pct = row.get('pct', 0)
        out_total = row.get('out_total') or 0
        sheet.update(status=t('Converting for Apple TV') + (' · %s%%' % pct if pct and not row.get('indeterminate') else ''),
                     tone='conv', quality=t('Plays on iPhone already · TV after this'), card='conv',
                     facts=[f for f in ((t('Done so far'), film_text(row.get('film_done'), row.get('film_total')) or t('starting')),
                                        (t('Ready around'), clock_text(row.get('eta_s')) or t('working it out')),
                                        (t('Pace'), t('%.1f× faster than the film plays') % float(row['pace'])) if row.get('pace') else None,
                                        (t('Picture'), picture_text(row.get('probe'), kept=True)) if row.get('probe') else None,
                                        (t('Size'), t('%.1f GB now') % (size / GB) + (t(' · about %.1f GB after') % (out_total / GB) if out_total else ''))
                                        if size else None) if f])
        if not row.get('probe') and row.get('step') in ('Checking compatibility','Reading from Google Drive','Inspecting video and track index','Opening conversion tracks'):
            sheet.update(status=t('Checking compatibility'),quality=t('Only needed preparation will run'))
        if pct and not row.get('indeterminate'):
            sheet.update(bar=str(pct), bar_tint=CONV)
    elif state in ('downloading', 'uploading'):
        sent, total = row.get('sent') or 0, row.get('total') or 0
        fetching = row.get('stage') == 'fetching'
        debrid = state == 'uploading'
        sheet.update(status=(t('AllDebrid is fetching it') if fetching else t('Downloading')) + ' · %s%%' % row.get('pct', 0),
                     tone='down', quality=(t(FETCH_HINT) if fetching and not row.get('pct') else t('Straight to Google Drive, not the phone') if debrid else t('To %s, then to Google Drive') % device_words.this_device()),
                     card='up' if debrid else 'down',
                     facts=[f for f in ((t('Downloaded'), t('%.1f of %.1f GB') % (sent / GB, total / GB)) if total and not fetching else None,
                                        (t('Done around'), clock_text(row.get('eta_s')) or t('working it out')),
                                        (t('Through'), 'AllDebrid' if debrid else t('Elementum (torrent)')),
                                        (t('Saving to'), t('Drive › Kodi Downloads') + (' › ' + row['folder'] if row.get('folder') else '')),
                                        (t('After that'), t('Converted for Apple TV if it needs it'))) if f])
        sheet.update(bar=str(row.get('pct', 0)), bar_tint=DOWN)
    elif state == 'waiting':
        sheet.update(status=say(row.get('sub', '').split(' · ')[0]), quality=' · '.join(row.get('sub', '').split(' · ')[1:]),
                     facts=[f for f in (on_drive, folder) if f],
                     actions=[(t('Start converting now'), 'now'), (t('Prepare next'), 'next'), (t('Keep as it is'), 'keep')])
    elif state == 'space':
        free = view.get('free') or 0
        sheet.update(status=t('Waiting for phone space'), tone='warn',
                     facts=[f for f in (on_drive, (t('Needs free'), t('%.0f GB, incl. 5 GB kept for you') % (row.get('needs', 0) / GB)),
                                        (t('Free now'), '%.0f GB' % (free / GB)), (t('Why'), say(row['why'])[:1].upper() + say(row['why'])[1:]) if row.get('why') else None) if f],
                     actions=[(t("Prepare first when there's room"), 'next'), (t('Keep as it is'), 'keep')])
    elif state == 'problem':
        sheet.update(status=t('Paused · %s') % say(row.get('reason', 'a problem')), tone='warn',
                     facts=[f for f in (on_drive, (t('What happened'), say(row.get('reason', ''))), (t('Next try'), say(row.get('sub', '').split(' · ')[0]))) if f])
        if row.get('reason'):
            sheet['actions'] = [(t('Try again now'), 'retry'), (t('Keep as it is'), 'keep')]
    elif state == 'kept':
        sheet.update(status=t('Kept as it is'), facts=[f for f in (on_drive, (t('Why'), say(row.get('sub', '').replace('Kept as it is · ', '').replace(t('Kept as it is · %s') % '', '')))) if f])
        if row.get('owner'):
            sheet['actions'] = [(t('Prepare it after all'), 'prepare')]
    # Owner (build 184): a movie that must be re-encoded (AV1) can be swapped for a version that is only repackaged.
    if row.get('reencode') and state in ('waiting', 'space', 'problem', 'preparing'):
        sheet['actions'] = ([(t(QUICKER[0]),) + tuple(QUICKER[1:])] + [a for a in sheet['actions'] if a[1] != 'next'])[:3]
        sheet['facts'] = sheet['facts'][:FACTS - 1] + [(t('Why it is slow'), t('AV1 is re-encoded on the phone; HEVC and H.264 are only repackaged'))]
    model = view.get('model')
    import work_state
    live = next((j for j in (model or {}).get('jobs',[])+(model or {}).get('drive_next',[]) if matches_job(j,row)), None)
    if live:
        converting=live['kind'] in ('conv','repack')
        actions=[(t('Resume') if live['state']=='paused_by_you' else t('Pause'),'toggle')]
        if converting:
            actions.insert(0,(t('Play'),'play'))
            if row.get('reencode'):actions.append((t(QUICKER[0]),) + tuple(QUICKER[1:]))
        elif (live['kind']=='down' and live.get('id')) or (live['kind']=='copy' and live.get('hash')):
            actions.append((t('Cancel'),'cancel'))
        # Owner (build 252: queue of 500+): with several copies waiting, the sheet also ends them all.
        if live['kind']=='copy' and int((model or {}).get('copies_waiting') or 0)>1:
            actions.append((t('Cancel All'),'cancel_all'))
        sheet.update(status=say(live['line']), step=live['step'], bar=str(live.get('pct') or 0), bar_tint=live['tint_now'],
                     card='conv' if live['kind'] in ('conv','repack') else ('up' if live['kind'] in ('copy','upload') else 'down'),
                     live_job=str(live.get('job') or ''),
                     actions=actions)
    probe = row.get('probe') or {}
    picture, codec = picture_text(probe), str(probe.get('codec') or '').upper()
    if not picture or not codec:
        guess_picture, guess_codec = name_quality(row.get('name') or row.get('title') or '')
        picture, codec = picture or guess_picture, codec or guess_codec
    sheet['quality'] = ' · '.join(x for x in (picture, codec, '%.1f GB'%(size/GB) if size else '') if x)
    sheet['sentence'] = (t('Preparing faster opening while keeping the original picture quality.') if live['kind']=='repack' else t('Play on this iPhone while Kodi gets it ready for AirPlay.')) if live and live['kind'] in ('conv','repack') else ''
    ready = state == 'ready'
    sheet['steps'] = [(t('Downloaded'), 'FF30D158'), (t('On Drive') if state not in ('downloading','uploading') else t('On Drive…'),
                      'FF30D158' if state not in ('downloading','uploading') else DOWN),
                     (t('Ready') if ready else {t(key): t(value) for key, value in SHORT_STEP.items()}.get((live or {}).get('step') or sheet['step'] or sheet['status'], (live or {}).get('step') or sheet['step'] or sheet['status']) + (' · %d%%'%float(live.get('pct') or 0) if live and not live.get('indeterminate') else ''),
                      'FF30D158' if ready else (live or {}).get('tint_now') or CONV)]
    # DEC-051 board B (owner-approved, docs/design/unified-status-mockups.html; ISSUE-320): a copy's sheet is the
    # conversion sheet with the copy's own three steps.
    copying = state == 'uploading' or bool(live and live.get('kind') == 'copy')
    if copying and not ready:
        fetching = row.get('stage') == 'fetching' or bool(live and live.get('stage') == 'fetching')
        pct = float((live or {}).get('pct') or row.get('pct') or 0)
        sheet['steps'] = [(t('Fetching on AllDebrid') if fetching else t('Found on AllDebrid'), DOWN if fetching else 'FF30D158'),
                          (t('Copying to Drive') + ('' if fetching else ' \u00b7 %d%%' % pct), 'FF3A3A3C' if fetching else DOWN),
                          (t('Ready for Kodi and AirPlay'), 'FF3A3A3C')]
    if live and live.get('kind') == 'down' and live.get('peer'):
        import peer_view
        if peer_view.windows():      # Windows P2P board (owner approved 2026-12-19): the sheet of a download from peers
            sheet.update(peer=peer_view.tiles(live, row.get('size')), peer_hint=peer_view.hint_for(live), steps=peer_view.steps(live),
                         status=t('Downloading from peers'), sentence='',
                         actions=[a if a[1] != 'cancel' else (t('Cancel download'), 'cancel') for a in sheet['actions']])
    sheet['live'] = live
    sheet['need'] = ((model or {}).get('needs') or [{}])[0]
    sheet['facts'] = sheet['facts'][:FACTS]
    return sheet


SHORT_STEP = {'Making it start faster': 'Faster start'}


def clock12(when):
    """'1:13 PM' (board 3's Started, the phone's clock style)."""
    import time
    t = time.localtime(when)
    return '%d:%02d %s' % ((t.tm_hour % 12) or 12, t.tm_min, 'AM' if t.tm_hour < 12 else 'PM')


def speed_card_text(live, history_job, size=0, bar=0):
    """Board 3's speed card words: the number and its unit apart ('4.8', 'MB/s'), time left, Average, Done, Started.
    No speed measured yet: no number (never '0.0 MB/s'); the graph area then says what it is doing."""
    import transfer_history as th
    live, j = live or {}, history_job or {}
    rate = float(live.get('rate') or 0)
    moving = live.get('state') in ('running', 'slowed') and rate > 0
    num, unit = (th.mb(rate).split(' ', 1) + [''])[:2] if moving else ('—', '')
    import prepare_downloads
    avg = j.get('sum', 0) / max(1, j.get('n', 1)) if j.get('n') else 0
    # ISSUE-320: a copy lane without an old history record uses the backend's own samples (ISSUE-294) and Drive's
    # confirmed bytes, so Average and Done are never blank while it copies.
    points = [float(pt[1]) for pt in (live.get('speed_history') or []) if len(pt) > 1 and float(pt[1]) > 0]
    if not avg and points:
        avg = sum(points) / len(points)
    done = float(j.get('done') or live.get('confirmed_bytes') or 0)
    return {'card.num': num, 'card.unit': unit,
            'card.left': say(prepare_downloads.eta_text(live.get('eta_s')).replace('about ', '')) if moving and live.get('eta_s') else '',
            'card.avg': th.mb(avg) if avg > 0 else '—',
            'card.done': (t('%.1f of %.1f GB') % (done / GB, float(size) / GB)) if size and done else '%d%%' % int(float(bar or 0)),
            # PC #122: the old fallback, the first point of the speed history, is a rolling window, so "Started" read the time the sheet was opened. A start time the job or the live row
            # really carries is used; otherwise a dash.
            'card.started': clock12(j.get('start') or live.get('started_at') or live.get('start') or live.get('added')) if (j.get('start') or live.get('started_at') or live.get('start') or live.get('added')) else '—'}   # board 3's third step label


def name_quality(name):
    """('4K HDR', 'HEVC') guessed from a release name when the movie has no probe yet (board 3: '4K · HEVC · 2.8 GB')."""
    import re
    n = str(name or '').lower()
    picture = '4K' if re.search(r'2160p|\b4k\b|uhd', n) else '1080p' if '1080p' in n else '720p' if '720p' in n else ''
    if picture and re.search(r'\bhdr|dolby.?vision|\bdv\b', n):
        picture += ' HDR'
    codec = ('AV1' if re.search(r'\bav1\b', n) else 'HEVC' if re.search(r'x265|hevc|h\.?265', n) else
             'H.264' if re.search(r'x264|h\.?264|avc', n) else '')
    return picture, codec


def card(history, kind, title, now, step=''):
    """The live speed card of a movie's sheet (build 177): window properties and the points to paint, from
    transfer_history's job of that kind when it is this movie's. ({}, []) when there is none yet ("Measuring…").
    step: what the movie is doing now; shown instead of "starting" while nothing moves yet (build 192, owner:
    "seems to just be stuck on starting ... its not showing me what its doing")."""
    import transfer_history as th
    job = (history.get('jobs') or {}).get(kind)
    if not job or job.get('title') != title or now - job.get('last', 0) > 15:
        return {'card.now': step or t('starting'), 'card.peak': '–', 'card.avg': '–', 'card.left': '–', 'card.from': ''}, []
    pts = job.get('points') or []
    rate = pts[-1][1] if pts else 0.0
    left = ''
    if kind == 'conv':
        left = short_eta((job.get('extra') or {}).get('eta'))
    elif rate and job.get('total'):
        import prepare_downloads
        left = short_eta(prepare_downloads.eta_text((float(job['total']) - float(job.get('done') or 0)) / rate))
    return ({'card.now': th.mb(rate) if rate > 0 else t('Starting…'), 'card.peak': th.mb(job.get('peak')),
             'card.avg': th.mb(job.get('sum', 0) / max(1, job.get('n', 1))), 'card.left': left or '–',
             'card.from': th.ago(now - job['start']).replace(t('just now'), t('a moment ago'))}, pts)


def with_model(view, model):
    """Metadata stays in the library; only work_state decides current jobs and queue order."""
    import work_state
    if model is not None and 'library_index' in model:
        return indexed_view(view, model)
    rows=view['rows']
    lookup={r['id']:r for rr in rows.values() for r in rr}
    by_title={r['title']:r for r in lookup.values()}
    rows['preparing']=[];rows['downloading']=[]
    active_ids=set()
    for j in (model or {}).get('jobs') or []:
        if j['kind']=='check':continue
        base=lookup.get(j.get('id')) or (by_title.get(j['title']) if j['kind'] in ('conv','repack') else None) or {}
        state='preparing' if j['kind'] in ('conv','repack') else 'downloading' if j['kind']=='down' else 'uploading'
        r=dict(base,**{k:v for k,v in j.items() if k not in ('state',)})
        r.update(id=base.get('id') or j.get('id') or 'work:'+':'.join(work_state.job_key(j)),work_key=work_state.job_key(j),state=state,held=j.get('state')==work_state.PAUSED,sub=j['line'],step=j['step'],size=base.get('size') or j.get('total') or 0)
        rows['preparing' if state=='preparing' else 'downloading'].append(r)
        active_ids.add(r['id'])
    # A ready faster-start job may run; it appears once in the summary.
    for key in ('ready','kept'):
        rows[key]=[r for r in rows[key] if r['id'] not in active_ids]
    waiting=[]
    for j in (model or {}).get('next') or []:
        base=lookup.get(j['id']) or by_title.get(j['title']) or {}
        waiting.append(dict(base,**j,state=base.get('state') if base.get('state') in ('space','problem') else 'waiting',ready_now=base.get('state')=='ready',repack=j['what']=='faster start',sub=base.get('sub','') if base.get('state') in ('space','problem') else (t('Ready now · ') if base.get('state')=='ready' else '')+j['what']+' · %.1f GB'%(float(j.get('size') or 0)/GB)))
    for j in (model or {}).get('drive_next') or []:
        waiting.append(dict(j,state='uploading',queued_transfer=True,sub=j['line'],size=0,
                            work_key=work_state.job_key(j)))
    # Retain actionable problems and phone-space explanations, but never invent queued jobs.
    rows['waiting']=waiting+[r for r in rows['waiting'] if r['state']!='waiting' and not r.get('queued_transfer') and r['id'] not in active_ids and r['id'] not in {j['id'] for j in waiting}]
    queued_ids={j['id'] for j in waiting}
    rows['ready']=[r for r in rows['ready'] if r['id'] not in queued_ids]
    view.update(model=model,ready=len(rows['ready']),kept=len(rows['kept']),todo=len(rows['preparing'])+len(rows['waiting']),
                downloading=len(rows['downloading']))
    view['total']=sum(len(rr) for rr in rows.values())
    view['pct']=round(100*view['ready']/max(1,view['total']))
    return view


def indexed_view(view, model):
    """Library status rows, including problems and ready, use the exact same index as Transfers and the bell."""
    import library_index as li
    import work_state
    lookup = {r['id']: r for group in view['rows'].values() for r in group}
    rows = {k: [] for k in view['rows']}
    live = {j['key']: j for j in model.get('jobs', []) if j.get('key')}
    for e in model['library_videos']:
        if e['state'] == li.CANCELLED or (e['state'] == li.PROBLEM and e.get('hidden')):
            continue
        j = live.get(e['key'])
        r = dict(lookup.get(e.get('id')) or {}, id=e.get('id') or e['key'], key=e['key'],
                 title=li.entry_title(e), name=e.get('name') or '', size=e['size'],
                 library_state=e['state'], sub=li.entry_line(e), probe=e.get('probe') or {})
        if j:
            r.update({k: v for k, v in j.items() if k not in ('state', 'id')})
            r.update(state='uploading' if e['state'] == li.COPYING else 'preparing', sub=j['line'],
                     held=j['state'] == work_state.PAUSED, work_key=work_state.job_key(j))
            group = 'downloading' if e['state'] == li.COPYING else 'preparing'
        elif e['state'] in li.WORKING:
            queued = next((j for j in model['next'] + model['drive_next'] if j.get('key') == e['key']), {})
            base = lookup.get(e.get('id')) or {}
            r.update(state='space' if base.get('state') == 'space' else 'waiting',
                     sub=base.get('sub', '') if base.get('state') == 'space' else (queued.get('line') if e['state'] == li.COPYING else queued.get('what')) or li.entry_line(e),
                     queued_transfer=e['state'] == li.COPYING, what=queued.get('what', 'prepare'),
                     work_key=work_state.job_key(queued), hash=queued.get('hash') or '')
            group = 'waiting'
        elif e['state'] == li.PROBLEM:
            r.update(state='problem', warn=True, reason=e['reason'])
            group = 'waiting'
        else:
            group = 'kept' if e['state'] == li.KEPT else 'ready'
            r['state'] = group
        rows[group].append(r)
    # These transfers are not library videos yet; retain them without counting them as library entries.
    for j in model.get('jobs', []):
        if j['kind'] in ('down', 'upload'):
            rows['downloading'].append(dict(j, state='downloading', sub=j['line'], id=j.get('id') or str(work_state.job_key(j))))
    order = {j['id']: n for n, j in enumerate(model['next'])}
    rows['waiting'].sort(key=lambda r: order.get(r['id'], len(order)))
    c = model['library_counts']
    return dict(view, rows=rows, model=model, library_counts=c, library_videos=model['library_videos'],
                ready=c['ready'], kept=c['kept'], total=c['total'], todo=c['working'] + c['problems'],
                downloading=c['copying'], pct=round(100 * c['ready'] / max(1, c['total'])))
