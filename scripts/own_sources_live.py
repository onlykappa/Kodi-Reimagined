"""Opt-in live probe of our own sports extractors (NOT part of CI). Read-only GETs; no login; small bodies only.

    python3 -B scripts/own_sources_live.py [--max-games 6] [--league NBA]

For each extractor (own_sources.EXTRACTORS) it reports: reachable (the listing answered), events listed, events matched to a live/upcoming ESPN game today, a verified
playlist found (answered as #EXTM3U), and the picture size and bitrate sports_source_check.probe measures. A blocked host (proxy refusal, Cloudflare, 403) is
reported as such and not worked around. Prints no stream addresses, only host names and counts. The desktop rig plays no video, so streams are judged by playlist and
segment timing only.
"""
import argparse
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlsplit
import shared_files

sys.path.insert(0, str(shared_files.LIB))
import own_sources as o            # noqa: E402
import sports_espn                 # noqa: E402
import sports_source_check as sc   # noqa: E402
import sports_source_probe as probe  # noqa: E402


def reason(error):
    code = getattr(error, 'code', None)
    if code:
        return 'HTTP %s%s' % (code, ' (blocked?)' if code in (403, 407, 429, 503) else '')
    return type(error).__name__ + ': ' + str(error)[:80]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--max-games', type=int, default=6)
    ap.add_argument('--league', default='')
    args = ap.parse_args()
    espn = sports_espn.EspnProvider()
    espn.refresh(block=True)
    games = [g for g in espn.live_games() + espn.upcoming_games() if not args.league or g['league'] == args.league][:args.max_games]
    print('ESPN games considered: %d' % len(games))
    for cls in o.EXTRACTORS:
        ext = cls()
        print('\n== extractor %s' % ext.key)
        try:
            events = ext.events(lambda url, headers=None: o.real_fetch(url, headers))
            print('  reachable: yes, events listed: %d' % len(events))
        except Exception as error:
            print('  reachable: NO (%s)' % reason(error))
            continue
        for game in games:
            matched = o.pick(game, events, time.time())
            line = '  %s %s @ %s: matched=%d' % (game['league'], game['away'].get('name'), game['home'].get('name'), len(matched))
            if not matched:
                print(line)
                continue
            notes = []
            found = o.one_extractor(ext, game, lambda url, headers=None: o.real_fetch(url, headers), time.time(), notes.append)
            print(line + ' playlists=%d viewers=%s' % (len(found), [s['viewers'] for s in found]))
            for s in found:
                address = s['address']
                result = sc.probe_result(probe.fetch, address, {'Referer': s.get('referer') or '', 'User-Agent': o.UA}, time.monotonic)
                print('    %s: %s %sp %s kbps ratio %.1f %s' % (urlsplit(address).hostname, result['state'], result['height'], result['kbps'], result['ratio'], result['why']))


if __name__ == '__main__':
    main()
