"""Configuration of the operator's Stremio endpoint, not a directory scraper.

The public configure page documents file-asc and limit=2. Up to two filtered main
candidates are checked sequentially, stopping at the first verified file. No TMDb key, proxy,
user setup, or alternate media host. Software plumbing does not establish
distribution rights for the endpoint's catalogue. Playback acceptance is still
required on the actual release build and devices.
"""
import base64
import urllib.parse

ORIGIN = 'https://st.111477.xyz'
REFILL_SECONDS = 300      # its status page: request tokens refill one every five minutes
CONFIG = 'https://a.111477.xyz/::sort=file-asc::limit=2'
BASE = ORIGIN + '/config/' + base64.urlsafe_b64encode(CONFIG.encode('utf-8')).decode('ascii').rstrip('=')
# The third member is local policy, never sent as addon configuration.
ENDPOINT = (BASE, {}, {'p2p_allowed': True, 'max_candidates': 2, 'filter_non_feature': True, 'workers': 1, 'site': '111477', 'plan_limit_reset_utc': True})


def theirs(hosts):
    """Is one of these hosts (families) where its films come from? They play from addresses under workers.dev, without its own name in them (seen in every play, 2026-12-31)."""
    return any(str(name).split('.')[0] == '111477' or str(name) == 'workers.dev' for name in hosts or ())


def notice(candidates):
    """'' | 'blocked' | 'limit'. A refused connection is answered with one "stream" that points at the site's own status page instead of a film (seen with a VPN on,
    2026-12-26: title "Spammy IP", page /slowdown; the page says VPN, hosting and datacenter addresses are banned, and the same page covers an empty request quota)."""
    for item in candidates or []:
        try:
            url = urllib.parse.urlsplit(str(item.get('url') or ''))
        except ValueError:
            continue
        if url.hostname == urllib.parse.urlsplit(ORIGIN).hostname and url.path.rstrip('/') == '/slowdown':
            return 'blocked' if 'spammy ip' in str(item.get('name') or '').lower() else 'limit'
    return ''
