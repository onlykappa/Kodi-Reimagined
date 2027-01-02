"""Why do the Home rows fail on the iPhone 7 (owner logs 13e6cf75, 3fcddd6f: every TMDb Helper `discover` list errors within 0.1 to 0.5 s, yet the website opens in Safari)?
TMDb Helper logs nothing about its failures, so this asks TMDb itself, from the same Python, and writes ONE line: how long the name lookup took, whether the secure
connection opened, and the answer (an answer of 401 is good: TMDb replied and only wanted a key; no key is sent). Names and numbers only, nothing private."""
import socket
import ssl
import time
import urllib.request
import urllib.error

HOST = 'api.themoviedb.org'
URL = 'https://%s/3/configuration' % HOST


def probe(timeout=10.0, clock=time.monotonic, resolve=socket.getaddrinfo, opener=urllib.request.urlopen):
    began = clock()
    parts = []
    try:
        found = resolve(HOST, 443, type=socket.SOCK_STREAM)
        parts.append('dns ok %d addr%s %.2f s' % (len(found), '' if len(found) == 1 else 's', clock() - began))
    except Exception as error:
        return 'tmdb probe: dns failed (%s) after %.2f s' % (type(error).__name__, clock() - began)
    began = clock()
    try:
        with opener(urllib.request.Request(URL, headers={'User-Agent': 'Kodi'}), timeout=timeout) as reply:
            parts.append('https answer %s %.2f s' % (getattr(reply, 'status', '?'), clock() - began))
    except urllib.error.HTTPError as error:
        parts.append('https answer %s %.2f s' % (error.code, clock() - began))
    except Exception as error:
        reason = getattr(error, 'reason', error)
        kind = 'certificate' if isinstance(reason, ssl.SSLError) else type(reason).__name__
        parts.append('https failed (%s: %s) after %.2f s' % (kind, str(reason)[:80], clock() - began))
    return 'tmdb probe: ' + ', '.join(parts)


def run(log, wait=None):
    try:
        if wait:
            wait()
        log(probe())
    except Exception as error:
        log('tmdb probe: not run (%s)' % type(error).__name__)
