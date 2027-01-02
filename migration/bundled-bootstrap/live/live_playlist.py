"""Live TV, part 1: read the owner's own M3U playlist and its XMLTV guide (owner, 2026-12-04; DEC-082). Plain Python, no Kodi imports.

The app draws the Live pages itself and plays a channel with Kodi's normal player (the rig test in DEC-082 showed HLS streams play); Kodi's PVR client is not used.
`parse_m3u` -> channels, `sports`/`groups` split them (Sports goes under Library > Sports, everything else to the Live tab), `now_next` reads the guide as a
stream and keeps only what is on now and next for the channels asked about (the guide can be 40 MB unpacked), `match_hint` says what to look up on TMDb.
"""
import functools
import gzip
import io
import re
import time
import xml.etree.ElementTree as ET
from calendar import timegm

SPORTS = 'Sports'
OTHER = 'Other'
PREFERRED = ('News', 'Movies', 'Series', 'Kids', 'Entertainment', 'Music')   # the groups a person looks for first lead the Live tab
MIN_GROUP = 3                        # a group with fewer channels than this is folded into Other
_ATTR = re.compile(r'([\w-]+)="([^"]*)"')
_QUALITY = re.compile(r'\s*[\(\[]\s*(\d{3,4}p|Not 24/7|Geo-blocked)\s*[\)\]]', re.I)


def _split_title(line):
    """('#EXTINF:-1 ... group-title="Nature, History"', 'BBC Earth'): the name starts after the first comma that is not inside quotes (Samsung's group titles hold commas)."""
    quoted = False
    for i, ch in enumerate(line):
        if ch == '"':
            quoted = not quoted
        elif ch == ',' and not quoted:
            return line[:i], line[i + 1:]
    return line, ''


def parse_m3u(text):
    """[{'name','group','id','logo','url','quality'}] for each channel with an http(s) address, in playlist order. Lines it cannot use are skipped."""
    out, cur = [], None
    for line in (text or '').splitlines():
        line = line.strip()
        if line.startswith('#EXTINF'):
            head, name = _split_title(line)
            attrs = dict(_ATTR.findall(head))
            raw = name.strip()
            quality = ' '.join(q for q in _QUALITY.findall(raw))
            clean = _QUALITY.sub('', raw).strip() or raw
            cur = {'name': clean, 'group': (attrs.get('group-title') or '').strip(), 'id': attrs.get('tvg-id', ''), 'logo': attrs.get('tvg-logo', ''), 'quality': quality}
        elif line and not line.startswith('#') and cur is not None:
            if line.lower().startswith(('http://', 'https://')):
                cur['url'] = line
                out.append(cur)
            cur = None
    return out


def category(channel):
    group = (channel.get('group') or '').split(';')[0].strip()
    return SPORTS if group.lower() == 'sports' else (OTHER if group.lower() in ('', 'undefined') else group)


SPORT_NAME = (r'\bsports?\b|espn|\bnfl\b|\bnba\b|\bmlb\b|\bnhl\b|\bufc\b|\bwwe\b|golf|racing|soccer|football|basketball|baseball|hockey|tennis|cricket|rugby|fight')


def sports(channels):
    """The sports channels: filed under Sports by the playlist, or named like a sports channel (the free providers have no Sports group). Empty when there are none: the Live row under Library > Sports is then not shown."""
    return [c for c in channels if category(c) == SPORTS or re.search(SPORT_NAME, (c.get('name') or '').lower())]


def groups(channels):
    """[(group, [channels])] for the Live tab, sports left out, biggest group first, small groups folded into Other (kept last)."""
    by = {}
    for c in channels:
        g = category(c)
        if g != SPORTS:
            by.setdefault(g, []).append(c)
    small = [g for g, v in by.items() if len(v) < MIN_GROUP and g != OTHER]
    for g in small:
        by.setdefault(OTHER, []).extend(by.pop(g))
    ordered = sorted((g for g in by if g != OTHER), key=lambda g: (PREFERRED.index(g) if g in PREFERRED else len(PREFERRED), -len(by[g])))
    return [(g, by[g]) for g in ordered + ([OTHER] if OTHER in by else [])]


@functools.lru_cache(maxsize=4096)      # thousands of shows share the same few times
def _stamp(value):
    """XMLTV time '20261204190000 +0100' -> epoch seconds (UTC); None when unreadable."""
    m = re.match(r'(\d{14})\s*([+-]\d{4})?', value or '')
    if not m:
        return None
    t = time.strptime(m.group(1), '%Y%m%d%H%M%S')
    offset = m.group(2)
    shift = 0
    if offset:
        shift = (int(offset[1:3]) * 3600 + int(offset[3:5]) * 60) * (1 if offset[0] == '+' else -1)
    return timegm(t) - shift


def _show(el, start, stop):
    def text(tag):
        e = el.find(tag)
        return (e.text or '').strip() if e is not None else ''
    icon = el.find('icon')
    return {'title': text('title'), 'sub': text('sub-title'), 'desc': text('desc'), 'start': start, 'stop': stop, 'date': text('date')[:4],
            'icon': (icon.get('src') or '') if icon is not None and (icon.get('src') or '').lower().startswith(('http://', 'https://')) else '',
            'category': [(c.text or '').strip() for c in el.findall('category')], 'episode': text('episode-num')}


def now_next(source, wanted, now=None):
    """{guide channel id: {'now': show|None, 'next': show|None}} for the ids in `wanted`. `source` is bytes of the guide (gzip or plain XML) or a file object.
    Reads one programme at a time and drops it again, so a 40 MB guide never sits in memory."""
    now = time.time() if now is None else now
    wanted = set(wanted)
    if isinstance(source, (bytes, bytearray)):
        source = io.BytesIO(source)
    head = source.read(2)
    source.seek(0)
    stream = gzip.GzipFile(fileobj=source) if head == b'\x1f\x8b' else source
    found = {}
    for _, el in ET.iterparse(stream, events=('end',)):
        if el.tag != 'programme':
            continue                  # a programme's title and the rest are read when the programme ends; the programme is cleared then
        cid = el.get('channel')
        if cid in wanted:
            start, stop = _stamp(el.get('start')), _stamp(el.get('stop'))
            if start is not None and stop is not None and stop > now:
                slot = found.setdefault(cid, {'now': None, 'next': None})
                if start <= now:
                    slot['now'] = _show(el, start, stop)
                elif slot['next'] is None or start < slot['next']['start']:
                    slot['next'] = _show(el, start, stop)
        el.clear()
    return found


def upcoming(source, wanted, now=None, horizon=8 * 3600, keep=3):
    """{guide channel id: [shows that have not ended, soonest first, at most `keep`, none starting after `horizon` seconds]} for the ids in `wanted`. One read of the guide;
    pick() then answers now/next at any moment from this short list, so the big file is not read again while the list still covers the time."""
    now = time.time() if now is None else now
    wanted = set(wanted)
    if isinstance(source, (bytes, bytearray)):
        source = io.BytesIO(source)
    head = source.read(2)
    source.seek(0)
    zipped = head == b'\x1f\x8b'
    try:
        found = _quick(gzip.GzipFile(fileobj=source) if zipped else source, wanted, now, horizon)
    except (ValueError, ET.ParseError):      # not the plain shape: every programme is read
        source.seek(0)
        found = _every(gzip.GzipFile(fileobj=source) if zipped else source, wanted, now, horizon)
    return {cid: sorted(shows, key=lambda x: x['start'])[:keep] for cid, shows in found.items()}


def _keep_show(found, el, wanted, now, horizon):
    cid = el.get('channel')
    if cid in wanted:
        start, stop = _stamp(el.get('start')), _stamp(el.get('stop'))
        if start is not None and stop is not None and stop > now and start < now + horizon:
            found.setdefault(cid, []).append(_show(el, start, stop))


def _every(stream, wanted, now, horizon):
    found = {}
    for _, el in ET.iterparse(stream, events=('end',)):
        if el.tag == 'programme':
            _keep_show(found, el, wanted, now, horizon)
            el.clear()
    return found


_OPEN = re.compile(br'<programme\s([^>]*)>')
_CHANNEL = re.compile(br'\bchannel\s*=\s*("[^"]*"|\'[^\']*\')')


_TIMES = re.compile(br'\b(start|stop)\s*=\s*["\']([^"\']*)')


def _in_time(tag, now, horizon):
    at = {name: _stamp(value.decode('utf-8')) for name, value in _TIMES.findall(tag)}
    start, stop = at.get(b'start'), at.get(b'stop')
    return start is not None and stop is not None and stop > now and start < now + horizon


def _quick(stream, wanted, now, horizon, size=1 << 20):
    """The same answer without building the shows of all the other channels: the app wants some 60 channels out of guides of 40 MB, and building everything kept every other page
    waiting (2026-12-29, desktop rig: 12 s of work for five guides). Raises for a guide in another encoding or with entities of its own."""
    from html import unescape
    found, rest, first = {}, b'', True
    while True:
        data = stream.read(size)
        text = rest + data
        if first and data:
            top = text[:4096].lower()
            declared = re.search(br'<\?xml[^>]*encoding\s*=\s*["\']([^"\']+)', top)
            if top[:2] in (b'\xff\xfe', b'\xfe\xff') or b'<!entity' in top or declared and declared.group(1) not in (b'utf-8', b'utf8', b'us-ascii'):
                raise ValueError('another encoding')
            first = False
        at = 0
        while True:
            tag = _OPEN.search(text, at)
            if tag is None:
                cut = text.rfind(b'<')                      # an opening tag cut in two by the end of this piece
                rest = text[max(at, cut):] if cut >= at else b''
                break
            if tag.group(1).endswith(b'/'):
                at = tag.end()
                continue
            end = text.find(b'</programme>', tag.end())
            if end < 0:
                rest = text[tag.start():]
                break
            at = end + 12
            channel = _CHANNEL.search(tag.group(1))
            if channel and unescape(channel.group(1)[1:-1].decode('utf-8')) in wanted:
                if _in_time(tag.group(1), now, horizon):
                    _keep_show(found, ET.fromstring(text[tag.start():at]), wanted, now, horizon)
        if not data:
            if first or b'<programme' in rest:
                raise ValueError('cut off')
            return found


def pick(shows, now):
    """{'now': show|None, 'next': show|None} from a short list made by upcoming()."""
    current = next((x for x in shows if x['start'] <= now < x['stop']), None)
    later = [x for x in shows if x['start'] > now]
    return {'now': current, 'next': later[0] if later else None}


def match_hint(show):
    """What to ask TMDb about a guide entry: ('tv', title, year, season, episode) or ('movie', title, year, None, None), else None (news, sports, shows with no
    sign of being a film or an episode). A guess is only worth showing when TMDb agrees on title and year (the caller checks)."""
    if not show or not show.get('title'):
        return None
    title = re.sub(r'\s*\((\d{4})\)\s*$', '', show['title']).strip()
    year = show.get('date') or (re.search(r'\((\d{4})\)\s*$', show['title']) or [None, ''])[1]
    ep = show.get('episode') or ''
    m = re.match(r'\s*(\d+)\s*\.\s*(\d+)', ep)               # xmltv_ns "season.episode." counts from zero
    if m:
        season, episode = int(m.group(1)) + 1, int(m.group(2)) + 1
        if (season, episode) == (1, 1) and year:             # real guides number a film "0.0." too: ask TMDb for a film first, then a series
            return ('either', title, year, season, episode)
        return ('tv', title, year, season, episode)
    m = re.search(r'S(\d+)\s*E(\d+)', ep, re.I)
    if m:
        return ('tv', title, year, int(m.group(1)), int(m.group(2)))
    kinds = ' '.join(show.get('category') or []).lower()
    if 'movie' in kinds or 'film' in kinds:
        return ('movie', title, year, None, None)
    return None
