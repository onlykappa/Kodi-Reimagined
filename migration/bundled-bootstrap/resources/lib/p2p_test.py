"""Windows: does data get through on this VPN (board v1.2/settings-15-debrid-error-mockups.html, screens 5-7)? Some VPNs allow P2P on some servers only.

A free film made to be shared (Blender Foundation's "Sintel", CC BY) is asked of the engine; the test passes when the first data arrives, and the file is removed at once.
The address that passed is remembered: the test runs again only when the VPN's address changes. Until it passes, nothing of the person's is streamed or downloaded."""
import source_fence  # noqa: F401  from the source folder the engine on this PC is out of reach
import json
import os
import time
from reimagined_words import t

FILE = 'p2p-test.json'
TEST_HASH = '08ada5a7a6183aae1e09d831df6748d566095a10'      # Sintel, the WebTorrent demo's torrent
SECONDS = 45
ENGINE = 'http://127.0.0.1:18220'
TESTING = ('Testing P2P on this VPN', 'This takes under a minute. Nothing of yours is downloaded.')
WORKS = ('P2P works on this VPN', 'Others see your VPN address and data is getting through.')
BLOCKS = ('This VPN may block P2P', 'No data from other people. Switch to a server or plan that supports P2P, then test again. Many VPNs allow P2P on some servers only.')


def passed(profile, address):
    try:
        with open(os.path.join(profile, FILE), encoding='utf-8') as handle:
            return bool(address) and json.load(handle).get('address') == address
    except Exception:
        return False


def note(profile, address):
    os.makedirs(profile, exist_ok=True)
    with open(os.path.join(profile, FILE), 'w', encoding='utf-8', newline='\n') as handle:
        json.dump({'address': address}, handle)


def measure(engine, magnet, cancelled=lambda: False, clock=time.monotonic, sleep=time.sleep, seconds=SECONDS):
    """-> True when data arrived, False when none did in `seconds`, None when cancelled. The test torrent is removed either way."""
    engine.start(magnet)
    started = clock()
    try:
        while clock() - started < seconds:
            if cancelled():
                return None
            try:
                rows = engine.torrents()
            except Exception:
                rows = []
            if any(r.get('id') == TEST_HASH and (r.get('rate') or r.get('progress')) for r in rows):
                return True
            sleep(1)
        return False
    finally:
        engine.drop(TEST_HASH)


def ensure(profile, address, run, show, again=True):
    """True when P2P may go on at this VPN address. run() -> measure()'s answer, shown with the "Testing" card; show(props) -> the button of the result card."""
    import p2p_cards
    if passed(profile, address):
        return True
    while True:
        result = run()
        if result is None:
            return False
        if result:
            note(profile, address)
            answer = show(p2p_cards.card('green', t(WORKS[0]), t(WORKS[1]), [t('Done'), t('Test again')], icon='check.png'))
            if answer != 2:
                return True
            continue
        answer = show(p2p_cards.card('red', t(BLOCKS[0]), t(BLOCKS[1]), [t('Test again'), t('Turn P2P off')]))
        if answer == 1:
            continue
        if answer == 2:
            import p2p_switch
            p2p_switch.write(False, profile)
        return False


def check(log=lambda text: None):
    """The whole thing inside Kodi, after the VPN is confirmed and the engine opened. -> True to go on."""
    import direct_stream
    import p2p_cards
    import peer_download
    import peer_window
    import vpn_flow
    profile = vpn_flow.profile()
    address = vpn_flow.reading(profile).get('now') or ''

    woke = []

    def run():
        import p2p_engine_rest
        woke.append(1)
        p2p_engine_rest.wake(log=log)      # a paused engine gets no data and the test would call the VPN blocked
        engine = peer_download.Engine(ENGINE)
        magnet = direct_stream.magnet_with_trackers(TEST_HASH, {})
        answer = peer_window.busy(p2p_cards.card('blue', t(TESTING[0]), t(TESTING[1]), [t('Cancel')], icon='arrow-right-arrow-left.png'),
                                  lambda cancelled: measure(engine, magnet, cancelled))
        log('p2p test: %s' % {True: 'data arrived', False: 'no data', None: 'cancelled'}[answer])
        return answer

    works = ensure(profile, address, run, lambda props: peer_window.info('choice', props))
    if woke and not works:
        import p2p_engine_rest
        p2p_engine_rest.rest_if_idle(log=log)
    return works
