"""Windows only: make the bundled FFmpeg open a fragmented MP4 by its index (mfra) instead of walking every fragment.

PC 2026-12-15 (fresh build 153, Drive library): Drive films and episodes are fragmented MP4 with an mfra index at the end. Stock Kodi 21.3 walks the file moof by moof, one request about 0.13 s
each, so a 4K film (200 fragments) took 26 to 28 s to the first picture and a 50-fragment file 5 to 8 s. The phone's Kodi is patched to read the index (use_mfra_for=pts, kodi-21.3-portrait.patch).
On Windows FFmpeg is inside kodi.exe; its option table holds use_mfra_for with the default -1 (auto), min -1, max 2 (pts). This changes that one default to 2, the same as the phone's patch.
Measured on the PC, same files: Interstellar 4K 27 s to 5.2 s, Man of Steel 4K 31.7 s to 6.0 s, an episode 15.3 s to 7.0 s; a seek and the length (2:49:04) were right.

patch(path) returns 'patched', 'already' or raises ValueError when the option entry is not found exactly once (a different Kodi build must be looked at by a person, not guessed)."""
import re
import struct
import sys

NAME = b'use_mfra_for\x00'
AUTO, PTS = -1, 2


def _sections(data):
    pe = struct.unpack_from('<I', data, 0x3C)[0]
    if data[pe:pe + 4] != b'PE\0\0':
        raise ValueError('Not a Windows program file')
    count = struct.unpack_from('<H', data, pe + 6)[0]
    size = struct.unpack_from('<H', data, pe + 20)[0]
    base = struct.unpack_from('<Q', data, pe + 24 + 24)[0]
    out = []
    for k in range(count):
        at = pe + 24 + size + k * 40
        _virtual, rva, raw_size, raw = struct.unpack_from('<IIII', data, at + 8)
        out.append((rva, raw, raw_size))
    return base, out


def entries(data):
    """File offsets of every option-table entry named use_mfra_for that looks right: INT type, default, min -1, max 2."""
    base, sections = _sections(data)

    def address(offset):
        for rva, raw, size in sections:
            if raw <= offset < raw + size:
                return base + rva + (offset - raw)
        return None
    found = []
    for name in re.finditer(re.escape(NAME), data):
        where = address(name.start())
        if where is None:
            continue
        for pointer in re.finditer(re.escape(struct.pack('<Q', where)), data):
            at = pointer.start()
            if at + 48 > len(data):
                continue
            kind, default = struct.unpack_from('<iq', data, at + 20)
            low, high = struct.unpack_from('<dd', data, at + 32)
            if kind == 1 and default in (AUTO, PTS) and low == -1.0 and high == 2.0:
                found.append(at)
    return found


def patch(path):
    with open(path, 'rb') as handle:
        data = bytearray(handle.read())
    found = entries(bytes(data))
    if len(found) != 1:
        raise ValueError('use_mfra_for option found %d times; expected once' % len(found))
    at = found[0]
    if struct.unpack_from('<q', data, at + 24)[0] == PTS:
        return 'already'
    struct.pack_into('<q', data, at + 24, PTS)
    with open(path, 'wb') as handle:
        handle.write(data)
    return 'patched'


if __name__ == '__main__':
    print(patch(sys.argv[1]))
