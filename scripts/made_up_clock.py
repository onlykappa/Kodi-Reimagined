"""A made-up clock for tests with several threads: a busy PC changes nothing. Import it before the code under test.

    with made_up_clock.Clock():      # or .start() and .stop() from a test's setUp
        ...                          # time.sleep, Event.wait, queue.get, futures.wait and time.monotonic all follow the made-up time

The time stands still while a thread has something to do. When all of them wait, it jumps to the one that wakes first. So five seconds of a site that hangs take no time at all, and
"it took less than one second" means the seconds the code waited, never the speed of the PC. Sockets and other programs are not on this clock: a thread that waits for one counts as busy.
Python 3.8 and later; only for tests."""
import _thread
import faulthandler
import heapq
import queue
import threading
import time

LOOK = 1e-6       # seconds a look at the clock takes: code that goes round until a limit is over gets there, as it does with a real clock
STUCK = 60      # real seconds without a step: then something waits that this clock does not know, and the test is told so
_REAL = {name: getattr(time, name) for name in ('time', 'monotonic', 'perf_counter', 'sleep')}
_active = None


def _reader(name):
    real = _REAL[name]

    def read():
        clock = _active
        return clock.start_at[name] + clock.look() if clock else real()
    return read


def _sleep(seconds):
    clock = _active
    if clock:
        clock.sleep(seconds)
    else:
        _REAL['sleep'](seconds)


# Once and for good: code that keeps time.monotonic as a default (`clock=time.monotonic`) keeps this one. Without a Clock it is the real time.
time.time, time.monotonic, time.perf_counter, time.sleep = _reader('time'), _reader('monotonic'), _reader('perf_counter'), _sleep
queue.time = threading._time = time.monotonic


class _Waiter(object):
    __slots__ = ('door', 'known', 'got', 'over', 'lock')

    def __init__(self, known, lock=None):
        self.door, self.known, self.got, self.over, self.lock = _thread.allocate_lock(), known, False, False, lock
        self.door.acquire()


class _Lock(object):
    """threading.Lock whose waiting the clock sees; conditions, events, queues and pools are all built on it."""
    def __init__(self, clock):
        self.clock, self.taken, self.line = clock, False, []

    def acquire(self, blocking=True, timeout=-1):
        clock = self.clock
        with clock.guard:
            if not self.taken:
                self.taken = True
                return True
            if not blocking or timeout == 0:
                return False
            me = _Waiter(_thread.get_ident() in clock.known, self)
            self.line.append(me)
            stopped = clock.stopped
            if timeout > 0 and not stopped:
                clock.wake_at(clock.passed + timeout, me)
            clock.rests(me)
        if timeout > 0 and stopped:      # after the test: the real time again
            if not me.door.acquire(True, timeout):
                with clock.guard:
                    if not me.over:
                        me.over = True
                        self.line.remove(me)
        else:
            me.door.acquire()
        return me.got

    def release(self):
        with self.clock.guard:
            if not self.taken:
                raise RuntimeError('release unlocked lock')
            if self.line:
                me = self.line.pop(0)      # handed over: it stays taken
                me.got = True
                self.clock.wakes(me)
            else:
                self.taken = False

    def locked(self):
        return self.taken

    def __enter__(self):
        return self.acquire()

    def __exit__(self, *error):
        self.release()


class Clock(object):
    def __init__(self):
        self.guard, self.passed, self.stopped = _thread.allocate_lock(), 0.0, False
        self.busy, self.known, self.asleep, self.count, self.steps, self.stood_still = 0, set(), [], 0, 0, False

    def look(self):
        with self.guard:
            self.passed += LOOK
            return self.passed

    # All of these are called with the guard held.
    def wake_at(self, when, me):
        self.count += 1
        heapq.heappush(self.asleep, (when, self.count, me))

    def rests(self, me):
        if me.known:
            self.busy -= 1
        self.steps += 1
        self.next()

    def wakes(self, me):
        me.over = True
        if me.known:
            self.busy += 1
        self.steps += 1
        me.door.release()

    def next(self, force=False):
        """Everybody waits: on to the one who wakes first."""
        while self.asleep and (self.busy <= 0 or force):
            when, _, me = heapq.heappop(self.asleep)
            if me.over:
                continue
            self.passed = max(self.passed, when)
            if me.lock is not None:
                me.lock.line.remove(me)
            self.wakes(me)
            return

    def sleep(self, seconds):
        if seconds <= 0:
            return
        with self.guard:
            if self.stopped:
                return
            me = _Waiter(_thread.get_ident() in self.known)
            self.wake_at(self.passed + seconds, me)
            self.rests(me)
        me.door.acquire()

    def _start_thread(self, start):
        clock = self

        def started(thread):
            run, over = thread.run, _Lock(clock)
            over.acquire()

            def watched():
                me = _thread.get_ident()
                with clock.guard:
                    clock.known.add(me)
                try:
                    run()
                finally:
                    over.release()
                    with clock.guard:
                        clock.known.discard(me)
                        clock.busy -= 1
                        clock.next()
            thread.run, thread._made_up_over = watched, over
            with clock.guard:
                clock.busy += 1
            try:
                start(thread)
            except BaseException:
                with clock.guard:
                    clock.busy -= 1
                thread.run = run
                del thread._made_up_over
                raise
        return started

    @staticmethod
    def _join(join):
        def joined(thread, timeout=None):
            over = getattr(thread, '_made_up_over', None)
            if over is not None and thread is not threading.current_thread():
                if not over.acquire(True, -1 if timeout is None else max(0, timeout)):
                    return
                over.release()
                timeout = None      # it has ended; what is left is Python's own tidying
            join(thread, timeout)
        return joined

    def _watch(self):
        seen, since = -1, _REAL['monotonic']()
        while not self.stopped:
            _REAL['sleep'](.2)
            now = _REAL['monotonic']()
            with self.guard:
                if self.steps != seen or not self.asleep:
                    seen, since = self.steps, now
                elif now - since > STUCK:
                    self.stood_still = True
                    faulthandler.dump_traceback()
                    self.next(force=True)

    def start(self):
        global _active
        assert _active is None, 'one made-up clock at a time'
        self.start_at = {name: _REAL[name]() for name in ('time', 'monotonic', 'perf_counter')}
        self.known.add(_thread.get_ident())
        self.busy = 1
        make = lambda: _Lock(self)
        changes = [(threading, 'Lock', make), (threading, '_allocate_lock', make), (threading, 'RLock', threading._PyRLock), (queue, 'SimpleQueue', queue._PySimpleQueue),
                   (threading.Thread, 'start', self._start_thread(threading.Thread.start)), (threading.Thread, 'join', self._join(threading.Thread.join))]
        _thread.start_new_thread(self._watch, ())
        self.kept = [(owner, name, getattr(owner, name)) for owner, name, _ in changes]
        for owner, name, value in changes:
            setattr(owner, name, value)
        _active = self
        return self

    def stop(self):
        """Back to the real time. Threads that are still asleep go on at once."""
        global _active
        _active = None
        for owner, name, value in self.kept:
            setattr(owner, name, value)
        with self.guard:
            self.stopped = True
            for _, _, me in self.asleep:
                if not me.over:
                    if me.lock is not None:
                        me.lock.line.remove(me)
                    self.wakes(me)
            self.asleep = []
        if self.stood_still:
            raise AssertionError('the made-up clock stood still: a thread waits for something it does not know (all threads are listed above)')

    def __enter__(self):
        return self.start()

    def __exit__(self, *error):
        self.stop()
