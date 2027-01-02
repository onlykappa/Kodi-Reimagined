"""A team's glow as a finished picture (owner, 2026-12-05: "it flashes white sometimes", "better way to get that colour effect").

The old glow was one white texture tinted at draw time with `colordiffuse` read from a window property. For a frame (before the property was
written, or while it was rewritten) the tint was empty and the white texture drew plain white; and the 8-bit fade stretched over 700 units showed as
square steps. Here each colour gets its own picture: the colour is in the pixels (the fade is only in the alpha), so nothing can draw white unless the
team's colour is white, and the fade is dithered so it has no steps. The page draws the file only while the property holding its path is set.
Pure Python (struct and zlib), written once per colour beside the team crests."""
import os
import struct
import tempfile
import zlib

SIZE = 160
NAME = 'iosglow-%s.png'


def temp_dir():
    """Beside the team crests (sports_logos.folder): the same folder the image controls already read crests from, on the phone and in the rig
    (the rig drew nothing from Kodi's temp folder, so that folder is not used)."""
    try:
        import xbmcvfs
        root = xbmcvfs.translatePath('special://profile/')
        if os.path.isabs(root):      # a stub that hands the address back ("special://...") is not a folder: it made a folder named "special:" in the working directory
            return os.path.join(root, 'addon_data', 'service.kodi.ios.bootstrap', 'sports-logos')
    except Exception:
        pass
    return os.path.join(tempfile.gettempdir(), 'ios-sports-glow')


def _noise(x, y):
    n = (x * 374761393 + y * 668265263) & 0xFFFFFFFF
    n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((n ^ (n >> 16)) & 0xFFFF) / 65535.0 - .5


def make_png(argb, size=SIZE):
    """argb: 'AARRGGBB'. RGB is the team's colour everywhere; alpha is a soft round falloff scaled by AA, dithered by one level."""
    alpha, red, green, blue = (int(argb[i:i + 2], 16) for i in (0, 2, 4, 6))
    rows = bytearray()
    for y in range(size):
        rows.append(0)
        for x in range(size):
            d = min(1.0, (((x + .5) / size - .5) ** 2 + ((y + .5) / size - .5) ** 2) ** .5 * 2)
            fall = (1 - d) ** 1.6 * (1 + 1.4 * d) if d < 1 else 0.0      # smooth at the edge and at the middle (no ring, no hot spot)
            a = max(0, min(255, int(alpha * fall + .5 + _noise(x, y))))
            rows += bytes((red, green, blue, a))
    chunk = lambda tag, data: struct.pack('>I', len(data)) + tag + data + struct.pack('>I', zlib.crc32(tag + data) & 0xFFFFFFFF)
    return b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', size, size, 8, 6, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(bytes(rows), 9)) + chunk(b'IEND', b'')


def valid(argb):
    return isinstance(argb, str) and len(argb) == 8 and all(c in '0123456789abcdefABCDEF' for c in argb)


def path_for(argb, folder=None):
    """The picture file for this colour ('' if the colour is not 8 hex digits or the file cannot be written: then no glow is drawn, never a white one)."""
    if not valid(argb):
        return ''
    folder = folder or temp_dir()
    target = os.path.join(folder, NAME % argb.upper())
    try:
        if os.path.getsize(target) > 100:
            return target
    except OSError:
        pass
    try:
        os.makedirs(folder, exist_ok=True)
        tmp = target + '.tmp'
        with open(tmp, 'wb') as handle:
            handle.write(make_png(argb))
        os.replace(tmp, target)
        return target
    except Exception:
        return ''


def glow_props(props, folder=None):
    """{'away.glow': file, 'home.glow': file} from the away.tint / home.tint already in `props`; a side without a usable tint keeps its last file out (empty)."""
    return {side + '.glow': path_for(props.get(side + '.tint'), folder) for side in ('away', 'home')}
