"""Reported index names only. Never retain arbitrary response text or URLs."""
import re

_SITES = ('1337x', 'The Pirate Bay', 'TPB', 'YTS', 'YIFY', 'EZTV', 'RARBG',
          'TheRARBG', 'TorrentGalaxy', 'TGx', 'LimeTorrents', 'KickassTorrents',
          'KAT', 'Nyaa', 'NyaaSi', 'AnimeTosho', 'TorrentFunk', 'TorrentDownloads',
          'TorrentDownload', 'Torlock', 'Torrentz2', 'Rutor', 'RuTracker',
          'BitSearch', 'MagnetDL', 'BTDigg', 'Demonoid', 'BT4G', 'SolidTorrents',
          'YourBittorrent', 'TokyoTosho', 'AniDex', 'UnionDHT', 'Comando',
          'Bludv', 'Torrent9', 'MejorTorrent', 'Wolfmax4k', 'Cinecalidad',
          'NekoBT', 'TsukiHime', 'SubsPlease', 'ShowRSS', 'MediaFusion')
_ALIASES = {re.sub(r'[^a-z0-9]', '', s.lower()): s for s in _SITES}
_ALIASES.update({'tpb': 'The Pirate Bay', 'yify': 'YTS', 'tgx': 'TorrentGalaxy',
                 'nyaasi': 'Nyaa', 'kat': 'KickassTorrents'})


def names(values):
    """Bounded, fixed vocabulary; unknown labels are not guessed."""
    if not isinstance(values, (list, tuple)):
        return []
    found = set()
    for value in values[:120]:
        if not isinstance(value, str) or len(value) > 64:
            continue
        key = re.sub(r'[^a-z0-9]', '', value.lower())
        if key in _ALIASES:
            found.add(_ALIASES[key])
    return sorted(found)


def reported(item):
    """Use explicit metadata or Torrentio's gear-labelled tracker field only."""
    values = [item.get('source'), item.get('tracker')]
    for field in ('sources', 'trackers'):
        if isinstance(item.get(field), list):
            values.extend(item[field][:40])
    for field in ('title', 'description'):
        text = item.get(field)
        if isinstance(text, str):
            values.extend(re.findall(r'\u2699\ufe0f?\s*([^\n\r|\U0001f4be\U0001f464\U0001f465]{1,64})', text[:8192]))
    return names([v.strip() for v in values if isinstance(v, str)])


def reported_labels(item):
    """Untrusted upstream names for review only; URLs, headers and secrets are rejected."""
    values = [item.get('source'), item.get('tracker')]
    for field in ('sources', 'trackers'):
        if isinstance(item.get(field), list):
            values.extend(item[field][:40])
    for field in ('title', 'description'):
        text = item.get(field)
        if isinstance(text, str):
            values.extend(re.findall(r'\u2699\ufe0f?\s*([^\n\r|\U0001f4be\U0001f464\U0001f465]{1,64})', text[:8192]))
    return sorted({value.strip() for value in values[:120] if isinstance(value, str)
                   and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9 ._+-]{0,63}', value.strip())
                   and not re.search(r'[A-Za-z0-9_-]{24,}', value)
                   and value.strip().lower() not in ('unknown', 'default', 'direct', 'public', 'torrent', 'torrents')})
