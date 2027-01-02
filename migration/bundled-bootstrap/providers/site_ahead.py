"""The torrent-site search begun while the hosted search is still running (Windows, P2P on, nobody signed in). The search follows the PC's own route, so it begins early only
when the torrent gate is open (`confirmed` is torrent_gate.may_search: read-only and silent, and its green answer serves the search's own look too); otherwise the caller's
search runs where it always did. Nothing here shows a card: the caller's card wraps search(). Python 3.8."""
import threading

import source_contract


class Ahead:
    def __init__(self, request, search_fn, confirmed, cancel, timeout):
        self.search_fn, self.cancel, self.timeout = search_fn, cancel, timeout
        self.stopped, self.done = threading.Event(), threading.Event()
        self.answer, self.error = None, None
        self.claim, self.early = threading.Lock(), None      # early: True = begun here, False = left to search(); claimed once, so there is never a second search
        threading.Thread(target=self._work, args=(request, confirmed), daemon=True).start()

    def _gone(self):
        return self.stopped.is_set() or bool(self.cancel and self.cancel())

    def _claim(self, early):
        with self.claim:
            if self.early is None:
                self.early = early
            return self.early

    def _work(self, request, confirmed):
        try:
            if confirmed() and not self._gone() and self._claim(True):
                self.answer = self.search_fn(request, cancel=self._gone, timeout=self.timeout)
        except Exception as error:
            self.error = error
        finally:
            self.done.set()

    def search(self, request, cancel=None, timeout=0, on_early=None):
        """In the search's place (own_pipeline.find): the early answer, or the search itself, at once, when none has begun (a look still going is not waited for)."""
        if not self._claim(False):
            return self.search_fn(request, cancel=cancel, timeout=timeout, **({'on_early': on_early} if on_early else {}))
        while not self.done.wait(0.1):
            if cancel and cancel():
                self.stop()
                break
        if self.error is not None:
            raise self.error
        if self.answer is not None and self.answer[0] == source_contract.OFFLINE and not self.answer[1]:      # cut (the gate closed) or nothing reached: not an answer, asked again now
            return self.search_fn(request, cancel=cancel, timeout=timeout, **({'on_early': on_early} if on_early else {}))
        return self.answer if self.answer is not None else ('canceled', [], {})

    def stop(self):
        self.stopped.set()
