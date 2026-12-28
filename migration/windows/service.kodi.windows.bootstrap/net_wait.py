"""Home's rows after an internet drop (board pages-01, build rule 8: there is no refresh button any more, so the rows fill again by themselves).

The listing cache looks for old copies every ten minutes. A drop in the middle of a look used to cost up to ten minutes more, and a call that got no answer marked its row
"stuck" for a whole day. This stands between the cache and Kodi: when a list fails and TMDb cannot be reached either, it is the internet and not the list, so nothing is marked,
the other lists are not tried one after the other, and the long wait ends as soon as TMDb answers again. While everything works it does nothing at all. Python 3.8."""
import socket
import time

HOST = ('api.themoviedb.org', 443)      # where the rows come from; only a connection is opened, nothing is sent
PROBE_EVERY = 30


def reachable(connect=socket.create_connection):
    try:
        connect(HOST, 4).close()
        return True
    except OSError:
        return False


class Net:
    def __init__(self, fetch, wait, filled, probe=reachable, log=lambda text: None, clock=time.monotonic):
        """`fetch(url)`, `wait(seconds)` (True when Kodi ends) as the cache uses them; `filled(result)`: whether an answer holds any titles."""
        self._fetch, self._wait, self._filled, self._probe, self._log, self._clock = fetch, wait, filled, probe, log, clock
        self.down = False

    def _gone(self):
        gone = not self._probe()
        if gone and not self.down:
            self._log('no internet: the rows keep what they show and fill again when it is back')
        self.down = gone
        return gone

    def fetch(self, url):
        if self.down and self._gone():
            raise RuntimeError('no internet')
        try:
            result = self._fetch(url)
        except Exception as error:
            if self._gone():
                raise RuntimeError('no internet') from error      # never a TimeoutError here: that marks the row stuck for a day
            raise
        if not self._filled(result) and self._gone():
            raise RuntimeError('no internet')
        return result

    def wait(self, seconds):
        until = self._clock() + seconds
        while self.down:
            left = until - self._clock()
            if left <= 0:
                return False
            if self._wait(min(PROBE_EVERY, left)):
                return True
            if not self._gone():
                self._log('the internet is back: looking for new rows now')
                return False
        left = until - self._clock()
        return bool(self._wait(left)) if left > 0 else False
