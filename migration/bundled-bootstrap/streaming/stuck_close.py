"""Windows: Stop never waits for a film's server (Laptop tester, 2026-12-30: Kodi hung for more than 6 minutes after a stop, 53 s after another).

Kodi plays a web film from its own address. Closing it, Kodi's main thread waits for the read that is under way. Kodi ends a read only when less than 1 byte a second comes for some
seconds; a server that goes on sending a few bytes never gets there, and the window stands still for as long as it likes.

The place in Kodi 21.3: after a jump a little ahead of what the open connection has given, CurlFile.cpp (CReadState::Seek) waits in FillBuffer for 32 KB more from it, and that loop never
asks whether the film was stopped: 11 minutes at 50 bytes a second. A server that is silent ends after 20 s, and each new try after as much again. Both seen in a Kodi with a local
server that does this, 2026-12-31.

So one thread looks twice a second, while a web film is there, whether Kodi's window still answers. When it does not and the film is over, the connections to the film's server are cut: the
read ends, and Kodi closes the film. Kodi asks again up to twice, so the look goes on until the window answers. Nothing is cut while Kodi answers, and nothing of a film that plays or
opens, however long the window is busy: closing sets "plays" to no before the wait begins (CloseFile, StopThread), and a film that takes another's place waits for nothing.

Python must be free for this: a script stops a web film with a builtin, not with Player.stop() (p2p_leave.first)."""
import ctypes
import os
import socket
import threading
import time
import urllib.parse

EVERY = 0.5           # seconds between two looks
AGAIN, TIMES = 0.05, 8      # and while the window stands still: so many cuts in a row between two looks. Kodi connects again at once, and a few bytes would keep it going
ANSWER_MS = 300       # so long the window may take for one answer
STUCK = 1.0           # the film is over and the window has not answered for this long
ALL_AFTER = 4.0       # still stuck this long after the first cut: the server had passed the film on to an address nobody told us, so every web connection goes
OWN_STUCK = 3.0       # the same for a film that comes through our own address on this PC (its kept opening, a P2P film): those close within 1.5 s by themselves
NONE_FOUND = 1.0      # the same when its server's addresses had no connection at all


def web_host(address):
    """The server of a film Kodi reads from the web by itself; '127.0.0.1:port' for one that comes through this PC (our own server may wait for a silent host just as long: 57.7 s, laptop,
    2026-12-31); else ''."""
    parts = urllib.parse.urlsplit(str(address or '').split('|', 1)[0])
    host = (parts.hostname or '').lower() if parts.scheme in ('http', 'https') else ''
    if host.startswith('127.'):
        try:
            return '%s:%d' % (host, parts.port) if parts.port else ''
        except ValueError:
            return ''
    return '' if host in ('localhost', '::1') else host


INDEX = '/film-index/'      # film_index.MARK: Kodi has the film's first bytes and its index from this PC, and reads all the rest from the film's own server


def beyond(address):
    """The film's own server behind such an address, '' for any other. Asked in memory: film_index.py runs in this same Python."""
    if INDEX not in str(address):
        return ''
    import film_index
    return web_host(film_index.beyond(address))


def addresses(host):
    if host.startswith('127.'):
        return {host}
    try:
        return {row[4][0] for row in socket.getaddrinfo(host, None, type=socket.SOCK_STREAM)}
    except (OSError, UnicodeError):
        return set()


# ---- Windows ---------------------------------------------------------------------------------------------------------------------------------------------------------

class _Handle(ctypes.Structure):
    _fields_ = [('value', ctypes.c_size_t), ('count', ctypes.c_size_t), ('pointers', ctypes.c_size_t), ('access', ctypes.c_uint32), ('kind', ctypes.c_uint32),
                ('attributes', ctypes.c_uint32), ('reserved', ctypes.c_uint32)]


def _handles():
    """Every handle of this program with its kind, without touching one: a question to a pipe that is being read would wait for that read."""
    ask = ctypes.WinDLL('ntdll').NtQueryInformationProcess
    ask.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_uint32, ctypes.POINTER(ctypes.c_uint32)]
    ask.restype = ctypes.c_long
    size, needed = 1 << 18, ctypes.c_uint32()
    for _ in range(6):
        space = ctypes.create_string_buffer(size)
        if ask(ctypes.c_void_p(-1), 51, space, size, ctypes.byref(needed)) == 0:      # 51: ProcessHandleInformation
            count = ctypes.c_size_t.from_buffer(space).value
            return list((_Handle * count).from_buffer(space, 2 * ctypes.sizeof(ctypes.c_size_t)))
        size = max(size * 2, needed.value + 4096)
    return []


def connections():
    """-> [(socket handle, the other side's address)] of this program; on this PC itself with its port ('127.0.0.1:50000')."""
    probe = socket.socket()
    try:
        rows = _handles()
        like = next(((r.kind, r.access) for r in rows if r.value == probe.fileno()), None)
    finally:
        probe.close()
    peer = ctypes.WinDLL('ws2_32').getpeername
    peer.argtypes = [ctypes.c_size_t, ctypes.c_void_p, ctypes.POINTER(ctypes.c_int)]
    out = []
    for row in rows:
        if (row.kind, row.access) != like:
            continue
        name, length = ctypes.create_string_buffer(128), ctypes.c_int(128)
        if peer(row.value, name, ctypes.byref(length)):
            continue
        family = int.from_bytes(name.raw[:2], 'little')
        if family == socket.AF_INET:
            other = socket.inet_ntop(socket.AF_INET, name.raw[4:8])
            if other.startswith('127.'):
                other += ':%d' % int.from_bytes(name.raw[2:4], 'big')
        elif family == socket.AF_INET6:
            other = socket.inet_ntop(socket.AF_INET6, name.raw[8:24])
            other = other[7:] if other.startswith('::ffff:') else other
        else:
            continue
        out.append((row.value, other))
    return out


class _Disconnect(ctypes.Structure):
    _fields_ = [('mode', ctypes.c_uint32), ('seconds', ctypes.c_int64)]


_ASKED = []      # what Windows was given for a cut stays in memory until it has answered: it writes there
PENDING = 0x103


def _abort(handle):
    """Breaks one connection off, as a server that is gone would. The handle stays with its owner. shutdown() is not enough: with Kodi's curl (7.67) a read from a server that says
    nothing at all went on as before; closesocket() from here would free the number for another connection while curl still uses it (both tried, 2026-12-31)."""
    ask = ctypes.WinDLL('ntdll').NtDeviceIoControlFile
    ask.argtypes = [ctypes.c_void_p] * 5 + [ctypes.c_uint32, ctypes.c_void_p, ctypes.c_uint32, ctypes.c_void_p, ctypes.c_uint32]
    ask.restype = ctypes.c_uint32
    _ASKED[:] = [one for one in _ASKED if one[0][0] & 0xFFFFFFFF == PENDING]
    status, order = (ctypes.c_size_t * 2)(PENDING), _Disconnect(4, -1)      # 4: abortive
    _ASKED.append((status, order))
    answer = ask(handle, None, None, None, status, 0x1202B, ctypes.byref(order), ctypes.sizeof(order), None, 0)      # IOCTL_AFD_PARTIAL_DISCONNECT
    if answer != PENDING:
        status[0] = answer      # done or refused: nothing is written there any more
    return answer in (0, PENDING)


def _connecting(handle):
    """Has the server not answered the connection yet? Kodi waits 30 s for that, up to three times (94 s in the test Kodi)."""
    ask = ctypes.WinDLL('ws2_32').getsockopt
    ask.argtypes = [ctypes.c_size_t, ctypes.c_int, ctypes.c_int, ctypes.c_void_p, ctypes.POINTER(ctypes.c_int)]
    since, length = ctypes.c_uint32(0), ctypes.c_int(4)
    return ask(handle, 0xFFFF, 0x700C, ctypes.byref(since), ctypes.byref(length)) == 0 and since.value == 0xFFFFFFFF      # SOL_SOCKET, SO_CONNECT_TIME: -1


def _replace(handle):
    """Windows cannot break off a connection that is still being made. So it is closed, and a dead one (to this PC, broken off) takes its number: the owner finds an error at once and
    closes that. PyDLL: no other Python thread gets between the two calls.

    A thread of Kodi itself can: if it opens a file or a connection in those microseconds, that may get the number. Kodi's curl then works on and closes a stranger's handle: that file or
    connection fails, and what comes of it depends on whose it was. So this is only done for a film that is over (look) while Kodi stands still, when it would do so for up to 94 s."""
    calls = ctypes.PyDLL('ws2_32')
    calls.socket.restype = ctypes.c_size_t
    calls.closesocket.argtypes = [ctypes.c_size_t]
    door = socket.socket()
    try:
        door.bind(('127.0.0.1', 0))
        door.listen(1)
        other = ctypes.create_string_buffer(int(socket.AF_INET).to_bytes(2, 'little') + door.getsockname()[1].to_bytes(2, 'big') + bytes([127, 0, 0, 1]) + bytes(8), 16)
        spare = []
        calls.closesocket(handle)
        while len(spare) < 64:
            new = calls.socket(2, 1, 6)
            if new == handle:
                break
            spare.append(new)
        for one in spare:
            calls.closesocket(one)
        if new != handle:
            return True      # somebody else has the number now, or nobody: no more can be done
        join = ctypes.WinDLL('ws2_32').connect
        join.argtypes = [ctypes.c_size_t, ctypes.c_void_p, ctypes.c_int]
        join(handle, other, 16)
        return _abort(handle)
    finally:
        door.close()


def cut(only=(), every=False, rows=None):
    """Breaks off the connections to the addresses `only`; `every`: and all others that leave this PC. -> how many."""
    count = 0
    for handle, other in connections() if rows is None else rows:
        if other in only or every and not (other.startswith('127.') or other == '::1'):
            count += _abort(handle) or _connecting(handle) and _replace(handle)
    return count


class Window:
    """Kodi's own window: answers() is False while its main thread stands still. A PC may run two Kodis, so only this program's window counts."""
    def __init__(self):
        self.handle = None

    def _find(self):
        user, found = ctypes.WinDLL('user32'), []
        kind = ctypes.WINFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p)
        user.EnumWindows.argtypes = [kind, ctypes.c_void_p]
        user.GetWindowThreadProcessId.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_uint32)]
        user.GetClassNameW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_int]

        def each(handle, _):
            owner, name = ctypes.c_uint32(), ctypes.create_unicode_buffer(64)
            user.GetWindowThreadProcessId(handle, ctypes.byref(owner))
            user.GetClassNameW(handle, name, 64)
            if owner.value == os.getpid() and name.value.lower() == 'kodi':
                found.append(handle)
                return 0
            return 1
        user.EnumWindows(kind(each), None)
        return found[0] if found else None

    def answers(self):
        self.handle = self.handle or self._find()
        if not self.handle:
            return True      # unknown: nothing is cut
        user, result = ctypes.WinDLL('user32', use_last_error=True), ctypes.c_size_t()
        ask = user.SendMessageTimeoutW
        ask.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_size_t, ctypes.c_ssize_t, ctypes.c_uint, ctypes.c_uint, ctypes.POINTER(ctypes.c_size_t)]
        ask.restype = ctypes.c_ssize_t
        if ask(self.handle, 0, 0, 0, 0, ANSWER_MS, ctypes.byref(result)):      # 0: WM_NULL, it does nothing
            return True
        if ctypes.get_last_error() == 1400:      # that window is gone
            self.handle = None
            return True
        return False


# ---- the look --------------------------------------------------------------------------------------------------------------------------------------------------------

class Watch:
    """playing() -> (is a film open or being opened, its address). answers() -> Kodi's window answers. look() -> how many connections were cut."""
    def __init__(self, playing, answers, cutter=cut, find=addresses, clock=time.monotonic, log=lambda text: None,
                 side=lambda work: threading.Thread(target=work, name='stuck-close-name', daemon=True).start(), beyond=beyond):
        self.playing, self.answers, self.cutter, self.find, self.clock, self.log = playing, answers, cutter, find, clock, log
        self.side, self.beyond, self.door = side, beyond, set()
        self.host, self.known, self.stuck, self.first, self.total = '', set(), None, None, 0
        self.every = False

    def _learn(self, host):
        known = self.find(host)
        if host == self.host:
            self.known = known | self.door

    def look(self):
        now = self.clock()
        on, address = self.playing()      # Kodi answers this without its main thread
        if on and address:
            host = self.beyond(address)
            self.door = {web_host(address)} if host else set()      # both ends: Kodi may wait for either
            host = host or web_host(address)
            if host != self.host:
                self.host, self.known = host, set()
                if host:
                    self.side(lambda: self._learn(host))      # its own thread: a lookup may hang for as long as the network is away
        if not self.host:
            return 0
        if self.answers():
            self._over(now)
            if not on:
                self.host = ''      # it is over and closed: a page that keeps the window busy later is not its doing
            return 0
        if on:
            self._over(now)      # it plays: the window is busy with something else
            return 0
        self.stuck = now if self.stuck is None else self.stuck
        own = self.host.startswith('127.')      # only its own port, never everything
        if now - self.stuck < (OWN_STUCK if own else STUCK):
            return 0
        self.first = now if self.first is None else self.first
        since = now - self.first
        self.every = not own and (not self.known or since >= ALL_AFTER or not self.total and since >= NONE_FOUND)
        return self.again()

    def _over(self, now):
        if self.total and self.stuck is not None:      # not so many connections: a dead one that Kodi has not put away yet counts each time
            self.log('stuck close: Kodi answers again after %.1f s, cut %d times' % (now - self.stuck, self.total))
        self.stuck, self.first, self.total = None, None, 0

    def again(self):
        """One more cut while the window stands still. -> how many, None when there is no reason to."""
        if self.first is None:
            return None
        if self.playing()[0]:      # Kodi went on between two looks and opens the next film: its connection was cut too, and a good kept link was forgotten (laptop, 2026-12-31)
            self._over(self.clock())
            return None
        count = self.cutter(self.known, self.every)
        self.total += count
        return count


def start(xbmc, monitor, log):
    """The thread of the running app; it ends with Kodi. Windows only."""
    if os.name != 'nt':
        return None
    player = xbmc.Player()

    def playing():
        try:
            on = bool(player.isPlaying())      # not isPlayingVideo: that is False until the first picture, and a film can hang before it
            return on, str(player.getPlayingFile() or '') if on else ''
        except Exception:      # it stopped between the two questions
            return False, ''
    watch = Watch(playing, Window().answers, log=log)

    def run():
        while not monitor.abortRequested():
            time.sleep(AGAIN if watch.first is not None else EVERY)      # not waitForAbort: it could wait for the thread that stands still
            try:
                watch.look()
                for _ in range(TIMES):
                    if watch.again() is None:
                        break
                    time.sleep(AGAIN)
            except Exception as error:      # noqa: BLE001 - the look must go on
                log('stuck close: %s' % type(error).__name__)
                time.sleep(5)
    thread = threading.Thread(target=run, name='stuck-close', daemon=True)
    thread.start()
    return thread
