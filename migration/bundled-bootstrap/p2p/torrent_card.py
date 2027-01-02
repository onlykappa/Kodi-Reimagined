"""Elementum's "Buffering (0.00%) | ... D:0kB/s S:0/6 P:8/10 <file name>" progress box as the app's own Searching-style card (owner, 2026-12-03, iPhone 7 photo,
mockup docs/design/torrent-opening-mockups.html boards 1-3). Elementum draws that box with Kodi's DialogConfirm window, which the skin already restyles. This module reads the
box's heading and text, parses them and sets Window(home) properties IOSTorrent.* that the skin reads; the skin hides the raw text while a torrent box is up. The box itself
stays open (closing it could cancel the stream); Cancel on the card is the box's own Cancel. Free of Kodi apart from the callables passed in, so it is tested here.
"""
import re
from reimagined_words import t

HEADING = 'elementum'
PREFIX = 'IOSTorrent.'
SLOW_AFTER = 30   # seconds at 0 % before "Taking longer than usual"
KEYS = ('Active', 'Kicker', 'Title', 'Line.1.Text', 'Line.1.Count', 'Line.1.State', 'Line.2.Text', 'Line.2.Count', 'Line.2.State',
        'Line.3.Text', 'Line.3.Count', 'Line.3.State', 'Pct', 'Hint')
TAGS = re.compile(r'\[/?(?:COLOR|B|I|UPPERCASE|LOWERCASE|CAPITALIZE)[^\]]*\]', re.I)
EPISODE = re.compile(r'^(?P<name>.+?)[. _-]+S(?P<s>\d{1,2})E(?P<e>\d{1,3})', re.I)
YEAR = re.compile(r'^(?P<name>.+?)[. _(-]+(?P<y>(?:19|20)\d\d)\b')
QUALITY = re.compile(r'(2160p|4k|1080p|720p|480p)', re.I)
HINT = 'Torrents start slower than AllDebrid. A P2P VPN helps, or pick another version.'
NO_PEERS_HINT = 'Few people are sharing this one. The app moves to the next version on its own.'


def parse(text):
    """dict of what the box says: pct (float or None), peers (have, total) or None, seeds, speed (kB/s int), name (last line)."""
    text = TAGS.sub('', str(text or '')).replace('[CR]', '\n')
    pct = re.search(r'\((\d+(?:\.\d+)?)\s*%\)', text)
    peers = re.search(r'P:(\d+)/(\d+)', text)
    seeds = re.search(r'S:(\d+)/(\d+)', text)
    speed = re.search(r'D:(\d+(?:\.\d+)?)\s*kB/s', text, re.I)
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    return {'pct': float(pct.group(1)) if pct else None, 'peers': (int(peers.group(1)), int(peers.group(2))) if peers else None,
            'seeds': (int(seeds.group(1)), int(seeds.group(2))) if seeds else None, 'speed': float(speed.group(1)) if speed else 0.0,
            'name': lines[-1] if lines and ('.' in lines[-1] or len(lines) > 2) else ''}


def kicker(name):
    """'Looney Tunes Cartoons · S1 E2' from a release name, else '' (a name that cannot be read is never shown)."""
    base = str(name or '').rsplit('.', 1)[0] if re.search(r'\.\w{2,4}$', str(name or '')) else str(name or '')
    m = EPISODE.match(base)
    if m:
        return '%s · S%d E%d' % (re.sub(r'[._]+', ' ', m.group('name')).strip(), int(m.group('s')), int(m.group('e')))
    m = YEAR.match(base)
    if m:
        return '%s (%s)' % (re.sub(r'[._]+', ' ', m.group('name')).strip(), m.group('y'))
    return ''


def props(info, waited):
    """The IOSTorrent.* values for a parsed box after `waited` seconds. 'ok' is a green tick, 'wait' a ring, 'none' a dash."""
    pct, peers = info['pct'], info['peers']
    moving = (pct or 0) > 0 or info['speed'] > 0
    quality = QUALITY.search(info['name'] or '')
    slow = not moving and waited >= SLOW_AFTER
    out = {key: '' for key in KEYS}
    out.update({'Active': '1', 'Kicker': kicker(info['name']), 'Title': t('Taking longer than usual') if slow else t('Starting your stream'),
                'Line.1.Text': t('Found a version'), 'Line.1.Count': (quality.group(1).upper() if quality.group(1).lower() == '4k' else quality.group(1).lower()) if quality else '', 'Line.1.State': 'ok'})
    if moving or (info['seeds'] and info['seeds'][0] > 0):   # S:a/b are the seeds Elementum is connected to; P:a/b are peers it knows (8 of 10 known, none connected in the photo)
        out.update({'Line.2.Text': t('Connected to peers'), 'Line.2.Count': t('%d of %d') % peers if peers else '', 'Line.2.State': 'ok'})
    elif slow:
        seeds = info['seeds']
        none = bool(seeds) and seeds[0] == 0   # the engine knows N swarm members and none of them answers
        out.update({'Line.2.Text': t('No peers answering') if none else t('Looking for peers'), 'Line.2.Count': t('%d of %d') % seeds if seeds else '', 'Line.2.State': 'wait', 'Hint': t(NO_PEERS_HINT if none else HINT)})
    else:
        out.update({'Line.2.Text': t('Connecting to peers'), 'Line.2.Count': t('%d of %d') % peers if peers else '', 'Line.2.State': 'wait'})
    if moving and (pct or 0) > 0 and info['speed'] <= 0 and peers and peers[0] == 0:   # the buffer started and the peers left (owner log de77f70f: 52 % then nothing)
        out.update({'Line.2.Text': t('Peers went quiet'), 'Line.2.Count': t('%d known') % peers[1], 'Line.2.State': 'wait'})
    if not slow:
        out.update({'Line.3.Text': t('Filling the buffer'), 'Line.3.Count': '%d%%' % int(pct) if pct else '', 'Line.3.State': 'wait' if moving else 'none'})
    out['Pct'] = str(int(pct or 0))
    return out


class Watcher:
    def __init__(self, visible, heading, text, set_prop, clear_prop, now, log=lambda text: None, owned=lambda: False):
        self.visible, self.heading, self.text, self.set, self.clear, self.now, self.log = visible, heading, text, set_prop, clear_prop, now, log
        self.owned = owned      # True while peer_card.Card (the plugin script that runs stream_best) drives the properties: this stands down
        self.began = None
        self.shown = {}

    def tick(self):
        """One look; True while a torrent box is up. Never raises."""
        try:
            if self.owned():
                self.began, self.shown = None, {}
                return True
            if self.visible() and str(self.heading() or '').strip().lower() == HEADING:
                if self.began is None:
                    self.began = self.now()
                    self.log('torrent card: Elementum buffering box shown as the app card')
                values = props(parse(self.text()), self.now() - self.began)
                for key, value in values.items():
                    if self.shown.get(key) != value:
                        self.set(PREFIX + key, value)
                self.shown = values
                return True
            if self.began is not None:
                self.began, self.shown = None, {}
                for key in KEYS:
                    self.clear(PREFIX + key)
        except Exception:
            pass
        return False


def watch(watcher, wait, every=0.3):
    while not wait(every):
        watcher.tick()
