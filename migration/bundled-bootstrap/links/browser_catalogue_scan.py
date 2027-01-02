"""Explicit in-app coverage scan. Separate from the 4-request health-check budget.

Follows published same-query next links; 100 pages, 15 minutes, 2-second gaps.
The native host retains each received page directly, including completed pages
before Stop. No JSON download or browser popup lease is needed for these jobs.
"""
import time

import browser_native_bridge as bridge


def run(profile, pages=5, cancel=lambda: False, permitted=lambda: True,
        progress=lambda value: None, request=bridge.request, clock=time.monotonic, sleep=time.sleep):
    if type(pages) is not int or not 1 <= pages <= 100:
        raise ValueError('Choose 1 to 100 pages')
    url = 'https://uindex.org/search.php?search=&c=0'
    signature = bridge.query_signature(url)
    deadline = clock() + 900
    visited, fingerprints, hashes = set(), set(), set()
    result = {'pages': 0, 'page_cap': pages, 'unique_hashes': 0, 'requests': 0, 'complete': False, 'reason': 'page-cap'}

    def stopped():
        return cancel() or not permitted() or clock() >= deadline

    for number in range(pages):
        if stopped():
            result['reason'] = 'stopped'
            break
        if not bridge.approved(url) or bridge.query_signature(url) != signature or url in visited:
            result['reason'] = 'unapproved-or-repeated-page'
            break
        visited.add(url)
        result['requests'] += 1
        try:
            value = request(profile, url, min(20, max(.01, deadline - clock())), stopped, permitted)
        except Exception:
            result['reason'] = 'stopped' if stopped() else 'browser-request-failed'
            break
        if stopped():
            result['reason'] = 'stopped'
            break
        if value.get('state') not in ('readable', 'empty'):
            result['reason'] = value.get('state') or 'unrecognized-page'
            break
        current = {row['torrent_hash'] for row in value['rows']}
        fingerprint = tuple(sorted(current))
        if current and fingerprint in fingerprints:
            result['reason'] = 'repeated-page'
            break
        fingerprints.add(fingerprint)
        hashes |= current
        result.update(pages=number + 1, unique_hashes=len(hashes))
        progress(dict(result))
        if value.get('next_rejected'):
            result['reason'] = 'unapproved-next-page'
            break
        next_url = value.get('next_url')
        if not next_url:
            result.update(reason='no-next-page', complete=True)
            break
        url = next_url
        if number + 1 < pages:
            until = clock() + 2
            while clock() < until and not stopped():
                sleep(min(.1, until - clock()))
    return result
