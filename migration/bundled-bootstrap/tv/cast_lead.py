"""One continuous reader that keeps ahead of the TV, for a stream whose server takes one or two requests at a time (A1; Sir, 2026-12-28, logs 849aefcd / 734b1dea / 25e9536f).

Apple's converter hangs up on a read that is silent for 4 s and asks again (kr_source.c, STALL_SECONDS). Each ask used to open its own request to the film's server; the one given up kept
running for nobody and held one of the two places. Here the asks only look into shared memory: a reader thread per connection (`PLACES` at most) fills it from where somebody asked, stays up to
`LEAD` ahead of what was taken, and a second ask for the same place waits for the same bytes. A far seek takes over the connection that was used longest ago, at once.

Used by remote_media.Foreground for a TV only (for_tv); Kodi's own player keeps its own way (relay_tail)."""
import collections
import io
import threading
import time
import urllib.request

SLICE = 128 * 1024


class Gone(BrokenPipeError):
    """The place this reader waited for was given up for a newer one: its connection ends (nobody listens any more)."""


def silent(error):
    """The server took the connection and said nothing (no refusal, no broken one)."""
    return isinstance(error, TimeoutError) or isinstance(getattr(error, 'reason', None), TimeoutError)


class _Early:
    """The ask after the one that is running, made beside it at a source that hands over whole answers: the second or so before an answer begins is not waited for twice."""
    def __init__(self, lead, at, until):
        self.lead, self.at, self.until, self.data, self.error, self.seconds = lead, at, until, None, None, 0.0
        self.done = threading.Event(); threading.Thread(target=self.run, name='CastLead', daemon=True).start()
    def run(self):
        time.sleep(self.lead.BEHIND)      # the ask that is needed first is at the server first: where there is one place, this one is refused and not that one
        began = time.monotonic()
        try:
            if self.lead.closed: raise Gone('closed')
            response = self.lead.open(self.at, self.until)
            try: self.data = b''.join(iter(lambda: response.read(SLICE), b''))
            finally: response.close()      # its place at the server is free at once
        except Exception as error: self.error = error
        self.seconds = time.monotonic() - began; self.done.set()
    def take(self, over):
        while not self.done.wait(.1):
            if over(): return None
        if self.error is not None: raise self.error
        return io.BytesIO(self.data)


class _Reader:
    """One connection to the server, reading on from `start`."""
    def __init__(self, lead, start, after=None):
        self.lead, self.start, self.pos, self.after = lead, start, start, after      # after: the reader whose place this one takes
        self.goal = start + lead.FIRST   # read up to here; grows with what is taken
        self.last, self.taken, self.used = start, 0, time.monotonic()
        self.over, self.error, self.response, self.until = False, None, None, 0      # until: where the answer that is open ends
        self.early = None
        self.step = lead.STEP      # a source that hands over whole answers: how much the next ask wants
        self.thread = threading.Thread(target=self.run, name='CastLead', daemon=True)

    def drop(self):
        """Ends the connection without waiting for it (a stalled read is interrupted)."""
        response, self.response = self.response, None
        if response is not None:
            try: getattr(response, 'abort', response.close)()
            except Exception: pass

    def run(self):
        lead, fails, part = self.lead, 0, b''
        if self.after is not None:      # its connection is closed first: a third one, even for a moment, is refused by a server with two places
            self.after.drop(); self.after.thread.join(lead.HANDOVER); self.after = None      # closed here, on this thread, so it is closed when this goes on
        while True:
            with lead.cond:
                while not self.over and not lead.closed and (self.pos >= min(self.goal, lead.total)):
                    if self.response is not None and (self.pos >= lead.total or time.monotonic() - self.used > lead.IDLE): break      # the film's end: the server gets its place back at once
                    lead.cond.wait(1.0)
                if self.over or lead.closed: break
                idle = self.pos >= min(self.goal, lead.total)
            if idle:   # nobody takes anything (a pause on the TV): the server gets its place back, the bytes stay
                self.drop(); part = b''; self.early = None; continue
            if self.response is not None and self.pos + len(part) >= self.until: self.drop()      # a bounded answer is over: the next one goes on
            began = time.monotonic()
            try:
                if self.response is None:
                    at = self.pos + len(part); self.until = min(lead.total, at + (min(self.step, lead.whole) if lead.whole else lead.part or lead.total))
                    early, self.early = self.early, None
                    if early is not None and early.at == at: self.until = early.until
                    else: early = None
                    if early is not None and early.error is not None: lead.single = True
                    if lead.beside(self): self.early = _Early(lead, self.until, min(lead.total, self.until + self.step))
                    if early is None: response = lead.open(at, self.until); took = time.monotonic() - began
                    else:
                        try: response = early.take(lambda: self.over or lead.closed)
                        except Exception as error:      # this server takes one at a time: from now on so does the phone, and this try does not count
                            lead.single = True
                            if silent(error): self.step = max(lead.STEP // 2, self.step // 4 // SLICE * SLICE)
                            continue
                        if response is None: break
                        took = early.seconds
                    with lead.cond:
                        if self.over or lead.closed: self.response = response; break
                        self.response = response
                    if lead.whole: self.grow(self.until - at, took)
                data = self.response.read(min(SLICE - len(part), self.until - self.pos - len(part)))
                if not data: raise ConnectionError('the stream ended early')
            except Exception as error:
                if self.over or lead.closed: break
                self.drop(); part = b''; fails += 1
                if self.early is not None: self.early.done.wait(lead.HANDOVER * 4); self.early = None      # its connection is over before this is asked again
                lead.single = lead.single or lead.whole > 0; self.step = max(lead.STEP // 2, self.step // 4 // SLICE * SLICE)
                if silent(error): lead.alone(self)
                if fails >= lead.TRIES:
                    with lead.cond: self.error = error; self.over = True; lead.failed = time.monotonic(); lead.cond.notify_all()
                    break
                with lead.cond:
                    if not self.over and not lead.closed: lead.cond.wait(min(4.0, lead.PAUSE * 2 ** (fails - 1)))
                continue
            part += data; lead.count(len(data)); lead.timed(len(data), time.monotonic() - began)
            # The tries are counted afresh only for a whole piece: a server that always cuts off half way gives nothing, and would be asked for ever.
            if len(part) == SLICE or self.pos + len(part) >= lead.total:
                with lead.cond:
                    if self.over or lead.closed: break      # the send ended while this piece was coming
                    lead.slices[self.pos // SLICE] = part; self.pos += len(part); part = b''; fails = 0; lead.failed = 0.0; lead.trim(); lead.cond.notify_all()
                if lead.whole and self.pos >= self.until: self.drop()      # all of it is here: the place is free while this rests
        self.drop()

    def grow(self, size, seconds):
        """The next ask: twice as much at most, and what this speed brings in SPAN seconds. The number on the card moves with every answer, and none runs into the end of waiting."""
        lead = self.lead; self.step = int(max(lead.STEP // 2, min(self.step * 2, lead.STEP_MOST, size / max(seconds, .001) * lead.SPAN))) // SLICE * SLICE


class Lead:
    PLACES = 2
    FIRST = 2 * 1024 * 1024    # read at once from a new place; a single look far away costs no more than this
    LEAD = 40 * 1024 * 1024    # ahead of the TV at most
    KEEP = 56 * 1024 * 1024    # in memory at most: the lead and what was just taken (the sound is read a little behind the picture)
    REACH = 4 * 1024 * 1024    # an ask this far past a running reader waits for it instead of opening another connection
    HANDOVER = .5              # a new reader waits this long at most for the old connection to close
    IDLE = 20.0
    TRIES, PAUSE = 5, .3
    PART = 16 * 1024 * 1024    # one answer's size at a server that was silent once: in log 32bb906a every small ask was answered and only the one for all the rest was not
    # Sir's log of build 1410: the iPhone's own reader (native_http) gives an answer only when it is whole and refuses one above 8 MB, so asking for the rest of the film was refused every time.
    STEP, STEP_MOST, SPAN = 512 * 1024, 4 * 1024 * 1024, 3.0
    BESIDE = 1024 * 1024       # no second ask beside the first before answers of this size have come
    BEHIND = .1
    AGAIN = 30.0               # after a reader has given up, this long nobody waits for another: the block way reads
    WAIT = 30.0                # one ask waits this long at most (the converter has asked again long before)

    def __init__(self, open_at, total, count=lambda size: None):
        self.open, self.total, self.count = open_at, total, count
        self.cond = threading.Condition()
        self.slices = collections.OrderedDict(); self.readers = []; self.closed = False
        self.places, self.part, self.quiet = self.PLACES, 0, lambda: None      # quiet(): closes what others hold at this server (remote_media)
        self.whole = 0    # the largest answer of a source that hands them over whole (0: they stream)
        self.single = False      # a source of whole answers that refused or kept silent once: one ask at a time
        self.wanted = 0.0 # bytes a second the TV should have; a second ask runs beside the first only while one alone is slower
        self.failed = 0.0 # when a reader gave up; 0 once a piece has come
        self.pace = 0.0   # bytes a second while it is reading (a rest because enough is ahead does not count)

    slice = SLICE
    def give(self, index, data):
        """A whole piece somebody has read already (the file's first bytes): nobody asks the server for it again."""
        with self.cond:
            if not self.closed and len(data) == min(SLICE, self.total - index * SLICE): self.slices.setdefault(index, bytes(data)); self.cond.notify_all()

    def timed(self, size, seconds):
        """The last few megabytes count: a weight by bytes, so one quick piece does not hide a slow minute."""
        self._bytes = getattr(self, '_bytes', 0.0) * .98 + size; self._seconds = getattr(self, '_seconds', 0.0) * .98 + seconds
        self.pace = self._bytes / max(self._seconds, .001)

    def left(self):
        """Bytes ready ahead of what the TV took last."""
        with self.cond: live = [r for r in self.readers if not r.over and r.taken]
        return self.ahead(max(live, key=lambda r: r.used).last) if live else 0

    def held(self):
        with self.cond: return sum(len(x) for x in self.slices.values())

    def trim(self):
        """Lock held. Over KEEP the slice of least use goes: long taken ones first, then the farthest ahead."""
        while len(self.slices) * SLICE > self.KEEP:
            places = [r.last // SLICE for r in self.readers if not r.over] or [0]
            far = self.LEAD // SLICE
            self.slices.pop(max(self.slices, key=lambda i: min((i - p) if i >= p else far + p - i for p in places)))

    def one_place(self):
        """Every connection is closed before the next one is opened; what was read stays."""
        with self.cond:
            readers, self.readers = self.readers, []
            for r in readers: r.over = True
            self.cond.notify_all()
        for r in readers: r.drop()
        for r in readers: r.thread.join(self.HANDOVER)

    def alone(self, reader):
        """`reader` got no byte: this server serves one connection at a time. From now on there is one, in parts, and whatever else is open to the server is closed before it asks again."""
        with self.cond:
            if self.closed or reader.over: return
            self.places, self.part = 1, self.PART; others = [r for r in self.readers if r is not reader]; self.readers = [reader]
            for r in others: r.over = True
            self.cond.notify_all()
        for r in others: r.drop()
        self.quiet()

    def fill(self, start, need):
        """Read `need` bytes from `start` before anybody takes them (the head start of a send)."""
        with self.cond:
            if self.closed: return
            index = start // SLICE; end = min(self.total, start + min(need, self.LEAD))
            while index in self.slices: index += 1      # the file's front is here already (give): with a reader asked for only when the FIRST piece was missing, nobody read on (log of build 1410)
            if index * SLICE >= end: return
            r = self._reader(index * SLICE); r.goal = max(r.goal, end); r.last = max(r.last, start); r.used = time.monotonic()
            self.cond.notify_all()

    def beside(self, reader):
        """May `reader` ask for the next part while it waits for this one? Only at a source of whole answers that gives two places, with no other reader in the second, and when one ask alone is too slow."""
        with self.cond:
            return bool(self.whole and not self.single and self.places > 1 and reader.step >= self.BESIDE and self.pace < self.wanted
                        and reader.until < min(reader.goal, self.total) and not [r for r in self.readers if r is not reader and not r.over and r.response is not None])

    def gave_up(self):
        """A reader got nothing in all its tries, a moment ago."""
        return bool(self.failed) and time.monotonic() - self.failed < self.AGAIN

    def ahead(self, start):
        """Bytes in memory from `start` on, without a gap."""
        with self.cond:
            index = start // SLICE; got = 0
            while index in self.slices: got += len(self.slices[index]); index += 1
            return max(0, got - start % SLICE)

    def _reader(self, at):
        """Lock held. The reader that brings `at`, a new one when none is near."""
        self.readers = [r for r in self.readers if not r.over]
        for r in self.readers:
            if r.pos <= at <= r.pos + self.REACH:
                r.goal = max(r.goal, at + SLICE); r.used = time.monotonic(); return r
        old = None
        if len(self.readers) >= self.places:
            old = min(self.readers, key=lambda r: r.used)
            old.over = True; self.readers.remove(old)      # the new reader closes it
        r = _Reader(self, at // SLICE * SLICE, old); self.readers.append(r); r.thread.start(); self.cond.notify_all(); return r

    def _taken(self, position, size):
        """Lock held. What is taken pulls its reader on: twice, then four times as much, up to LEAD."""
        near = [r for r in self.readers if not r.over and r.start <= position <= r.pos]
        if near:
            r = min(near, key=lambda r: r.pos - position)
            r.last, r.used = position, time.monotonic(); r.taken += size
            goal = position + size + min(self.LEAD, self.FIRST + 4 * r.taken)
            if goal > r.goal: r.goal = goal; self.cond.notify_all()

    def read(self, position):
        """The bytes from `position` to the end of its slice, waited for; b'' when the server would not give them."""
        index = position // SLICE; end = time.monotonic() + self.WAIT
        with self.cond:
            reader = None
            while index not in self.slices:
                if self.closed: raise Gone('closed')
                if reader is None:
                    if self.gave_up(): return b''
                    reader = self._reader(index * SLICE)
                elif reader.over:
                    if reader.error is not None: return b''
                    raise Gone('a newer place was asked for')
                elif reader.pos > index * SLICE: reader = None; continue   # it came and was let go again
                left = end - time.monotonic()
                if left <= 0: return b''
                self.cond.wait(min(left, 1.0))
            piece = self.slices[index][position - index * SLICE:]
            self._taken(position, len(piece)); return piece

    def rest(self):
        """The send is over: memory and connections go, a later read begins anew."""
        with self.cond:
            readers, self.readers = self.readers, []; self.slices.clear()
            for r in readers: r.over = True
            self.cond.notify_all()
        for r in readers: threading.Thread(target=r.drop, daemon=True).start()

    def close(self):
        with self.cond:
            self.closed = True; readers, self.readers = self.readers, []; self.slices.clear(); self.cond.notify_all()
        for r in readers: threading.Thread(target=r.drop, daemon=True).start()
