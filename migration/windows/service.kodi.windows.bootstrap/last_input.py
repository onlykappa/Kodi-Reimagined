"""Which was used last: a controller, or the PC's keyboard and mouse? (Sir, 2026-12-23: the on-screen keys only for a remote or controller.) Compatible with Python 3.8.

Kodi does not tell a skin or an add-on. Windows does: GetLastInputInfo gives the time of the last key press or mouse move, XInput the state of an Xbox controller and
winmm that of any other (PlayStation and older pads). While a controller was the last thing used, the home property KodiWindows.Controller is set, and the keyboard dialog
(ui/keyboard12.py) opens with its keys. Many remotes look like a PC keyboard to Windows; for those, Up or Down in the plain box brings the keys.
Only that something was pressed is looked at, never which key, and nothing is kept or logged but the change from one to the other.
"""
import ctypes

PROPERTY = 'KodiWindows.Controller'
STEP = .1              # a press lasts about a tenth of a second
LOOK = 5               # with no controller connected: how often to look for one (asking for an absent one is slow)
STICK = .5             # how far a stick must be pushed: worn sticks move a little by themselves
MISSES = 3             # reads that fail in a row before a controller counts as gone


class Last:
    """pads() -> {controller: state}; a state is None or (0, ...) at rest and anything else while pressed. pc() -> a number that changes on a key press or mouse move."""

    def __init__(self, pads, pc):
        self.pads, self.pc = pads, pc
        self.before, self.tick, self.controller = {}, pc(), False

    def look(self):
        """True while a controller was the last thing used."""
        now, tick = self.pads(), self.pc()
        # a change to something pressed; a button that some odd device holds down for ever is no use of it
        used = any(state and name in self.before and state != self.before[name] for name, state in now.items())
        if used:
            self.controller = True
        elif tick != self.tick:
            self.controller = False
        self.before, self.tick = now, tick
        return self.controller


def stick(x, y):
    """A pushed stick as one of four directions, or 0. x and y from -1 to 1."""
    if max(abs(x), abs(y)) < STICK:
        return 0
    return (1 if x > 0 else 2) if abs(x) >= abs(y) else (3 if y > 0 else 4)


class XState(ctypes.Structure):
    _fields_ = [('packet', ctypes.c_uint32), ('buttons', ctypes.c_uint16), ('lt', ctypes.c_ubyte), ('rt', ctypes.c_ubyte),
                ('lx', ctypes.c_int16), ('ly', ctypes.c_int16), ('rx', ctypes.c_int16), ('ry', ctypes.c_int16)]


class JoyInfo(ctypes.Structure):
    _fields_ = [(name, ctypes.c_uint32) for name in ('size', 'flags', 'x', 'y', 'z', 'r', 'u', 'v', 'buttons', 'number', 'pov', 'reserved1', 'reserved2')]


class LastInput(ctypes.Structure):
    _fields_ = [('size', ctypes.c_uint32), ('time', ctypes.c_uint32)]


def x_pressed(s):
    held = (s.buttons, stick(s.lx / 32768.0, s.ly / 32768.0), stick(s.rx / 32768.0, s.ry / 32768.0), s.lt > 128, s.rt > 128)
    return held if any(held) else None


def joy_pressed(i):
    pov = 0 if (i.pov & 0xFFFF) == 0xFFFF else i.pov + 1
    held = (i.buttons, pov, stick(i.x / 32767.5 - 1, i.y / 32767.5 - 1))
    return held if any(held) else None


class Windows:
    """Windows' own answers."""

    def __init__(self):
        self.user32, self.winmm, self.xinput = ctypes.WinDLL('user32'), ctypes.WinDLL('winmm'), None
        for name in ('xinput1_4', 'xinput9_1_0'):
            try:
                self.xinput = ctypes.WinDLL(name)
                break
            except OSError:
                continue
        self.here = {}                    # controllers that answer: name -> failed reads in a row

    def pc(self):
        info = LastInput(ctypes.sizeof(LastInput), 0)
        self.user32.GetLastInputInfo(ctypes.byref(info))
        return info.time

    def read(self, name):
        """(it is there, what is pressed)."""
        kind, n = name
        if kind == 'x':
            state = XState()
            return self.xinput.XInputGetState(n, ctypes.byref(state)) == 0, x_pressed(state)
        info = JoyInfo(ctypes.sizeof(JoyInfo), 0xFF)              # JOY_RETURNALL
        return self.winmm.joyGetPosEx(n, ctypes.byref(info)) == 0, joy_pressed(info)

    def search(self):
        names = ([('x', n) for n in range(4)] if self.xinput else []) + [('joy', n) for n in range(min(16, self.winmm.joyGetNumDevs()))]
        for name in names:
            if name not in self.here and self.read(name)[0]:
                self.here[name] = 0

    def pads(self):
        out = {}
        for name in list(self.here):
            there, pressed = self.read(name)
            self.here[name] = 0 if there else self.here[name] + 1
            if there:
                out[name] = pressed
            elif self.here[name] >= MISSES:
                del self.here[name]
        return out


def run(xbmc, xbmcgui, monitor, log, windows=None):
    windows = windows or Windows()
    home, last, shown, waited = xbmcgui.Window(10000), Last(windows.pads, windows.pc), False, LOOK
    home.clearProperty(PROPERTY)
    while not monitor.abortRequested():
        if waited >= LOOK:
            waited = 0
            windows.search()
        controller = last.look()
        if controller != shown:
            shown = controller
            if controller:
                home.setProperty(PROPERTY, '1')
            else:
                home.clearProperty(PROPERTY)
            log('[kodi-windows] now used: ' + ('a controller' if controller else 'the PC keyboard or mouse'))
        step = STEP if windows.here else 1
        waited += step
        if monitor.waitForAbort(step):
            return
