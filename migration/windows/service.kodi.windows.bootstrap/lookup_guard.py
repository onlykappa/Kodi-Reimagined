"""A name lookup that never answers is given up. Compatible with Kodi's embedded Python 3.8.

Test copy, 2026-12-23: the PC slept while the service asked Windows for a web address; the answer never came, a socket's time limit does not cover the lookup, and the loop that
moves downloads and uploads stood still until Kodi was closed ("no pass for 6933 s, stuck at getaddrinfo").

install() puts Python's lookup in a thread of its own with a time limit. After the limit the caller gets the same error as without internet, so every loop goes on with the retries
it already has. The loop itself is never started a second time: only the lookup is left behind, so nothing can be uploaded or listed twice.

A name that hung is left alone for a while, the others are asked as ever. Laptop, 2026-12-30: the network was away for a minute while the sources of a film were looked for; 12 lookups
hung for good, and as all names were counted together the whole service had no names for five minutes more.
"""
import ipaddress
import socket
import threading
import time

LIMIT = 20                 # seconds for one lookup (Windows itself gives up after about 12)
PAUSE = 5                  # s a name that hung is not asked again; twice as long each further time ...
AGAIN = 300                # ... and this at most. The first answer for it ends that
STUCK = 100                # lookups left behind in all, at most (each one holds a thread): then one new one every REST seconds, and the first answer ends that
REST = 5


def is_address(host):
    """True for a number (127.0.0.1) or nothing: those never leave the PC and need no thread."""
    if not host:
        return True
    try:
        ipaddress.ip_address(host.decode('ascii') if isinstance(host, bytes) else str(host).split('%')[0])
        return True
    except (ValueError, UnicodeError):
        return False


class Lookup:
    def __init__(self, real, log=lambda text: None, limit=LIMIT, clock=time.monotonic):
        self.real, self.log, self.limit, self.clock = real, log, limit, clock
        self.lock = threading.Lock()
        self.behind = 0                    # lookups given up on that have not come back
        self.round = 0                     # goes up when an answer shows that the network is there: what was left behind before no longer counts
        self.last = None                   # when a lookup last started
        self.pauses = {}                   # name -> [until when it is left alone, for how long]

    def __call__(self, host, *args, **kwargs):
        if is_address(host):
            return self.real(host, *args, **kwargs)
        name = host.decode('ascii', 'replace') if isinstance(host, bytes) else str(host)
        name = name.lower()
        with self.lock:
            now = self.clock()
            if now < self.pauses.get(name, (now,))[0] or (self.behind >= STUCK and self.last is not None and now - self.last < REST):
                raise socket.gaierror(socket.EAI_AGAIN, 'name lookup does not answer')
            self.last, turn = now, self.round
        done, answer, state = threading.Event(), {}, {'left': False}

        def ask():
            try:
                answer['value'] = self.real(host, *args, **kwargs)
            except BaseException as error:
                answer['error'] = error
            with self.lock:
                done.set()
                self.pauses.pop(name, None)      # an answer, also a late one or a no
                if not state['left'] and self.behind >= STUCK:
                    self.behind, self.round = 0, self.round + 1
                elif state['left'] and turn == self.round:
                    self.behind -= 1
        threading.Thread(target=ask, name='kodi-windows-lookup', daemon=True).start()
        done.wait(self.limit)
        with self.lock:
            late = not done.is_set()
            if late:
                state['left'] = True
                self.behind += turn == self.round
                now = self.clock()
                until, long = self.pauses.get(name, (now, 0))
                if now >= until:                 # several that hung together count once
                    long = min(AGAIN, long * 2 or PAUSE)
                    self.pauses[name] = [now + long, long]
        if late:
            self.log('Kodi Windows network: a name lookup gave no answer for %d s and was given up (%d left behind)' % (self.limit, self.behind))
            raise socket.gaierror(socket.EAI_AGAIN, 'name lookup timed out')
        if 'error' in answer:
            raise answer['error']
        return answer['value']


def install(log=lambda text: None):
    """Every lookup of this Python (urllib, http.client, socket.create_connection) from now on. A second call changes nothing."""
    if not isinstance(socket.getaddrinfo, Lookup):
        socket.getaddrinfo = Lookup(socket.getaddrinfo, log)
    return socket.getaddrinfo
