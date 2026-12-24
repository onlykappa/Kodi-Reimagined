"""Android: Play on TV without Apple's AirPlay framework (DEC-AND-008). The TV opens the video's own address, so it must be one it can reach.

A free channel plays here from a copy on the phone itself that is gone after 20 s (android_channel.py): the TV gets the channel's own address.
Added by scripts/android_payload.py; not in the iPhone app."""
import concurrent.futures
import errno
import selectors
import socket
import time
import urllib.parse

CHANNEL = 'KodiIOS.Android.Channel'       # Home window property, set by live.py: the copy's address, a line break, the channel's own address
PHONE_ONLY = 'This video reaches Kodi through the phone, and a TV cannot open that yet. Videos from a debrid service and Live channels work.'


def address(playing, url, needs_phone, channel):
    """(address for the TV, whether only this phone can open it). channel: the CHANNEL property."""
    copy, _, own = (channel or '').partition('\n')
    if copy and own and (playing or '').split('|', 1)[0] == copy:
        return own.split('|', 1)[0], False
    return url, needs_phone


def answering(places, wait):
    """Which of these (address, port) have something listening: all asked at once from one thread. One thread per address took so much of a slow phone
    that a TV's answer came too late, twice in a row (Android 11, runs 51523374699 and 51526814575)."""
    found = set()
    with selectors.DefaultSelector() as waiting:
        try:
            for place in places:
                try:
                    link = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                except OSError:
                    break                       # no more connections allowed at once
                link.setblocking(False)
                state = link.connect_ex(place)
                if state in (0, errno.EINPROGRESS):
                    waiting.register(link, selectors.EVENT_WRITE, place)
                else:
                    link.close()
            end = time.monotonic() + wait
            while waiting.get_map() and time.monotonic() < end:
                for key, _ in waiting.select(max(0, end - time.monotonic())):
                    if key.fileobj.getsockopt(socket.SOL_SOCKET, socket.SO_ERROR) == 0:
                        found.add(key.data)
                    waiting.unregister(key.fileobj)
                    key.fileobj.close()
        finally:
            for key in list(waiting.get_map().values()):
                key.fileobj.close()
    return found


def find(cast, phone, log, waits=(3, 6)):
    """1.1's own search, but it talks only to the addresses that answer. A search that finds nothing runs again and waits longer."""
    hosts, tvs = cast.network_hosts(phone), []
    for turn, wait in enumerate(waits, 1):
        began = time.monotonic()
        with concurrent.futures.ThreadPoolExecutor(1) as pool:
            smart = pool.submit(cast.ssdp_locations, hosts, wait)                                        # other smart TVs
            there = answering([(host, port) for port in (8060, 8008) for host in hosts], wait)          # Roku, Chromecast
            locations = smart.result()

        def get(url, timeout):
            to = urllib.parse.urlsplit(url)
            if to.port in (8060, 8008) and (to.hostname, to.port) not in there:
                raise OSError('nothing listens there')
            return cast.http_get(url, timeout + 2)
        tvs = cast.find_tvs(phone, get, workers=8, locations=locations)
        log('Kodi iOS Play on TV: search %d found %d (%d of %d addresses answered, %.1f s)' % (turn, len(tvs), len(there), len(hosts), time.monotonic() - began))
        if tvs:
            break
    return tvs
