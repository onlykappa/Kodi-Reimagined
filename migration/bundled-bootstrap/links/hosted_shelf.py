"""Hosted files by quality (Sir 2026-12-29: "hosted files do the same as debrid, find all qualities available, put them in and rank best fit"; no new design).

The scan's first good file opens the quality card as soon as before, or the listed files the sources are checking right now do (`offer`; the check took 2 to 11 s of the
6 to 14 s to the first box, laptop 2026-12-30 and 31): its box shows at once, as a debrid box does before its link is asked for, and a tap on it waits for the check. Only when that card is really waiting for a tap do the sources go on to the other
qualities, and their boxes fill in as the files are checked. Nothing here asks a site anything: it holds what the lanes verified and turns it into the
rows own_pipeline ranks and stream_quality draws."""
import threading
import time

import own_pipeline
import stream_quality

GIB = float(1 << 30)
SAME = 1.25      # a file up to this many times bigger or smaller than its box said is what was tapped


def bucket(found):
    return own_pipeline.bucket_of((found or {}).get('quality'))


class Shelf(object):
    """The verified files of one scan: one box per quality (the first file verified for it), the others of that quality kept for a file that does not open."""
    def __init__(self, seconds=30.0):
        self.lock = threading.Lock()
        self.files = []
        self.asked = threading.Event()       # the card waits for a tap: look for the other qualities
        self.closed = threading.Event()      # nobody wants anything more
        self.lanes = 0                       # sources still looking
        self.offers = {}                     # source -> {address: listed file}, what it is checking now (a second one beside a first that keeps it waiting)
        self.end = time.monotonic() + seconds
        self.tapped = ''                     # the quality somebody waits for: the sources look at its files first
        self.left = {}                       # source -> the qualities it may still give; one that is not named here has not said so yet
        self.spare = None
        self.kept = None                     # called with each new file (the link history)
        self.takes = lambda item: True       # a download leaves out what it could not save (hosted_download.savable)
        self.judge = None                    # says of a file whether it may be another show of the same name (own_play)
        self.judged = {}                     # address -> what it said
        self.sure = False                    # a file without that doubt was taken: one in doubt never plays in its place

    def add(self, found):
        """One verified file and whatever came with it (alternatives, the unchecked spare)."""
        if not found:
            return
        new = []
        with self.lock:
            self.spare = self.spare or found.get('spare')
            for item in [found] + list(found.get('alternatives') or []):
                if item.get('url') and self.takes(item) and all(item['url'] != have['url'] for have in self.files):
                    plain = {k: v for k, v in item.items() if k not in ('alternatives', 'spare')}
                    self.files.append(plain)
                    new.append(plain)
        if self.kept:
            for item in new:
                self.kept(item)

    def offer(self, lane, listed=None, over=False):
        """What `lane` is checking now (as listed: quality, size in GB); `over`: that one is no file; nothing named: `lane` checks none any more. Only a file whose quality and
        size are named gets a box."""
        with self.lock:
            if listed and over:
                self.offers.get(lane, {}).pop(listed.get('url'), None)
            elif listed and listed.get('quality') and listed.get('size') and self.takes(listed):
                self.offers.setdefault(lane, {})[listed.get('url')] = {'url': listed.get('url') or '', 'quality': listed['quality'], 'size': float(listed['size']) * GIB, 'name': listed.get('name') or '', 'checking': True,
                                                                            **{k: listed[k] for k in ('headers', 'type', 'index_at', 'index_to') if (listed.get('index_at') or listed.get('index_to')) and listed.get(k)}}
            elif not listed:
                self.offers.pop(lane, None)

    def only(self, lane, still):
        """`lane` has handed over a file: of what it was checking these addresses alone go on."""
        with self.lock:
            kept = {url: item for url, item in self.offers.pop(lane, {}).items() if url in still}
            if kept:
                self.offers[lane] = kept

    def doubt(self, item):
        if self.judge is None:
            return False
        if item['url'] not in self.judged:
            self.judged[item['url']] = bool(self.judge(item))
        return self.judged[item['url']]

    def boxes(self, checked=False):
        """{quality: file}. A file still being checked only where no checked one is; `checked`: those alone. One that may be another show only where no sure one is."""
        with self.lock:
            files = self.files + ([] if checked else [item for one in self.offers.values() for item in one.values()])
        out = {}
        for late in (False, True) if self.judge and not self.sure else (False,):
            for item in files:
                if self.doubt(item) == late:
                    out.setdefault(bucket(item), item)
        return out

    def missing(self):
        return set(own_pipeline.BUCKETS) - set(self.boxes(checked=True))

    def may(self, quality):
        """Is a source still looking that may give this quality?"""
        with self.lock:
            done = sum(1 for some in self.left.values() if quality not in some)
        return self.looking() and self.lanes > done

    def settle(self, quality, stopped):
        """Somebody tapped this quality: waits for the first file of it that is good, from any source. False: none of them has one (or `stopped()`).
        Sir, 2026-12-31: "i shouldnt have needed to tap it twice it shoulda just shuffled to second version automatically"."""
        if quality not in self.boxes(checked=True):
            self.tapped = quality
            self.asked.set()      # somebody waits for that check: a source that has handed over a file goes on and says how it ended
        while not stopped() and quality not in self.boxes(checked=True):
            if not self.may(quality) and quality not in self.boxes():      # a box counts for itself: the card's time may be up while the last check still runs.
                break                                                      # A source always takes its offer back (_side_by_side)
            time.sleep(0.05)
        self.tapped = ''
        return quality in self.boxes(checked=True)

    def any_box(self, stopped):
        """Waits until there is a box again, or nobody looks any more."""
        while not stopped() and not self.boxes() and self.looking():
            time.sleep(0.05)
        return bool(self.boxes())

    def looking(self):
        return self.lanes > 0 and not self.closed.is_set() and time.monotonic() < self.end

    def others(self, found):
        """The other verified files of the same quality, in the order they came: never another quality."""
        with self.lock:
            files = list(self.files)
        return [item for item in files if bucket(item) == bucket(found) and item['url'] != found['url'] and not (self.sure and self.doubt(item))]

    def go_on(self, stopped):
        """A lane that has handed over its first file waits here -> True when the card asks for the other qualities, False when the play goes on without."""
        while not self.asked.is_set():
            if stopped() or self.closed.is_set() or time.monotonic() >= self.end:
                return False
            self.asked.wait(0.1)
        return not (stopped() or self.closed.is_set())


class Lane(object):
    """How one source speaks to the shelf: lane(listed) "I look at this file now", lane(listed, True) "it is none"."""
    def __init__(self, shelf, name):
        self.shelf, self.name = shelf, name

    def __call__(self, listed, over=False):
        self.shelf.offer(self.name, listed, over)

    def wish(self):
        """The quality somebody has tapped and waits for, or ''."""
        return self.shelf.tapped

    def left(self, qualities):
        """This source may still give these, and no other."""
        with self.shelf.lock:
            self.shelf.left[self.name] = set(qualities)


def wish(checking):
    return getattr(checking, 'wish', str)()


def say_left(checking, qualities):
    getattr(checking, 'left', lambda some: None)(qualities)


def row(found):
    """A verified hosted file in the shape the debrid rows have, so the same ranking and the same card take it. It is there to play now, like a stored file."""
    return {'name': found.get('name') or '', 'quality': bucket(found), 'size': (found.get('size') or 0) / GIB, 'cache': own_pipeline.CACHED,
            'site': found.get('site') or '', 'source': 'hosted', 'file': found}


class Rows(list):
    """The card's rows, best first. `pending` and `later` are what own_play's card asks a list that is not complete yet."""
    def __init__(self, shelf, rank):
        list.__init__(self)
        self.shelf, self.rank = shelf, rank
        self.fill()

    def fill(self):
        self[:] = self.rank([dict(row(item), doubt=True) if self.shelf.doubt(item) else row(item) for item in self.shelf.boxes().values()])

    def unmarked(self, row):
        """A listed file that is still being checked: its box is there, but it does not say BEST FIT yet (laptop, 2026-12-31: it said so for 8 s, then "Not found")."""
        return bool(row['file'].get('checking'))

    def pending(self):
        return self.shelf.missing() if self.shelf.looking() else set()

    def later(self, draw, pause=0.2):
        """The card is waiting for a tap: the sources go on, and `draw(rows)` runs for each new quality and once more when the looking is over."""
        self.shelf.asked.set()

        def told():
            return sorted((key, item['url'], bool(item.get('checking'))) for key, item in self.shelf.boxes().items())

        def watch():
            seen = (told(), True)
            while not self.shelf.closed.is_set():
                state = (told(), self.shelf.looking())
                if state != seen:
                    seen = state
                    self.fill()
                    draw(self)
                if not state[1]:
                    return
                time.sleep(pause)
        threading.Thread(target=watch, daemon=True).start()


def other_size(shown, found):
    """Is the file that is left another one than the box said? It plays all the same (Sir, 2026-12-31); the log says so. A copy of about the same size counts as the same."""
    return bool(shown) and not shown / SAME <= found <= shown * SAME


def chosen(rows, answer, failed=()):
    """The row the person's answer stands for: the tapped box's own, or (None: Best match) the first one that did not fail on the TV."""
    if answer in own_pipeline.BUCKETS:
        picked = stream_quality.best_of(rows).get(answer)
        if picked:
            return picked
    return next((item for item in rows if item['quality'] not in failed), rows[0])
