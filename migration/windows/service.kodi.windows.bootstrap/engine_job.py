"""Windows only: the peer engine lives no longer than Kodi (1.3, P2P safety).

A normal quit stops elementum.exe; a crashed or killed Kodi did not, and the engine ran on until the next start, a torrent with it, without the app's VPN watch (2026-12-25).
Kodi holds a Windows job object set to "kill on close" and puts its own engine in it. Windows closes Kodi's handles however Kodi ends, and then ends the engine.
Only the engine whose program lies in this profile's own Elementum folder, so another Kodi's is never touched. The handle is never closed here on purpose.
Compatible with Kodi's embedded Python 3.8."""
import os
import threading

import elementum_stale

KILL_ON_JOB_CLOSE = 0x2000
EXTENDED_LIMITS = 9                              # JobObjectExtendedLimitInformation
ACCESS = 0x1000 | 0x0100 | 0x0001                # query, set quota, terminate: what joining a job needs
EVERY = 1.0                                      # the engine is started about 10 s into a start and again after its own restarts


class Job:
    """The few kernel32 calls (ctypes). One per Kodi."""

    def __init__(self):
        import ctypes
        from ctypes import wintypes
        k = ctypes.WinDLL('kernel32', use_last_error=True)

        class Basic(ctypes.Structure):
            _fields_ = [('PerProcessUserTimeLimit', ctypes.c_int64), ('PerJobUserTimeLimit', ctypes.c_int64), ('LimitFlags', wintypes.DWORD),
                        ('MinimumWorkingSetSize', ctypes.c_size_t), ('MaximumWorkingSetSize', ctypes.c_size_t), ('ActiveProcessLimit', wintypes.DWORD),
                        ('Affinity', ctypes.c_size_t), ('PriorityClass', wintypes.DWORD), ('SchedulingClass', wintypes.DWORD)]

        class Extended(ctypes.Structure):
            _fields_ = [('BasicLimitInformation', Basic), ('IoInfo', ctypes.c_uint64 * 6), ('ProcessMemoryLimit', ctypes.c_size_t),
                        ('JobMemoryLimit', ctypes.c_size_t), ('PeakProcessMemoryUsed', ctypes.c_size_t), ('PeakJobMemoryUsed', ctypes.c_size_t)]
        k.CreateJobObjectW.restype = wintypes.HANDLE
        k.CreateJobObjectW.argtypes = (ctypes.c_void_p, wintypes.LPCWSTR)
        k.SetInformationJobObject.argtypes = (wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD)
        k.AssignProcessToJobObject.argtypes = (wintypes.HANDLE, wintypes.HANDLE)
        k.IsProcessInJob.argtypes = (wintypes.HANDLE, wintypes.HANDLE, ctypes.POINTER(wintypes.BOOL))
        k.OpenProcess.restype = wintypes.HANDLE
        k.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
        k.CloseHandle.argtypes = (wintypes.HANDLE,)
        self.ctypes, self.wintypes, self.k = ctypes, wintypes, k
        self.handle = k.CreateJobObjectW(None, None)          # no security attributes: no child inherits it, so only Kodi's end closes it
        if not self.handle:
            raise OSError(ctypes.get_last_error(), 'CreateJobObject')
        limits = Extended()
        limits.BasicLimitInformation.LimitFlags = KILL_ON_JOB_CLOSE
        if not k.SetInformationJobObject(self.handle, EXTENDED_LIMITS, ctypes.byref(limits), ctypes.sizeof(limits)):
            raise OSError(ctypes.get_last_error(), 'SetInformationJobObject')

    def add(self, pid):
        """'tied', 'already' or 'failed'."""
        process = self.k.OpenProcess(ACCESS, False, pid)
        if not process:
            return 'failed'
        try:
            inside = self.wintypes.BOOL()
            if self.k.IsProcessInJob(process, self.handle, self.ctypes.byref(inside)) and inside.value:
                return 'already'
            return 'tied' if self.k.AssignProcessToJobObject(self.handle, process) else 'failed'
        finally:
            self.k.CloseHandle(process)


def tie(profile, job, log, system=None):
    """Put this profile's running engine in the job. -> 'tied', 'already', 'not ours', 'none' or 'failed'."""
    addon = os.path.join(str(profile), 'addon_data', 'plugin.video.elementum')
    pid = elementum_stale.lock_pid(os.path.join(addon, '.lockfile'))
    if not pid:
        return 'none'
    system = system or elementum_stale.Windows()
    image, _ = system.look(pid)
    if image is None:
        return 'none'
    folder = os.path.normcase(os.path.abspath(system.long(os.path.join(addon, 'bin')))).rstrip('\\/') + os.sep
    if not os.path.normcase(os.path.abspath(system.long(image))).startswith(folder):
        return 'not ours'
    done = job.add(pid)
    if done == 'tied':
        log('Kodi Windows Elementum: the engine now ends with Kodi (pid %d)' % pid)
    return done


def watch(profile, monitor, log):
    """The service's thread. The job is made once and kept for the life of kodi.exe."""
    if os.name != 'nt':
        return None

    def work():
        said = False
        try:
            job = Job()
            while True:
                try:
                    if tie(profile, job, log) == 'failed' and not said:
                        said = True
                        log('Kodi Windows Elementum: the engine could not be tied to Kodi')
                except Exception as error:
                    if not said:
                        said = True
                        log('Kodi Windows Elementum: tying the engine failed (%s)' % type(error).__name__)
                if monitor.waitForAbort(EVERY):
                    return
        except Exception as error:
            log('Kodi Windows Elementum: no job object (%s)' % type(error).__name__)
    thread = threading.Thread(target=work, name='kodi-windows-engine-job', daemon=True)
    thread.start()
    return thread
