"""Windows only: cap the nap Kodi takes in a frame while Python is asking it things.

Kodi 21.3 xbmc/application/Application.cpp (FrameMove): when a script call waits, the main thread sleeps max(2, min(m_ProcessedExternalCalls >> 2, 80)) ms in that frame (10 at most while a
video plays). The count goes up with every getCondVisibility and every control call and only goes back to 0 after 5 frames in a row with none waiting, which our services never leave, so it
sits at the full 80 ms: the show page swiped at 11 to 14 frames a second, Home at 20, with the processor and the graphics chip idle (PC 2026-12-26). This lowers the 80 to CAP.

patch(path) returns 'patched', 'already' or raises ValueError when the code is not found exactly once (a different Kodi build must be looked at by a person, not guessed)."""
import re
import sys

CAP = 2
# je +6 ; mov r13d, <cap> ; mov ecx, [rdi+32Ch] ; shr ecx, 2
BEFORE, AFTER = bytes.fromhex('740641bd'), bytes.fromhex('0000008b8f2c030000c1e902')


def patch(path, cap=CAP):
    with open(path, 'rb') as handle:
        data = bytearray(handle.read())
    found = [m for m in re.finditer(re.escape(BEFORE) + b'(.)' + re.escape(AFTER), bytes(data), re.DOTALL) if m.group(1)[0] in (80, cap)]
    if len(found) != 1:
        raise ValueError('The frame nap is not where it was in Kodi 21.3 (%d matches)' % len(found))
    at = found[0].start(1)
    if data[at] == cap:
        return 'already'
    data[at] = cap
    with open(path, 'wb') as handle:
        handle.write(data)
    return 'patched'


if __name__ == '__main__':
    print(patch(sys.argv[1]))
