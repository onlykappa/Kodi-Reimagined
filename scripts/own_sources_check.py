"""Source checker that needs no ESPN game and no Kodi (NOT part of CI; read-only GETs, no login, no secrets).

    python3 -B scripts/own_sources_check.py [--per-site 3] [--examine 10] [--site fawa] [--write-docs] [--label "sandbox network"]

For each ported site (own_sources.EXTRACTORS) it reads the site's OWN listing (every event it shows, not only ESPN matches), picks up to --per-site channels that look
live, resolves each one the way the app does (embed chain -> playlist), verifies the playlist (#EXTM3U), then fetches 2 media segments and reports per channel:
resolved, playlist ok, segment bytes, measured kbps, picture size (sports_source_check.probe), time to first segment, and whether it needed the local proxy.
A per-site table follows (channels listed / resolved / playable / median kbps / median time to first segment). Candidate sites that are not ported get a listing probe
only, so a dead one is dropped with evidence. A host that answers 403/429 is recorded and left alone, never worked around. Requests are spaced (about 2 a second at
most, one site at a time); no stream address is printed, only host names and counts. --write-docs replaces the dated block between the markers in docs/SCRAPERS.md.
"""
import argparse
import json
import re
import statistics
import sys
import time
import urllib.error
from pathlib import Path
from urllib.parse import urlsplit
import shared_files

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(shared_files.LIB))
import own_sources as o  # noqa: E402
import sports_source_check as sc  # noqa: E402
import sports_source_probe as probe  # noqa: E402

BEGIN, END = '<!-- own-sources-check:begin -->', '<!-- own-sources-check:end -->'
SPACING = 0.5          # seconds between two requests of this tool (2 a second at most)
SEGMENTS = 2
CANDIDATES = [         # sites that are not (or not only) a ported extractor: one listing request each (name, url)
    ('streameast.ga', 'https://streameast.ga/'),
    ('v2.streameast.ga', 'https://v2.streameast.ga/'),
    ('stream-east.org', 'https://stream-east.org/'),
    ('streameast.vg', 'https://streameast.vg/'),
    ('streameast.cool', 'https://streameast.cool/'),
    ('gooz.aapmains.net', 'https://gooz.aapmains.net/'),
    ('reedstreams.pk', 'https://reedstreams.pk/'),
    ('reedstreams.to', 'https://reedstreams.to/'),
    ('rockylive.st', 'https://rockylive.st/'),
    ('onhockey.tv', 'https://onhockey.tv/'),
    ('cdnsport.ru', 'https://cdnsport.ru/'),
    ('streamsports99.su', 'https://streamsports99.su/'),
    ('streamcenter.st', 'https://streamcenter.st/'),
    ('streamscenter.st', 'https://streamscenter.st/'),
    ('totalsportekl.is', 'https://totalsportekl.is/'),
    ('totalsporteke.st', 'https://totalsporteke.st/'),
    ('isportsurge.ws', 'https://isportsurge.ws/'),
    ('methstreams.gs', 'https://methstreams.gs/'),
    ('embedsports.top', 'https://embedsports.top/'),
    ('embedsport.live', 'https://embedsport.live/'),
    ('ihdstreams.top', 'https://ihdstreams.top/'),
    ('mut.st', 'https://mut.st/'),
    ('topembed.pw', 'https://topembed.pw/'),
    ('cdnlivetv.tv', 'https://cdnlivetv.tv/'),
    ('kingdome.li', 'https://kingdome.li/'),
    ('damitv.st', 'https://damitv.st/'),
    ('720pstream.cx', 'https://720pstream.cx/'),
    ('givemenbastreams.com', 'https://givemenbastreams.com/'),
    ('givemenflstreams.com', 'https://givemenflstreams.com/'),
    ('flyembed.cfd', 'https://flyembed.cfd/'),
    ('tim-streams.com', 'https://tim-streams.com/'),
    ('volokit2.fun', 'https://volokit2.fun/'),
    ('nbawebcast.app', 'https://nbawebcast.app/'),
    ('playoffsstream.com', 'https://playoffsstream.com/'),
    ('blogs.st', 'https://blogs.st/'),
    ('soccerbox.st', 'https://soccerbox.st/'),
    ('mybuffstreams.plus/home7 (Buffstreams)', 'https://mybuffstreams.plus/home7'),
    ('livetv.sx/enx/', 'https://livetv.sx/enx/'),
    ('sportsbite.org', 'https://sportsbite.org/'),
    ('thedaddy.li', 'https://thedaddy.li/'),
    ('ntv.cx/matches/raptor', 'https://ntv.cx/matches/raptor'),
    ('www.fctv33go.quest', 'https://www.fctv33go.quest/'),
    ('strmcrnr.st', 'https://strmcrnr.st/'),
    ('streamfree.top', 'https://streamfree.top/'),
    ('roxiestreams.cc (status page)', 'https://roxiestreams.cc/'),
    ('roxiestreams.info', 'https://roxiestreams.info/'),
    ('roxiestreams.su', 'https://roxiestreams.su/'),
    ('crackstreams.io/index-v73', 'https://crackstreams.io/index-v73'),
    ('www.fawanews.sc', 'https://www.fawanews.sc/'),
    ('soccer100.st', 'https://soccer100.st/'),
]


def reason(error):
    code = getattr(error, 'code', None)
    if code:
        return 'HTTP %s%s' % (code, ' (blocked)' if code in (403, 407, 429) else '')
    return type(error).__name__ + ((': ' + str(error)[:60]) if str(error) else '')


class Polite:
    """fetch with a gap between requests and a stop for a site that blocks."""
    def __init__(self):
        self.last, self.blocked, self.count, self.refused = 0.0, None, 0, 0

    def __call__(self, url, headers=None, timeout=None):
        gap = SPACING - (time.monotonic() - self.last)
        if gap > 0:
            time.sleep(gap)
        self.last = time.monotonic()
        self.count += 1
        try:
            answer = o.real_fetch(url, headers, timeout or o.STEP)
            self.refused = 0
            return answer
        except urllib.error.HTTPError as error:
            self.refused = self.refused + 1 if error.code == 403 else 0
            if error.code == 429 or (error.code == 403 and self.refused >= 3):      # one 403 can be a single channel with nothing on air; three in a row is a block
                self.blocked = error.code
            raise


def looks_live(event, now):
    start = event.get('start')
    if event.get('live_only'):
        return True
    return bool(start) and now - 2.5 * 3600 <= start <= now + o.LIVE_SOON


def media_check(fetch_bytes, address, headers):
    """Time the first playlist answer and fetch SEGMENTS media segments: -> dict."""
    out = {'playlist_ok': False, 'segments': 0, 'bytes': 0, 'kbps': 0, 'first': None, 'why': ''}
    began = time.monotonic()
    try:
        status, body, _ = fetch_bytes(address, headers, 12, 400000)
    except OSError as error:      # a read timeout is an answer too (the site did not serve), not a reason to stop the whole table
        out['why'] = 'playlist: ' + type(error).__name__
        return out
    text = body.decode('utf-8', 'replace') if status == 200 else ''
    if not o.is_playlist(text):
        out['why'] = 'playlist answered %s' % status
        return out
    out['playlist_ok'] = True
    base = address
    variants = sc.parse_master(text, address)
    if variants:
        best = variants[0]
        status, body, _ = fetch_bytes(best['uri'], headers, 12, 400000)
        if status != 200:
            out['why'] = 'media playlist answered %s' % status
            return out
        base, text = best['uri'], body.decode('utf-8', 'replace')
    media = sc.parse_media(text, base)
    if not media:
        out['why'] = 'playlist has no segments'
        return out
    spent, seconds = 0.0, 0.0
    for length, uri in media[-SEGMENTS:]:          # newest segments: what a player would fetch
        time.sleep(SPACING)
        try:
            status, data, took = fetch_bytes(uri, headers, 12, 12 * 1024 * 1024)      # 1080p segments of some sites are 5-7 MB
        except OSError as error:
            out['why'] = 'segment: ' + type(error).__name__
            break
        if status != 200 or not data:
            out['why'] = 'segment answered %s' % status
            break
        if out['first'] is None:
            out['first'] = round(time.monotonic() - began, 2)
        out['segments'] += 1
        out['bytes'] += len(data)
        spent += took
        seconds += length or 2.0
    if out['segments'] and seconds:
        out['kbps'] = int(out['bytes'] * 8 / seconds / 1000)
    return out


def check_site(cls, per_site, examine, now):
    ext = cls()
    site = {'site': cls.__name__, 'key': ext.key, 'listed': 0, 'live_looking': 0, 'resolved': 0, 'playable': 0, 'channels': [], 'note': ''}
    polite = Polite()
    try:
        events = ext.events(polite)
    except Exception as error:
        site['note'] = 'listing failed: ' + reason(error)
        return site
    site['listed'] = len(events)
    live = sorted((e for e in events if looks_live(e, now)), key=lambda e: abs(now - 3000 - (e.get('start') or now)))      # nearest to "started 50 minutes ago" first
    site['live_looking'] = len(live)
    tried = 0
    for event in live:
        if len([c for c in site['channels'] if c['resolved']]) >= per_site or tried >= examine or polite.blocked:
            break
        tried += 1
        began = time.monotonic()
        row = {'resolved': False, 'playlist_ok': False, 'bytes': 0, 'kbps': 0, 'height': 0, 'first': None, 'proxy': False, 'host': '', 'why': ''}
        try:
            streams = ext.streams(event, polite)
        except Exception as error:
            row['why'] = reason(error)
            site['channels'].append(row)
            continue
        if not streams:
            row['why'] = 'no stream (off air or not live)'
            site['channels'].append(row)
            continue
        stream = streams[0]
        row.update(resolved=True, host=urlsplit(stream['address']).hostname or '', proxy=bool(stream.get('embed')))
        headers = {'Referer': stream.get('referer') or '', 'User-Agent': o.UA}
        address = stream['address']
        if row['proxy']:                                  # the player would be given the local proxy's address
            import own_proxy
            address, headers = own_proxy.shared().open(stream['embed'], stream.get('embed_referer') or ''), {}
        media = media_check(probe.fetch, address, headers)
        measured = sc.probe(probe.fetch, address, headers)
        row.update(playlist_ok=media['playlist_ok'], bytes=media['bytes'], kbps=media['kbps'] or measured['kbps'], height=measured['height'],
                   first=media['first'],
                   why=media['why'] or measured['why'])
        row['ok'] = media['segments'] >= 1
        site['resolved'] += 1
        site['playable'] += 1 if row['ok'] else 0
        site['channels'].append(row)
    if polite.blocked:
        site['note'] = 'blocked: HTTP %s, left alone' % polite.blocked
    site['requests'] = polite.count
    return site


def probe_candidate(name, url):
    polite = Polite()
    row = {'name': name, 'url': urlsplit(url).netloc, 'result': ''}
    try:
        final, body = polite(url, {'Referer': url})
        row['result'] = 'answers (%d bytes) at %s' % (len(body), urlsplit(final).netloc)
        feeds = re.findall(r'href="(https://[^"/]+/event/[^"]+)"', body)
        embeds = re.findall(r'<iframe[^>]+src="(https://[^"]+)"', body)
        entries = len(re.findall(r'"t":"', body))
        if entries:
            row['result'] += ', %d listed events' % entries
        if feeds:
            row['result'] += ', feed hosts: ' + ', '.join(sorted({urlsplit(f).netloc for f in feeds})[:3])
        elif embeds:
            row['result'] += ', embed hosts: ' + ', '.join(sorted({urlsplit(f).netloc for f in embeds})[:3])
    except Exception as error:
        row['result'] = reason(error)
    return row


def domain_rows():
    """What own_domains finds for every site it knows, with at most MAX_TRY contacts each (the owner's address first)."""
    import own_domains
    polite = Polite()
    resolver = own_domains.Domains(polite)
    rows = []
    for name, spec in own_domains.SITES.items():
        found = resolver.resolve(name)
        rows.append({'site': name, 'known': spec['known'][0], 'found': found or '-', 'tried': len(resolver.tried.get(name, ())), 'changed': bool(found) and found != spec['known'][0]})
    return rows, resolver.state['changes']


def median(values):
    values = [v for v in values if v]
    return int(statistics.median(values)) if values else 0


def table(sites, candidates, label, when, domains=None, changes=None):
    lines = ['%s' % BEGIN, '', '### Source checker run (`scripts/own_sources_check.py`), %s, %s' % (when, label), '',
             'Each site\'s own listing, not ESPN matches. "Live-looking" = listed as on now (or starting within 15 min). "Playable" = playlist verified and at least one segment fetched.', '',
             '| Site | Listed | Live-looking | Resolved | Playable | Median kbps | Median time to first segment (s) | Needed proxy | Note |', '|---|---|---|---|---|---|---|---|---|']
    for s in sites:
        rows = [c for c in s['channels'] if c.get('ok')]
        firsts = [c['first'] for c in rows if c['first']]
        lines.append('| %s | %d | %d | %d | %d | %s | %s | %s | %s |' % (
            s['site'], s['listed'], s['live_looking'], s['resolved'], s['playable'], median([c['kbps'] for c in rows]) or '-',
            ('%.1f' % statistics.median(firsts)) if firsts else '-', 'yes' if any(c['proxy'] for c in s['channels']) else 'no', s['note'] or '-'))
    lines += ['', '| Channel | Site | Resolved | Playlist ok | Segment bytes | kbps | Picture | First segment (s) | Proxy | Host | If not |', '|---|---|---|---|---|---|---|---|---|---|---|']
    for s in sites:
        for n, c in enumerate(s['channels'], 1):
            lines.append('| %d | %s | %s | %s | %d | %s | %s | %s | %s | %s | %s |' % (
                n, s['site'], 'yes' if c['resolved'] else 'no', 'yes' if c['playlist_ok'] else 'no', c['bytes'], c['kbps'] or '-',
                ('%dp' % c['height']) if c['height'] else '-', c['first'] if c['first'] else '-', 'yes' if c['proxy'] else 'no', c['host'] or '-', c['why'] or '-'))
    if candidates:
        lines += ['', '| Candidate (not ported) | Listing probe |', '|---|---|']
        lines += ['| %s | %s |' % (c['name'], c['result']) for c in candidates]
    if domains:
        lines += ['', '| Site (own_domains) | First known address | Serving now | Candidates contacted | Moved |', '|---|---|---|---|---|']
        lines += ['| %s | %s | %s | %d | %s |' % (r['site'], r['known'], r['found'], r['tried'], 'yes' if r['changed'] else 'no') for r in domains]
    if changes:
        lines += ['', 'Address changes seen (old -> new, date): ' + '; '.join('%s: %s -> %s, %s' % tuple(c) for c in changes)]
    lines += ['', END]
    return '\n'.join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--per-site', type=int, default=3, help='channels resolved per site (polite cap)')
    ap.add_argument('--examine', type=int, default=10, help='listed channels looked at per site at most')
    ap.add_argument('--site', default='', help='only the extractor whose class name contains this (case-insensitive)')
    ap.add_argument('--no-candidates', action='store_true')
    ap.add_argument('--no-domains', action='store_true')
    ap.add_argument('--write-docs', action='store_true', help='replace the marked block in docs/SCRAPERS.md')
    ap.add_argument('--label', default='sandbox network', help='where this ran (sandbox network, desktop rig, phone)')
    args = ap.parse_args()
    now = time.time()
    when = time.strftime('%Y-%m-%d %H:%M UTC', time.gmtime(now))
    sites = []
    for cls in o.EXTRACTORS:
        if args.site and args.site.lower() not in cls.__name__.lower():
            continue
        print('checking %s ...' % cls.__name__, file=sys.stderr)
        sites.append(check_site(cls, args.per_site, args.examine, now))
    candidates = [] if args.no_candidates or args.site else [probe_candidate(n, u) for n, u in CANDIDATES]
    try:
        import own_proxy
        own_proxy.stop_shared()
    except Exception:
        pass
    domains, changes = ([], []) if args.no_domains or args.site else domain_rows()
    text = table(sites, candidates, args.label, when, domains, changes)
    print(text)
    if args.write_docs:
        path = ROOT / 'docs/SCRAPERS.md'
        doc = path.read_text()
        if BEGIN in doc and END in doc:
            doc = doc[:doc.index(BEGIN)] + text + doc[doc.index(END) + len(END):]
        else:
            doc = doc.rstrip('\n') + '\n\n' + text + '\n'
        path.write_text(doc)
        print('written to docs/SCRAPERS.md', file=sys.stderr)


if __name__ == '__main__':
    main()
