"""A name lookup that never answers is given up. Compatible with Kodi's embedded Python 3.8.

Test copy, 2026-12-23: the PC slept while the service asked Windows for a web address; the answer never came, a socket's time limit does not cover the lookup, and the loop that
moves downloads and uploads stood still until Kodi was closed ("no pass for 6933 s, stuck at getaddrinfo").

install() puts Python's lookup in a thread of its own with a time limit. After the limit the caller gets the same error as without internet, so every loop goes on with the retries
it already has. The loop itself is never started a second time: only the lookup is left behind, so nothing can be uploaded or listed twice.
"""
import ipaddress
import socket
import threading
import time

LIMIT = 20                 # seconds for one lookup (Windows itself gives up after about 12)
STUCK = 8                  # lookups left behind at most ...
AGAIN = 300                # ... then one new one every so many seconds, until one answers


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
        self.last = None                   # when a lookup last started

    def __call__(self, host, *args, **kwargs):
        if is_address(host):
            return self.real(host, *args, **kwargs)
        with self.lock:
            now = self.clock()
            if self.behind >= STUCK and self.last is not None and now - self.last < AGAIN:
                raise socket.gaierror(socket.EAI_AGAIN, 'name lookup does not answer')
            self.last = now
        done, answer, state = threading.Event(), {}, {'left': False}

        def ask():
            try:
                answer['value'] = self.real(host, *args, **kwargs)
            except BaseException as error:
                answer['error'] = error
            with self.lock:
                done.set()
                if state['left']:
                    self.behind -= 1
        threading.Thread(target=ask, name='kodi-windows-lookup', daemon=True).start()
        done.wait(self.limit)
        with self.lock:
            late = not done.is_set()
            if late:
                state['left'] = True
                self.behind += 1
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
