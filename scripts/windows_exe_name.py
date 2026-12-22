"""Give a Windows program a readable name in the Windows Firewall pop-up (owner 2026-12-20).

The peer engine (elementum.exe) ships with no version resource, so the pop-up that asks to let it use the
network shows just "elementum". The pop-up shows the program's FileDescription, so the package writes one
into the exe with the Windows resource API (BeginUpdateResource / UpdateResource): no outside tool.

  python scripts/windows_exe_name.py <exe> "Kodi Reimagened (peer engine)"

Windows only. The exe's other bytes are not changed, and the exe is left alone if it is not a Windows program.

The resource API rewrites the program and drops anything appended after its sections. Elementum's plugin reads the last 40 bytes of elementum.exe as a checksum
(a 40-digit hex line the engine build appends); without it the plugin logs NUL bytes, dies with "embedded null character" and the engine never starts (found on the PC 2026-12-20,
build b82471e9). So the trailing checksum is read first and written back after the update.
"""
import ctypes
import os
from pathlib import Path
import re
import struct
import sys

VS_VERSION_INFO, RT_VERSION, LANG_US = 1, 16, 0x0409


def _pad(data):
    return data + b'\0' * (-len(data) % 4)


def _node(key, value=b'', children=b'', text=False):
    """One VS_VERSIONINFO node: length, value length, type, key, value, children (all 4-byte aligned)."""
    head = _pad(struct.pack('<HHH', 0, 0, 1 if text else 0) + (key + '\0').encode('utf-16-le'))
    body = head + _pad(value) + children
    size = len(body)
    length = (len(value) // 2 if text else len(value))
    return struct.pack('<HHH', size, length, 1 if text else 0) + body[6:]


def version_resource(description, product=None, name='elementum.exe', version=(1, 0, 0, 0)):
    """The bytes of a VS_VERSIONINFO resource carrying FileDescription, ProductName, InternalName and OriginalFilename."""
    product = product or description
    ms, ls = (version[0] << 16) | version[1], (version[2] << 16) | version[3]
    fixed = struct.pack('<IIIIIIIIIIIII', 0xFEEF04BD, 0x10000, ms, ls, ms, ls, 0x3F, 0, 0x4, 0x1, 0, 0, 0)
    strings = b''.join(_pad(_node(k, (v + '\0').encode('utf-16-le'), text=True)) for k, v in (
        ('CompanyName', 'Kodi Reimagined'), ('FileDescription', description), ('FileVersion', '.'.join(map(str, version))),
        ('InternalName', name), ('OriginalFilename', name), ('ProductName', product), ('ProductVersion', '.'.join(map(str, version)))))
    table = _pad(_node('040904B0', children=strings))
    info = _pad(_node('StringFileInfo', children=table))
    translation = _pad(_node('Translation', struct.pack('<HH', LANG_US, 0x04B0)))
    var = _pad(_node('VarFileInfo', children=translation))
    return _node('VS_VERSION_INFO', fixed, info + var)


TRAILER = re.compile(rb'[0-9a-f]{40}\n?$')


def read_trailer(exe):
    """The hex checksum line appended after the program's data (b'' when there is none)."""
    with open(exe, 'rb') as handle:
        handle.seek(0, os.SEEK_END)
        handle.seek(max(0, handle.tell() - 64))
        found = TRAILER.search(handle.read())
    return found.group(0) if found else b''


def keep_trailer(exe, trailer):
    """Put the trailer back at the end of exe if the update dropped it. True when the file ends with it."""
    if not trailer:
        return True
    with open(exe, 'rb+') as handle:
        handle.seek(0, os.SEEK_END)
        handle.seek(max(0, handle.tell() - len(trailer)))
        if handle.read() == trailer:
            return True
        handle.seek(0, os.SEEK_END)
        handle.write(trailer)
    return True


def set_description(exe, description, product=None):
    """Write the version resource into exe. True on success. False, with the file left exactly as it was, off Windows, when it cannot be
    updated, or when its trailing checksum cannot be kept (a package must never ship an engine the plugin cannot start)."""
    if os.name != 'nt':
        return False
    exe = str(Path(exe))
    original = Path(exe).read_bytes()
    trailer = read_trailer(exe)
    kernel = ctypes.windll.kernel32
    kernel.BeginUpdateResourceW.restype = ctypes.c_void_p
    kernel.BeginUpdateResourceW.argtypes = [ctypes.c_wchar_p, ctypes.c_bool]
    kernel.UpdateResourceW.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_ushort, ctypes.c_void_p, ctypes.c_ulong]
    kernel.EndUpdateResourceW.argtypes = [ctypes.c_void_p, ctypes.c_bool]
    ok = False
    handle = kernel.BeginUpdateResourceW(exe, False)
    if handle:
        data = version_resource(description, product, Path(exe).name)
        buffer = ctypes.create_string_buffer(data, len(data))
        done = kernel.UpdateResourceW(handle, RT_VERSION, VS_VERSION_INFO, LANG_US, buffer, len(data))
        ok = bool(kernel.EndUpdateResourceW(handle, not done)) and bool(done)
    try:
        if ok:
            keep_trailer(exe, trailer)
            ok = read_trailer(exe) == trailer and (not trailer or Path(exe).read_bytes().endswith(trailer))
    except OSError:
        ok = False
    if not ok:
        Path(exe).write_bytes(original)
    return ok


if __name__ == '__main__':
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    print('ok' if set_description(sys.argv[1], sys.argv[2]) else 'not changed')
