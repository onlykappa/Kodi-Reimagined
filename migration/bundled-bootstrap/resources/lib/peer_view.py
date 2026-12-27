"""Windows: the words of a download from peers (owner approved 2026-12-19, board 40 Design/windows-p2p-board/p2p-downloads.png, the proposed part).

The Library status row says speed down and up, peers connected and time left ("4.2 MB/s down · 0.3 up · 14 peers · about 6 min left"); while a swarm is
tried it says the version and how many peers were found. The sheet a row opens has eight tiles (Down, Up, Peers, Seeds, Done, Time left, Started, Saved to),
three steps (Found peers, Downloading, Ready for Kodi) and the VPN hint. Every number comes from Elementum's /torrents/list, read live on the PC 2026-12-19:
download_rate / upload_rate (KB/s), peers / peers_total, seeders / seeders_total, progress, size_bytes, total_download, added_time (Unix), status. Time left
is worked out here (the engine has no eta). Whether a VPN is on cannot be told on Windows (vpn_hint reads the interface list through libc's getifaddrs,
which the PC has not), so the hint line stays and no "VPN on" badge is drawn. The iPhone's rows and sheet are unchanged: windows() gates every use.
"""
import os
import time
from reimagined_words import t

HINT = 'Peers can be slow to find through a VPN. If it stalls, another version may start faster.'
GREEN, BLUE, GREY = 'FF30D158', 'FF0A84FF', 'FF3A3A3C'
MB = 1024.0 ** 2
GB = 1024.0 ** 3


def windows():
    return os.name == 'nt'


def _num(row, key):
    try:
        return float(row.get(key) or 0)
    except (TypeError, ValueError):
        return 0.0


def fields(torrent):
    """The engine row's extra numbers for a Library status row: up_rate in bytes/s, peers, seeds and when it was added."""
    return {'up_rate': _num(torrent, 'upload_rate') * 1024, 'peers': int(_num(torrent, 'peers')), 'peers_total': int(_num(torrent, 'peers_total')),
            'seeders': int(_num(torrent, 'seeders')), 'seeders_total': int(_num(torrent, 'seeders_total')), 'added': _num(torrent, 'added_time'),
            'got': _num(torrent, 'total_download'), 'peer': True}


def rate_text(rate):
    """'4.2 MB/s', '0.3 MB/s', '850 KB/s'."""
    rate = max(0.0, float(rate or 0))
    return '%.1f MB/s' % (rate / MB) if rate >= 0.1 * MB or rate == 0 else '%d KB/s' % round(rate / 1024)


def size_text(size):
    size = max(0.0, float(size or 0))
    return '%.1f GB' % (size / GB) if size >= GB else '%d MB' % round(size / MB)


def left_text(seconds):
    """'about 6 min', 'about 1 h 20 min', 'under a minute'; '' when it cannot be told."""
    seconds = float(seconds or 0)
    if seconds <= 0:
        return ''
    if seconds < 60:
        return t('under a minute')
    minutes = int(round(seconds / 60.0))
    if minutes < 60:
        return t('about %d min') % minutes
    return t('about %d h %d min') % (minutes // 60, minutes % 60) if minutes % 60 else t('about %d h') % (minutes // 60)


def short_left(seconds):
    """A tile is narrow: '<1 min', '6 min', '1 h 20 min'; '' when it cannot be told."""
    seconds = float(seconds or 0)
    if seconds <= 0:
        return ''
    if seconds < 60:
        return t('<1 min')
    minutes = int(round(seconds / 60.0))
    if minutes < 60:
        return t('%d min') % minutes
    return t('%d h %d min') % (minutes // 60, minutes % 60) if minutes % 60 else '%d h' % (minutes // 60)


def hint_for(live):
    """The VPN hint, only while the download is not running well (nothing arriving, or nobody connected); '' otherwise."""
    if live.get('state') in ('paused', 'paused_by_you') or live.get('paused'):
        return ''
    return t(HINT) if float(live.get('rate') or 0) <= 0 or int(live.get('peers') or 0) <= 0 else ''


def row_line(d):
    """The row's second line for a torrent the engine has: moving, paused, or waiting for peers."""
    size, progress = float(d.get('total') or 0), float(d.get('progress') or 0)
    if d.get('paused'):
        return t('Paused · %d%%') % int(progress) + (t(' · %s of %s') % (size_text(size * progress / 100), size_text(size)) if size else '')
    rate = float(d.get('rate') or 0)
    peers = int(d.get('peers') or 0)
    if rate <= 0:
        return t('Waiting for peers · %d of %d connected') % (peers, int(d.get('peers_total') or 0))
    parts = [t('%s down') % rate_text(rate), t('%s up') % rate_text(d.get('up_rate')).replace(' MB/s', '') if float(d.get('up_rate') or 0) else t('0 up'),
             t('%d peer' if peers == 1 else '%d peers') % peers]
    left = left_text(d.get('eta_s'))
    if left:
        parts.append(t('%s left') % left)
    return ' · '.join(parts)


def finding_line(data):
    """'Finding peers · version 2 of 5 · 6 found so far' while a swarm is tried (peer_download's state file)."""
    line = t('Connecting to peers · version %d of %d' if data.get('step') == 'data' else 'Finding peers · version %d of %d') % (int(data.get('number') or 1), int(data.get('of') or 1))
    found = int(data.get('peers') or 0)
    return line + (t(' · %d found so far') % found if found else '')


def clock(when):
    t = time.localtime(float(when))
    return '%d:%02d %s' % ((t.tm_hour % 12) or 12, t.tm_min, 'AM' if t.tm_hour < 12 else 'PM')


def tiles(live, size=0):
    """The sheet's eight tiles, in the board's order."""
    size = float(size or live.get('total') or 0)
    progress = float(live.get('pct') or live.get('progress') or 0)
    done = float(live.get('sent') or 0) or float(live.get('got') or 0) or size * progress / 100
    paused = live.get('state') in ('paused', 'paused_by_you') or bool(live.get('paused'))
    return [(t('Down'), t('Paused') if paused else rate_text(live.get('rate'))), (t('Up'), rate_text(live.get('up_rate'))),
            (t('Peers'), t('%d of %d') % (int(live.get('peers') or 0), int(live.get('peers_total') or 0))), (t('Seeds'), '%d' % int(live.get('seeders') or 0)),
            (t('Done'), size_text(done)), (t('Time left'), ('—' if paused else short_left(live.get('eta_s')) or t('working out'))),
            (t('Started'), clock(live['added']) if float(live.get('added') or 0) > 0 else '—'), (t('Saved to'), t('Library'))]


def steps(live):
    """Found peers (done), Downloading · 24% (blue while it moves), Ready for Kodi."""
    pct = float(live.get('pct') or live.get('progress') or 0)
    return [(t('Found peers'), GREEN), (t('Downloading · %d%%') % int(pct), BLUE), (t('Ready for Kodi'), GREY)]
