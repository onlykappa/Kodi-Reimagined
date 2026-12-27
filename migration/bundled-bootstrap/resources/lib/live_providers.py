"""Built-in free live-TV providers and the local station streams of the person's area (DEC-104). No Kodi imports: `request(url) -> bytes` and the clock are injected.

A provider is a public playlist the app reads at run time (never copied into the app, never committed): the free ad-supported services (Pluto TV, Plex, Samsung TV
Plus, Roku Channel, Tubi) from BuddyChewChew/app-m3u-generator, and per-service lists from iptv-org/iptv (Unlicense) for Xumo Play and the networks' own free news streams
(ABC News Live, CBS News 24/7, PBS stations, local stations). They go through the same cache, guide, dedupe and fallback as the person's own playlists. Nothing here needs a
server of ours or a subscription. Not used: FastChannels (a server app), TV-Everywhere logins and DRM streams, and iptv-org's general list (bare-IP re-streams of pay TV).

Stations: a city's CBS, ABC, NBC and Fox stations (live_stations.py, about 45 markets) often publish a live stream on their own websites; only the stations of the area the person typed are read. The page is read for the stream's address every STATION_FRESH seconds
(addresses rotate); the last good address, or the one verified on 2026-12-09, is used when the page cannot be read."""
import json
import os
import re
import time

import live_playlist as lp
from reimagined_words import t

FAST = 'https://raw.githubusercontent.com/BuddyChewChew/app-m3u-generator/main/playlists/'
IPTV = 'https://raw.githubusercontent.com/iptv-org/iptv/master/streams/'
EPG = 'https://github.com/matthuisman/i.mjh.nz/raw/master/'
STATION_FRESH = 6 * 3600
STORE = 'live_stations.json'

PROVIDERS = (
    {'id': 'pluto', 'name': 'Pluto TV', 'url': FAST + 'plutotv_us.m3u', 'guide': EPG + 'PlutoTV/us.xml.gz'},
    {'id': 'plex', 'name': 'Plex Live TV', 'url': FAST + 'plex_us.m3u', 'guide': EPG + 'Plex/us.xml.gz'},
    {'id': 'samsung', 'name': 'Samsung TV Plus', 'url': FAST + 'samsungtvplus_us.m3u', 'guide': EPG + 'SamsungTVPlus/us.xml.gz'},
    {'id': 'roku', 'name': 'Roku Channel', 'url': FAST + 'roku_all.m3u', 'guide': EPG + 'Roku/all.xml.gz'},
    {'id': 'tubi', 'name': 'Tubi Live', 'url': FAST + 'tubi_all.m3u', 'guide': FAST + 'tubi_epg.xml'},
    {'id': 'xumo', 'name': 'Xumo Play', 'url': IPTV + 'us_xumo.m3u', 'guide': ''},
    {'id': 'abcnews', 'name': 'ABC News Live', 'url': IPTV + 'us_abcnews.m3u', 'guide': ''},
    {'id': 'cbsn', 'name': 'CBS News', 'url': IPTV + 'us_cbsn.m3u', 'guide': ''},
    {'id': 'pbs', 'name': 'PBS stations', 'url': IPTV + 'us_pbs.m3u', 'guide': ''},
    {'id': 'local', 'name': 'Local stations', 'url': IPTV + 'us_local.m3u', 'guide': ''},
    {'id': 'stirr', 'name': 'Stirr local', 'url': IPTV + 'us_stirr.m3u', 'guide': ''},
    {'id': 'stations', 'name': 'Station websites', 'url': 'stations://area', 'guide': '', 'kind': 'stations'},
)
IDS = tuple(p['id'] for p in PROVIDERS)
# a provider that is not integrated, and why (shown in the report and the log, not on screen)
UNSUPPORTED = {
    'localnow': 'Local Now has been shut down: localnow.com now redirects to another company (checked 2026-12-09).',
    'sling': 'Sling Freestream streams are Widevine DRM; the app does not play DRM.',
    'lg': 'LG Channels has no maintained public list; FastChannels reaches it through a reverse-engineered API that needs a server.',
    'zeam': 'No public playlist or API found in any of the three repositories.',
    'tve': 'TV-Everywhere channels (ABC, CNN, ESPN, Discovery ...) need a cable login; not attempted.',
}


def enabled(profile_data):
    """{provider id: bool} from the saved settings; every provider is on until the person turns the switch off."""
    off = set(profile_data.get('providers_off', [])) if isinstance(profile_data, dict) else set()
    return {i: (i not in off) for i in IDS}


def entries(data):
    """The provider playlists to read, as playlist dicts (like the person's own): name, url, guide, provider id."""
    if data.get('providers_all_off'):
        return []
    on = enabled(data)
    return [dict(p, provider=p['id']) for p in PROVIDERS if on.get(p['id'])]


def usable(channel):
    """Drop what cannot work from here: a stream the list itself marks geo-blocked."""
    return 'geo-blocked' not in (channel.get('quality') or '').lower()


# --- station websites ------------------------------------------------------------------------------------------------------------------------------
import live_stations as ls

STATIONS = tuple(
    {'key': c, 'name': '%s %s (%s)' % (name, city.title(), net), 'page': ls.PAGES.get(c, 'https://www.%s/' % site), 'must': (c, site.split('.')[0].split('/')[0]),
     'logo': '', 'seed': ls.SEEDS.get(c, ''), 'market': city, 'net': net}
    for city, (_alias, stations) in ls.MARKETS.items() for c, name, net, site in stations)


def market_of(area):
    """The market a typed area belongs to: 'Seattle, WA' -> 'seattle'; a suburb or nickname in the market's list works too. '' when the area is not one we know."""
    text = re.sub(r'\s+', ' ', (area or '').split(',')[0].strip().lower())
    if text in ls.MARKETS:
        return text
    for city, (alias, _s) in ls.MARKETS.items():
        if text in alias:
            return city
    return ''


def stations_for(area):
    city = market_of(area)
    return [s for s in STATIONS if s['market'] == city] if city else []


# stations looked at and not integrated (reasons for the report)
STATIONS_UNSUPPORTED = {
    'KAYU Fox 28': 'kayu.com has no live stream (its newscasts are made by another station).',
    'KSPS PBS': 'video.ksps.org streams through the PBS partner player, which has no public playlist.',
    'SWX Sports': 'swxlocalsports.com streams single games in its own player, not a channel.',
}
_M3U8 = re.compile(r'https?://[^"\'\s<>\\]+?\.m3u8[^"\'\s<>\\]*')


def find_stream(html, station):
    """The station's live-stream address in its web page: an .m3u8 whose address names the station. A query string (ad macros) is dropped when the bare address is
    in the page too. '' when the page has none."""
    found = [u.replace('&amp;', '&') for u in _M3U8.findall(html or '') if any(m in u.lower() for m in ((station['must'],) if isinstance(station['must'], str) else station['must']))]
    if not found:
        return ''
    bare = [u for u in found if '?' not in u]
    return (bare or sorted(found, key=len))[0]


_ICON = re.compile(r'<link[^>]+rel=["\'](?:apple-touch-icon(?:-precomposed)?|icon|shortcut icon)["\'][^>]*>', re.I)


def find_logo(html, page_url=''):
    """The station's own logo: the largest touch icon (else the icon) its page names, as an absolute address. '' when the page names none."""
    from urllib.parse import urljoin
    best, best_size = '', -1
    for tag in _ICON.findall(html or ''):
        href = re.search(r'href=["\']([^"\']+)["\']', tag, re.I)
        if not href or href.group(1).startswith('data:'):
            continue
        rel = re.search(r'rel=["\']([^"\']+)["\']', tag, re.I).group(1).lower()
        size = re.search(r'sizes=["\'](\d+)x\d+["\']', tag, re.I)
        rank = (1000 if 'apple' in rel else 0) + (int(size.group(1)) if size else 0)
        if rank > best_size and not href.group(1).lower().split('?')[0].endswith('.svg'):
            best, best_size = urljoin(page_url, href.group(1).replace('&amp;', '&')), rank
    return best


def _read(profile):
    try:
        with open(os.path.join(profile, STORE), encoding='utf-8') as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _write(profile, data):
    os.makedirs(profile, exist_ok=True)
    tmp = os.path.join(profile, STORE + '.tmp')
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(data, f)
    os.replace(tmp, os.path.join(profile, STORE))


def station_urls(profile, request, now=None, force=False, stations=None):
    """{station key: address}: the address found on the station's page (kept STATION_FRESH seconds), else the last good one, else the verified seed, else ''. A page that
    showed no stream is not asked again for STATION_FRESH seconds. The pages are read together."""
    from concurrent.futures import ThreadPoolExecutor
    now = time.time() if now is None else now
    saved = _read(profile)
    todo = [s for s in (STATIONS if stations is None else stations)
            if force or not (s['key'] in saved and now - float(saved[s['key']].get('at', 0)) < STATION_FRESH)]

    def scan(s):
        try:
            html = request(s['page']).decode('utf-8', 'replace')
            return find_stream(html, s), find_logo(html, s['page'])
        except Exception:
            return '', ''
    found = {}
    if todo:
        with ThreadPoolExecutor(max_workers=min(8, len(todo))) as pool:
            for s, got in zip(todo, pool.map(scan, todo)):
                found[s['key']] = got
    out, changed = {}, False
    for s in (STATIONS if stations is None else stations):
        rec = saved.get(s['key'], {})
        if s['key'] in found:
            url, logo = found[s['key']]
            saved[s['key']] = {'url': url or rec.get('url', ''), 'at': now, 'logo': logo or rec.get('logo', '')}
            changed = True
            url = url or rec.get('url') or s['seed']
        else:
            url = rec.get('url') or s['seed']
        out[s['key']] = url
    if changed:
        try:
            _write(profile, saved)
        except OSError:
            pass
    return out


def station_channels(profile, request, now=None, force=False, area=None):
    """The stations of the person's area as playlist channels (group 'Local news', the shape parse_m3u gives): only those whose stream address is known."""
    if area is None:
        import live_tv
        area = live_tv.load(profile).get('area', '')
    mine = stations_for(area)
    urls = station_urls(profile, request, now, force, mine)
    saved = _read(profile)
    return [{'name': s['name'], 'group': 'Local news', 'id': 'station-' + s['key'], 'logo': ls.LOGOS.get(s['key']) or saved.get(s['key'], {}).get('logo', ''), 'url': urls[s['key']],
             'quality': t('%s · Local news') % s['net']} for s in mine if urls.get(s['key'])]


def refresh_station(profile, request, url, now=None):
    """After a station address failed: read the page again at once. Returns the new address when it differs, else ''."""
    saved = _read(profile)
    key = next((k for k, v in saved.items() if v.get('url') == url), '') or next((s['key'] for s in STATIONS if s['seed'] == url), '')
    if not key:
        return ''
    new = station_urls(profile, request, now, force=True, stations=[s for s in STATIONS if s['key'] == key]).get(key, '')
    return new if new and new != url else ''
