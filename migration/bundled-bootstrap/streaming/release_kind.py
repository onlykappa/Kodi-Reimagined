"""What a release name says about the kind of file, never about the title. No Kodi.

3D (PC, 2026-12-30: a "1080p" of Mad Max played as two pictures side by side): such a version is left out before the card, the ranking and the search for a link; it is only used when nothing
else exists. Only what stands behind the title and the year counts, so "Step Up 3D" is a film like any other, and only whole tags do."""
import re

_WORD = r'(?<![a-z0-9])(?:%s)(?![a-z0-9])'
# These say it by themselves. "OU" and "TAB" are words of other languages and "SBS" is a Korean channel: they count beside "3D" only, SBS also for a film.
STEREO = re.compile(_WORD % r'(?:h|f|half|full)[ ._-]?(?:sbs|ou|tab)|bd[ ._-]?3d|3d[ ._-]?bd|mk3d|mvc|side[ ._-]?by[ ._-]?side|(?:half[ ._-]?)?over[ ._-]?under', re.I)
THREE_D = re.compile(_WORD % r'3-?d', re.I)
SBS = re.compile(_WORD % r'sbs', re.I)
EPISODE = re.compile(r'(?<![a-z0-9])(?:s\d{1,3}[ ._-]?e\d{1,4}|s\d{1,2}|\d{1,2}x\d{2,3}|season[ ._-]?\d+)(?![a-z0-9])', re.I)
YEAR = re.compile(r'(?<!\d)(?:19[2-9]\d|20[0-4]\d)(?!\d)')
PICTURE = re.compile(_WORD % r'(?:2160|1440|1080|720|576|540|480|360)[pi]|4k|uhd|blu[ ._-]?ray|bd[ ._-]?rip|br[ ._-]?rip|web(?:[ ._-]?(?:dl|rip))?|hdtv|dvd(?:[ ._-]?rip)?|remux', re.I)


def _after_title(name, titles):
    """The place where the longest of `titles` ends in the name, or None."""
    best = None
    for title in titles or ():
        words = re.findall(r'[^\W_]+', str(title))
        found = re.search(r'(?<![^\W_])' + r'[\W_]*'.join(re.escape(w) for w in words) + r'(?![^\W_])', name, re.I) if words else None
        if found and (best is None or found.end() > best):
            best = found.end()
    return best


def tail(name, titles=()):
    """The part of a release name that says what kind of file it is: behind the title when that is known, else behind the year, the episode number or the first word about the picture."""
    name = str(name or '')
    at = _after_title(name, titles)
    if at is None:
        starts = [m.start() for m in (p.search(name, 1) for p in (YEAR, EPISODE, PICTURE)) if m]
        if not starts:
            return ''
        at = min(starts)
    return name[at:]


def three_d(name, titles=()):
    """True for a release with two pictures (side by side, one above the other, or a 3D disc)."""
    rest = tail(name, titles)
    if STEREO.search(rest):
        return True
    if EPISODE.search(str(name or '')):       # an episode's own title stands behind its number ("S02E05.3D.Printing"): only behind the first word about the picture
        found = PICTURE.search(rest)
        return bool(found and THREE_D.search(rest[found.start():]))
    return bool(THREE_D.search(rest) or SBS.search(rest))


def stereo(item, titles=()):
    """three_d for a found file: its release name or the name of the file inside it, each read by itself (the title stands in both)."""
    return any(three_d(item.get(field), titles) for field in ('name', 'file_name'))


def without_3d(items, titles=(), log=None):
    """The rows without 3D versions; every row when there is nothing else."""
    rows = list(items)
    flat = [i for i in rows if not stereo(i, titles)]
    if flat and len(flat) < len(rows) and log:
        try:
            log('left out %d version(s) in 3D' % (len(rows) - len(flat)))
        except Exception:
            pass
    return flat or rows


# What may stand in the log: these tags and nothing else, so no title, no group and no site ever gets there.
TAGS = re.compile(_WORD % (r'(?:2160|1440|1080|720|576|540|480|360)[pi]|4k|uhd|blu[ ._-]?ray|bd[ ._-]?(?:rip|remux)?|br[ ._-]?rip|web(?:[ ._-]?(?:dl|rip))?|hdtv|sdtv|dvd(?:[ ._-]?rip|9|5)?|remux|hd[ ._-]?rip'
                           r'|x26[45]|h[ ._-]?26[45]|hevc|avc|av1|xvid|divx|10[ ._-]?bits?|hi10p?|hdr(?:10\+?)?|dv|dovi|3-?d|(?:h|half)[ ._-]?(?:sbs|ou)|sbs|mvc|imax|extended|remastered'
                           r'|cam|hd[ ._-]?cam|ts|hd[ ._-]?ts|scr|hc|hardsubs?|hardsub(?:bed)|chs|cht|big5|gb|korsub|multi(?:[ ._-]?subs?)?|dual[ ._-]?audio|dubbed|subbed|vostfr|raw'
                           r'|eng(?:lish)?|jpn?|japanese|rus(?:sian)?|ita(?:lian)?|french|german|spanish|latino|hindi|chinese|korean|complete|batch|season'), re.I)


def kind(name, titles=()):
    """'1080p bluray x264 3d half-sbs' for the log, or 'no words about it'."""
    seen = []
    for found in TAGS.finditer(tail(name, titles)):
        word = found.group(0).lower().replace(' ', '-').replace('_', '-').replace('.', '-')
        if word not in seen:
            seen.append(word)
    return ' '.join(seen[:14]) or 'no words about it'


def one_picture(xbmc):
    """There was nothing but a 3D version: Kodi shows one of its two pictures instead of asking which way (its own setting "Playback mode of stereoscopic videos"). Another choice than "Ask" stays."""
    import json

    def rpc(method, **params):
        return json.loads(xbmc.executeJSONRPC(json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params})))
    name = 'videoplayer.stereoscopicplaybackmode'
    if (rpc('Settings.GetSettingValue', setting=name).get('result') or {}).get('value') != 0:
        return False
    return rpc('Settings.SetSettingValue', setting=name, value=2).get('result') is True
