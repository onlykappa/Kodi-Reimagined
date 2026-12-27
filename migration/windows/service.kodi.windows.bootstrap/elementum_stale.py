"""Windows only: an Elementum daemon left behind by a Kodi that did not close normally is ended before Elementum starts its new one (2026-12-18, fresh build).

A normal quit stops the daemon twice over: Elementum's own service terminates it when Kodi announces it is closing (daemon.py wait_for_abortRequested), and this add-on's
exit guard ends Kodi's whole process tree (taskkill /T) if Kodi is still there 3 s later. A Kodi that crashed or was ended from outside leaves elementum.exe running and holding
its port (18220). Elementum's own clean-up of a stale daemon (daemon.py start_elementumd: the pid in its .lockfile) only kills after checking /proc/<pid>/cmdline, which
Windows does not have, so it logs "Cannot verify process id, not killing it"; the new daemon then panics on "listen tcp :18220: bind" and Elementum restarts it again and
again (PC log 2026-12-18: 30+ restarts in 3 minutes, show pages took 13 to 18 s while it looped).

This runs at the very start of this add-on's service, about ten seconds before Elementum starts its daemon. It reads the pid in Elementum's .lockfile and ends that process only
when all three hold: its program is this Kodi's own Elementum binary (the same folder under this profile, so another Kodi's Elementum is never touched), it was started before
this Kodi (so it cannot be one this Kodi started), and Windows can open it. Compatible with Kodi's embedded Python 3.8."""
import os

QUERY = 0x1000        # PROCESS_QUERY_LIMITED_INFORMATION
TERMINATE = 0x0001    # PROCESS_TERMINATE


def stale(pid, image, started, own_folder, own_started):
    """True when the process is a leftover of this Kodi's Elementum: its program lies in own_folder and it started before this Kodi did."""
    if not pid or not image or started is None or own_started is None:
        return False
    folder = os.path.normcase(os.path.abspath(own_folder)).rstrip('\\/') + os.sep
    return os.path.normcase(os.path.abspath(image)).startswith(folder) and started < own_started


def lock_pid(lockfile):
    try:
        with open(lockfile, encoding='utf-8') as stream:
            return int(stream.read().strip(' \t\r\n\0') or 0)
    except (OSError, ValueError):
        return 0


class Windows:
    """The few kernel32 calls this needs (ctypes; nothing is imported unless it runs on Windows)."""

    def __init__(self):
        import ctypes
        from ctypes import wintypes
        self.ctypes, self.wintypes = ctypes, wintypes
        self.k = ctypes.WinDLL('kernel32', use_last_error=True)
        self.k.OpenProcess.restype = wintypes.HANDLE
        self.k.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
        self.k.GetCurrentProcess.restype = wintypes.HANDLE
        self.k.GetCurrentProcess.argtypes = ()
        timeptr = ctypes.POINTER(wintypes.FILETIME)
        self.k.GetProcessTimes.argtypes = (wintypes.HANDLE, timeptr, timeptr, timeptr, timeptr)
        self.k.GetProcessTimes.restype = wintypes.BOOL
        self.k.QueryFullProcessImageNameW.argtypes = (wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD))
        self.k.QueryFullProcessImageNameW.restype = wintypes.BOOL
        self.k.TerminateProcess.argtypes = (wintypes.HANDLE, wintypes.UINT)
        self.k.TerminateProcess.restype = wintypes.BOOL
        self.k.CloseHandle.argtypes = (wintypes.HANDLE,)
        self.k.GetLongPathNameW.argtypes = (wintypes.LPCWSTR, wintypes.LPWSTR, wintypes.DWORD)
        self.k.GetLongPathNameW.restype = wintypes.DWORD

    def _times(self, handle):
        w = self.wintypes
        created, ended, kernel, user = w.FILETIME(), w.FILETIME(), w.FILETIME(), w.FILETIME()
        if not self.k.GetProcessTimes(handle, self.ctypes.byref(created), self.ctypes.byref(ended), self.ctypes.byref(kernel), self.ctypes.byref(user)):
            return None
        return (created.dwHighDateTime << 32) | created.dwLowDateTime

    def own_started(self):
        return self._times(self.k.GetCurrentProcess())

    def look(self, pid):
        """(program path, start time) of a process, or (None, None)."""
        handle = self.k.OpenProcess(QUERY, False, pid)
        if not handle:
            return None, None
        try:
            size = self.wintypes.DWORD(1024)
            buffer = self.ctypes.create_unicode_buffer(1024)
            image = buffer.value if self.k.QueryFullProcessImageNameW(handle, 0, buffer, self.ctypes.byref(size)) else None
            return image, self._times(handle)
        finally:
            self.k.CloseHandle(handle)

    def long(self, path):
        """The full form of a path (Elementum is started by its 8.3 short name, KODITE~1\\PORTAB~1\\...); the path itself when Windows cannot say."""
        buffer = self.ctypes.create_unicode_buffer(1024)
        return buffer.value if self.k.GetLongPathNameW(str(path), buffer, 1024) else str(path)

    def end(self, pid):
        handle = self.k.OpenProcess(TERMINATE, False, pid)
        if not handle:
            return False
        try:
            return bool(self.k.TerminateProcess(handle, 1))
        finally:
            self.k.CloseHandle(handle)


def clear(profile, log, system=None):
    """End this Kodi's leftover Elementum daemon if there is one. Returns what was done: 'ended', 'not ours', 'none' or 'failed'."""
    if os.name != 'nt' and system is None:
        return 'none'
    addon = os.path.join(str(profile), 'addon_data', 'plugin.video.elementum')
    pid = lock_pid(os.path.join(addon, '.lockfile'))
    if not pid:
        return 'none'
    try:
        system = system or Windows()
        image, started = system.look(pid)
        folder = os.path.normcase(os.path.abspath(system.long(os.path.join(addon, 'bin')))).rstrip('\\/') + os.sep
        if image is None or not os.path.normcase(os.path.abspath(system.long(image))).startswith(folder):
            # No such process, or the number is another program's now: Elementum cannot check that on Windows and its daemon then exits at every start (PC 2026-12-25)
            os.remove(os.path.join(addon, '.lockfile'))
            log('Kodi Windows Elementum: removed a stale lock file (pid %d is not our engine)' % pid)
            return 'none' if image is None else 'not ours'
        if not stale(pid, system.long(image), started, system.long(os.path.join(addon, 'bin')), system.own_started()):
            return 'not ours'
        if system.end(pid):
            log('Kodi Windows Elementum: ended the daemon a previous Kodi left running (it held Elementum\'s port; pid %d)' % pid)
            return 'ended'
        log('Kodi Windows Elementum: a previous Kodi\'s daemon is still running and could not be ended (pid %d)' % pid)
        return 'failed'
    except Exception as error:
        log('Kodi Windows Elementum: leftover check failed (%s)' % type(error).__name__)
        return 'failed'
