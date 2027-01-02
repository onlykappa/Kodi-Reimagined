"""The show page scrolls as ONE page (Sir 2026-12-26: "the whole page should move not just the episode list when i swipe up and down").

ui/show.py lays everything out at its full height in one group (9900): title block, season chips, every episode, then Starring and the other rows. Nothing inside it scrolls;
this moves the group. The wheel, a swipe, the drag bar and keys all change one offset; a pointer resting on a row only marks it. Positions are canvas units."""
PAGE, BAR = 9900, 9990
LEFT = -420                      # ui/show.py: the page's place in its column
ROW_H = 232
LIST_TOP = 762                   # ui/show.py LIST_TOP: where the episodes start on the page
BELOW = (390, 390, 514, 350)     # ui/show.py below_heights(): Starring, Crew, More Like This, Videos
ROWS = (5301, 5302, 5303, 5304)
TITLE = (9001, 9002, 9003, 9005, 9111, 9112, 61)
BAR_X, BAR_TOP, BAR_FOOT = 1886, 130, 10
ASIDE_FROM = 20                   # scrolled so far, the title and the chips make room for Back (ui/show.py ROOM_FOR_BACK), before the title is as high as Back
SHORTEST = 120                    # board settings-21: the thumb is never shorter


class Page:
    def __init__(self):
        self.path = self.seen = None
        self.offset = self.target = 0.0
        self.content = self.view = 1080
        self.hold = None

    @property
    def limit(self):
        return max(0, self.content - self.view)

    def clamp(self, value):
        return float(min(self.limit, max(0, value)))

    def measure(self, path, count, below, view, held=False):
        """`below`: which of the four rows take up their place. A different show starts at the top. The height changes only when there is something new to say: not while
        the episodes load (the last height stays, and a new show has no bar yet) and not under a hand on the page or the bar, so the bar keeps one length (Sir 2026-12-26)."""
        if path != self.path:
            self.path, self.seen, self.offset, self.target, self.content = path, None, 0.0, 0.0, view
        self.view = view
        if not count or (held and self.content > view):
            return
        self.content = LIST_TOP + count * ROW_H + sum(h for h, there in zip(BELOW, below) if there) + 20
        self.offset, self.target = self.clamp(self.offset), self.clamp(self.target)

    def by(self, distance):
        self.target = self.clamp(self.target + distance)

    def to(self, offset):
        self.offset = self.target = self.clamp(offset)

    def follow(self, focus, item, below, held):
        """Keys move the focus and the page brings it into sight, by as little as that takes. `held`: a hand is on the page or the bar, was a moment ago, or the pointer
        moved: the focus is only noted (seen in Kodi 2026-12-26: a row lit up under the pointer mid-swipe and threw the page to the top or far down). A row already
        wholly in sight never moves the page, so a row under a resting pointer cannot either."""
        if (focus, item) == self.seen or (focus not in (60, 52) + ROWS + TITLE):
            return
        self.seen = focus, item
        if held:
            return
        if focus in TITLE:
            self.target = 0.0
            return
        if focus in (60, 52):
            top, height = LIST_TOP + (item - 1) * ROW_H, ROW_H
        else:
            n = ROWS.index(focus)
            height = BELOW[n]
            under = sum(h for h, there in zip(BELOW, below) if there)
            top = self.content - 20 - under + sum(h for h, there in zip(BELOW[:n], below) if there)
        if top - self.target < 40:
            self.target = 0.0 if focus in (60, 52) and item <= 1 else self.clamp(top - 40)
        elif top + height - self.target > self.view - 20:
            self.target = self.clamp(top + height - self.view + 20)

    def ease(self, seconds):
        """A short glide towards where the keys or the wheel sent the page. True while it moves."""
        if self.offset == self.target:
            return False
        self.offset += (self.target - self.offset) * min(1.0, seconds * 14)
        if abs(self.target - self.offset) < 1:
            self.offset = self.target
        return True

    def thumb(self):
        """The drag bar's top and height."""
        track = self.view - BAR_TOP - BAR_FOOT
        height = max(SHORTEST, track * self.view // max(self.content, self.view))
        return int(BAR_TOP + (track - height) * (self.offset / self.limit if self.limit else 0)), int(height)

    def grab(self, y):
        """A press on the bar at canvas height y. On the thumb, it keeps its place under the pointer; beside it, its middle comes to the pointer."""
        top, height = self.thumb()
        self.hold = y - top if top <= y <= top + height else height / 2

    def drag(self, y):
        height = self.thumb()[1]
        room = self.view - BAR_TOP - BAR_FOOT - height
        if room > 0:
            self.to((y - BAR_TOP - (self.hold if self.hold is not None else height / 2)) * self.limit / room)


class Hover:
    """A pointer that moved a moment ago is hovering. A wheel notch, a swipe or a held bar moves it too and is not a hover."""
    RECENT, SLACK = .4, 2

    def __init__(self):
        self.at, self.moved = None, -10 ** 9

    def look(self, position, now, scrolling):
        if self.at is not None and max(abs(position[0] - self.at[0]), abs(position[1] - self.at[1])) > self.SLACK:
            self.moved = now
        self.at = position
        return not scrolling and now - self.moved < self.RECENT
