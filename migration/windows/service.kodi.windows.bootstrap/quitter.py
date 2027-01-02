"""Windows only: Quit closes Kodi at once (owner 2026-12-23: "kodi can quit alot quicker, it doesnt really need to save work or anything ... couldnt it just force close?").

Kodi 21.3 saves its settings within about 20 ms of "Stopping the application" (after it has stopped the player) and then spends 5 to 10 s stopping one add-on after another.
So: the window is hidden at the press; Elementum is asked to close (/shutdown); and once Kodi's settings are on disk, the place in the film is stored, the TV is told to stop and
Elementum is gone, the programs this Kodi started and Kodi itself are ended. A second Windows process does the same after LIMIT seconds whatever happens in here.

Only programs that lie in this Kodi's own folders are ended with it: not a browser it opened, and never the installer of an update, which must outlive it.
Compatible with Kodi's embedded Python 3.8."""
import os
import re
import subprocess
import time

LIMIT, LIMIT_FILM = 2, 3          # seconds until Kodi is ended whatever happens; a film's place is stored after the player has closed, which can take longer
SETTLE, SETTLE_FILM = 0.3, 1.0    # seconds after Kodi saved its settings: Kodi stores a film's place in its database in a job of its own right after the player closed
ENGINE_WAIT = 1.2                 # seconds Elementum gets to close by itself
TV_WAIT = 1.8                     # seconds the TV gets to be told to stop
RESTART, KEEP_OUT = 65, (64, 66)  # Kodi's exit codes (AppParams.h): restart; power off and reboot, which Kodi asks Windows for only after it has stopped: left alone
NO_WINDOW = 0x08000000            # not together with DETACHED_PROCESS, which makes Windows ignore it: ping and taskkill then open a black window of their own
INSTALLER = 'kodi-reimagined-setup'
QUITTING = 'KodiIOS.Quitting'     # Home property read by engine_want (the shared lib): the torrent engine is not wanted again, so nothing wakes it or starts it anew
QUIT = 'KodiWindows.Quit'         # Home property: 'quit' or 'restart' from the press on; the Playing on TV page ends the film on the TV when it sees it


KEEP = 'KodiWindows.Keep'         # Home property: the process id of a program of ours that has to outlive Kodi (setup_again.py: it runs from this folder and waits for Kodi to be gone)


def flags(command_line):
    """Kodi's own switches (-p, --debug) of a command line, to open it again the same way."""
    rest = re.sub(r'^\s*("[^"]*"|\S+)', '', command_line or '')
    return [part for part in rest.split() if re.match(r'^-{1,2}[A-Za-z][\w-]*$', part)]


def opening(program, switches):
    """A second later: Kodi opens only once, and a new one that still finds the old one just shows the old window and leaves."""
    return 'cmd /d /s /c "ping -n 2 127.0.0.1 >nul & start "" "%s"%s"' % (program, ''.join(' ' + flag for flag in switches))


def command(pid, children=(), seconds=0, reopen=None):
    """What the second process runs: wait, end the children, end Kodi, and with `reopen` (kodi.exe, its switches) open it again, only when it was this command that ended Kodi
    (Kodi's own restart has opened the new one already otherwise). /s: cmd takes away the outer quotes only, so the path keeps its own."""
    steps = ''
    if seconds:
        steps += 'ping -n %d 127.0.0.1 >nul & ' % (seconds + 1)
    if children:
        steps += 'taskkill /F /T %s >nul 2>&1 & ' % ' '.join('/PID %d' % child for child in children)
    steps += 'taskkill /F /PID %d >nul 2>&1' % pid
    if reopen:
        steps += ' && ping -n 2 127.0.0.1 >nul && start "" "%s"%s' % (reopen[0], ''.join(' ' + flag for flag in reopen[1]))
    return 'cmd /d /s /c "%s"' % steps


def ours(found, pid, folders):
    """The processes this Kodi started that end with it: (pid, parent, program) rows -> pids."""
    homes = [os.path.normcase(os.path.abspath(str(folder))).rstrip('\\/') + os.sep for folder in folders]
    out, family = [], {pid}
    for _ in found:      # children of children too
        family |= {child for child, parent, _ in found if parent in family}
    for child, parent, program in found:
        if child in family and child != pid and program and not os.path.basename(program).lower().startswith(INSTALLER):
            if any(os.path.normcase(os.path.abspath(program)).startswith(home) for home in homes):
                out.append(child)
    return out


def safe(now, began, saved, film, tv, engine):
    """True when Kodi can be ended. `saved`: when its settings were written (None: not yet); `tv`: a film still plays on a TV; `engine`: Elementum still runs."""
    if saved is None or now - saved < (SETTLE_FILM if film else SETTLE):
        return False
    if tv and now - began < TV_WAIT:
        return False
    return not (engine and now - began < ENGINE_WAIT)


class Windows(object):
    """The few calls to Windows (ctypes)."""

    def __init__(self):
        import ctypes
        from ctypes import wintypes
        import elementum_stale
        self.ctypes, self.wintypes, self.look = ctypes, wintypes, elementum_stale.Windows()
        self.user, self.kernel = ctypes.WinDLL('user32'), ctypes.WinDLL('kernel32')
        self.kernel.GetCommandLineW.restype = wintypes.LPWSTR
        self.kernel.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
        self.kernel.CreateToolhelp32Snapshot.argtypes = (wintypes.DWORD, wintypes.DWORD)
        self.kernel.CloseHandle.argtypes = (wintypes.HANDLE,)
        for name in ('ShowWindowAsync', 'IsWindowVisible', 'GetWindowThreadProcessId'):
            getattr(self.user, name).argtypes = {'ShowWindowAsync': (wintypes.HWND, ctypes.c_int), 'IsWindowVisible': (wintypes.HWND,),
                                                 'GetWindowThreadProcessId': (wintypes.HWND, ctypes.POINTER(wintypes.DWORD))}[name]

    def windows(self):
        """This process's own windows that can be seen."""
        ctypes, wintypes, found, pid = self.ctypes, self.wintypes, [], os.getpid()

        def each(handle, _):
            owner = wintypes.DWORD()
            self.user.GetWindowThreadProcessId(handle, ctypes.byref(owner))
            if owner.value == pid and self.user.IsWindowVisible(handle):
                found.append(handle)
            return True
        self.user.EnumWindows(ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)(each), 0)
        return found

    def show(self, handles, on):
        for handle in handles:
            self.user.ShowWindowAsync(handle, 5 if on else 0)      # not ShowWindow: that waits for Kodi's own thread, which is busy closing

    def processes(self):
        ctypes, wintypes, rows = self.ctypes, self.wintypes, []

        class Entry(ctypes.Structure):
            _fields_ = [('size', wintypes.DWORD), ('usage', wintypes.DWORD), ('pid', wintypes.DWORD), ('heap', ctypes.c_size_t), ('module', wintypes.DWORD), ('threads', wintypes.DWORD),
                        ('parent', wintypes.DWORD), ('priority', wintypes.LONG), ('flags', wintypes.DWORD), ('exe', wintypes.WCHAR * 260)]
        self.kernel.Process32FirstW.argtypes = self.kernel.Process32NextW.argtypes = (wintypes.HANDLE, ctypes.POINTER(Entry))
        snapshot, entry, me = self.kernel.CreateToolhelp32Snapshot(2, 0), Entry(), os.getpid()
        entry.size = ctypes.sizeof(Entry)
        try:
            more = self.kernel.Process32FirstW(snapshot, ctypes.byref(entry))
            while more:
                rows.append((entry.pid, entry.parent))
                more = self.kernel.Process32NextW(snapshot, ctypes.byref(entry))
        finally:
            self.kernel.CloseHandle(snapshot)
        family = {me}
        for _ in range(4):
            family |= {pid for pid, parent in rows if parent in family}
        image = lambda pid: self.look.look(pid)[0]
        return [(pid, parent, self.look.long(image(pid) or '')) for pid, parent in rows if pid in family and pid != me]

    def end(self, children):
        """Ends the children and then Kodi itself, at once (taskkill takes one to three seconds to begin on a busy PC)."""
        for child in children:
            self.look.end(child)
        self.look.end(os.getpid())

    def running(self, pid):
        return bool(pid) and self.look.look(pid)[0] is not None

    def command_line(self):
        return self.kernel.GetCommandLineW()


def start(line, folder, popen=None):
    (popen or subprocess.Popen)(line, creationflags=NO_WINDOW, close_fds=True, cwd=str(folder), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def children(system, root, profile, home=None):
    keep = home.getProperty(KEEP) if home is not None else ''
    return [pid for pid in ours(system.processes(), os.getpid(), (system.look.long(str(root)), system.look.long(str(profile)))) if str(pid) != keep]


def last_word(system, root, profile, seconds, restart, popen=None, home=None):
    """Starts the second process that ends Kodi `seconds` from now."""
    reopen = (os.path.join(str(root), 'kodi.exe'), flags(system.command_line())) if restart else None
    start(command(os.getpid(), children(system, root, profile, home), seconds, reopen), root, popen)


def press(home, root, profile, restart, film, log, system=None, popen=None):
    """The Quit or Restart press on the Exit card, before Kodi is told: the window goes at once, and Kodi is certain to end."""
    try:
        system = system or Windows()
        home.setProperty(QUIT, 'restart' if restart else 'quit')
        last_word(system, root, profile, LIMIT_FILM if film else LIMIT, restart, popen, home)
        system.show(system.windows(), False)
        return True
    except Exception as error:      # Kodi then closes in its own time
        log('Kodi Windows quit: the window was not hidden: ' + type(error).__name__)
        return False


def shut_engine(pid, opener=None):
    """Everything in the engine is paused, then Elementum's own close request; it answers in milliseconds and then saves its downloads' places."""
    import urllib.request
    for route in ('torrents/pause', 'shutdown'):
        try:
            (opener or urllib.request.urlopen)('http://127.0.0.1:18220/' + route, timeout=1).close()
        except Exception:   # it closes the connection as it goes
            pass


def written(path):
    try:
        return os.path.getmtime(path)
    except OSError:
        return None


def finish(home, root, profile, restart, film, log, system=None, popen=None, clock=time.time, sleep=time.sleep):
    """From Kodi's own quit notice on (every way of closing it): hide, close Elementum, wait until it is safe, end Kodi."""
    import threading
    import elementum_stale
    began, limit = clock(), LIMIT_FILM if film else LIMIT
    system = system or Windows()
    pressed = home.getProperty(QUIT)
    home.setProperty(QUIT, 'restart' if restart else 'quit')
    home.setProperty(QUITTING, '1')
    if not pressed:
        last_word(system, root, profile, limit, restart, popen, home)
    hidden = system.windows()
    system.show(hidden, False)
    engine = elementum_stale.lock_pid(os.path.join(str(profile), 'addon_data', 'plugin.video.elementum', '.lockfile'))
    engine = engine if engine and engine in ours(system.processes(), os.getpid(), (system.look.long(str(profile)),)) else 0      # an old number may belong to any program by now
    if engine:
        threading.Thread(target=shut_engine, args=(engine,), name='kodi-windows-engine-close', daemon=True).start()
    settings, saved, gone, again = os.path.join(str(profile), 'guisettings.xml'), None, not hidden, False
    try:
        while clock() - began < limit:
            now = clock()
            if saved is None and (written(settings) or 0) >= began - 1:
                saved = now
            seen = system.windows()
            gone = gone or not seen
            if gone and seen:      # Kodi was opened again meanwhile: the new one only showed this window and left. This one still goes, and Kodi opens anew.
                again = True
                system.show(seen, False)
            if safe(now, began, saved, film, bool(home.getProperty('kw.tv.beat')), system.running(engine)):
                break
            sleep(0.05)
    except SystemExit:             # Kodi ends this thread too now; everything it saves first is saved by then
        pass
    log('Kodi Windows quit: ended after %.1f s (settings %s, Elementum %s%s)' % (clock() - began, 'saved' if saved else 'not seen', 'still there' if system.running(engine) else 'closed',
                                                                              ', opened again' if again else ''))
    if restart or again:
        start(opening(os.path.join(str(root), 'kodi.exe'), flags(system.command_line())), root, popen)
    system.end(children(system, root, profile, home))
