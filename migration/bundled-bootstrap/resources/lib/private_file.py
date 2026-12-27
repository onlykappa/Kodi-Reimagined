"""Atomic UTF-8 account files: mode 0600 on POSIX, protected user DACL on Windows.

Restrict an empty temporary file before writing any secret. Failure leaves the
previous destination untouched; Windows volumes without ACL support fail closed.
"""
import os
import tempfile


def _windows_private(fd):
    import ctypes
    import msvcrt
    from ctypes import wintypes as w
    adv = ctypes.WinDLL('advapi32', use_last_error=True)
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.GetCurrentProcess.restype = w.HANDLE
    kernel.ReOpenFile.argtypes = [w.HANDLE, w.DWORD, w.DWORD, w.DWORD]
    kernel.ReOpenFile.restype = w.HANDLE
    kernel.CloseHandle.argtypes = [w.HANDLE]
    kernel.LocalFree.argtypes = [w.HLOCAL]
    kernel.LocalFree.restype = w.HLOCAL
    adv.OpenProcessToken.argtypes = [w.HANDLE, w.DWORD, ctypes.POINTER(w.HANDLE)]
    adv.GetTokenInformation.argtypes = [w.HANDLE, ctypes.c_int, w.LPVOID, w.DWORD, ctypes.POINTER(w.DWORD)]
    adv.ConvertSidToStringSidW.argtypes = [w.LPVOID, ctypes.POINTER(w.LPWSTR)]
    adv.ConvertStringSecurityDescriptorToSecurityDescriptorW.argtypes = [w.LPCWSTR, w.DWORD, ctypes.POINTER(w.LPVOID), ctypes.POINTER(w.DWORD)]
    adv.SetKernelObjectSecurity.argtypes = [w.HANDLE, w.DWORD, w.LPVOID]

    def check(ok):
        if not ok:
            raise ctypes.WinError(ctypes.get_last_error())

    token = w.HANDLE()
    check(adv.OpenProcessToken(kernel.GetCurrentProcess(), 0x0008, ctypes.byref(token)))
    sid_text = w.LPWSTR()
    descriptor = w.LPVOID()
    try:
        size = w.DWORD()
        adv.GetTokenInformation(token, 1, None, 0, ctypes.byref(size))
        if not size.value:
            raise ctypes.WinError(ctypes.get_last_error())
        user = ctypes.create_string_buffer(size.value)
        check(adv.GetTokenInformation(token, 1, user, size, ctypes.byref(size)))
        # TOKEN_USER starts with SID_AND_ATTRIBUTES, whose first field is PSID.
        sid = ctypes.cast(user, ctypes.POINTER(w.LPVOID))[0]
        check(adv.ConvertSidToStringSidW(sid, ctypes.byref(sid_text)))
        sddl = 'D:P(A;;FA;;;%s)' % sid_text.value
        check(adv.ConvertStringSecurityDescriptorToSecurityDescriptorW(sddl, 1, ctypes.byref(descriptor), None))
        # Protect from inherited ACEs as well as replacing the DACL. Use the open
        # file handle, so pathname replacement cannot redirect the ACL operation.
        # CRT file handles do not request WRITE_DAC. Reopen the same file object
        # with that permission rather than reopening a mutable pathname.
        security_handle = kernel.ReOpenFile(msvcrt.get_osfhandle(fd), 0x00040000, 7, 0)
        if security_handle == w.HANDLE(-1).value:
            raise ctypes.WinError(ctypes.get_last_error())
        try:
            check(adv.SetKernelObjectSecurity(security_handle, 0x80000004, descriptor))
        finally:
            kernel.CloseHandle(security_handle)
    finally:
        if descriptor:
            kernel.LocalFree(descriptor)
        if sid_text:
            kernel.LocalFree(ctypes.cast(sid_text, w.LPVOID))
        kernel.CloseHandle(token)


def _restrict(fd):
    if os.name == 'nt':
        _windows_private(fd)
    else:
        os.fchmod(fd, 0o600)


def write(path, text):
    """Return False on filesystem/ACL failure; never publish a partial secret."""
    if not path:
        return False
    temp = None
    try:
        folder = os.path.dirname(path)
        os.makedirs(folder, exist_ok=True)
        fd, temp = tempfile.mkstemp(dir=folder, prefix='.token-')
        with os.fdopen(fd, 'w', encoding='utf-8') as handle:
            _restrict(handle.fileno())
            handle.write(text)
        os.replace(temp, path)
        return True
    except OSError:
        return False
    finally:
        if temp is not None:
            try:
                os.unlink(temp)
            except FileNotFoundError:
                pass
