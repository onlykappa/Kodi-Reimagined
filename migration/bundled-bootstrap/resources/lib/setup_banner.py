"""The banner at the top of Home the next time the app opens (owner-approved docs/design/sign-in-pages-mockups.html, screen 3).

"Google Drive needs you to sign in. Videos from Drive will not play until you do." with Sign in (straight to the sign-in page) and Not now (hides it
for a day). Shown once per app start, for the first service that needs the person again (yellow), else the first required one (red).
Plain Python: the clock and the file are passed in.
"""
import json
import os
from reimagined_words import t

DAY = 24 * 3600
FILE = 'setup-banner.json'
WORDS = {   # key: (title when signed in before, title when never signed in, what will not work)
    'alldebrid': ('AllDebrid needs you to sign in', 'Sign in to AllDebrid', 'Without it, shows stream by torrent. Use a VPN.'),
    'drive': ('Google Drive needs you to sign in', 'Sign in to Google Drive', 'Videos from Drive will not play until you do.'),
}


def pick(rows):
    """The banner for the card's rows (setup_items.Tracker rows), or None: yellow first, then red."""
    for row in rows:      # the subscription ended: the banner the owner approved (set-up-kodi-subscription-mockups.html, screen 3)
        if row['kind'] == 'yellow' and row['key'] == 'alldebrid' and row.get('tag') == 'SUBSCRIBE':
            return {'key': row['key'], 'title': t('Your AllDebrid subscription ended'), 'sub': t('Kodi is using torrents instead, so some streams may start slower.'), 'action': row['action']}
    for kind in ('yellow', 'red'):
        for row in rows:
            if row['kind'] == kind and row['key'] in WORDS:
                again, first, sub = (t(w) for w in WORDS[row['key']])
                return {'key': row['key'], 'title': again if kind == 'yellow' else first, 'sub': sub, 'action': row['action']}
    return None


def hidden_until(profile):
    try:
        with open(os.path.join(profile, FILE), encoding='utf-8') as handle:
            return float(json.load(handle).get('until') or 0)
    except (OSError, ValueError, TypeError, AttributeError):
        return 0.0


def dismiss(profile, now):
    """Not now: hide the banner for a day."""
    try:
        os.makedirs(profile, exist_ok=True)
        with open(os.path.join(profile, FILE), 'w', encoding='utf-8') as handle:
            json.dump({'until': now + DAY}, handle)
    except OSError:
        pass


def properties(banner):
    banner = banner or {}
    return {'KodiIOS.SetupBanner.title': banner.get('title', ''), 'KodiIOS.SetupBanner.sub': banner.get('sub', ''),
            'KodiIOS.SetupBanner.action': banner.get('action', '')}
