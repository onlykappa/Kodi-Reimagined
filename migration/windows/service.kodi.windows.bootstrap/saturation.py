"""Windows saturation: Kodi on Windows has no saturation control (the phone's Kodi is patched with `SetVideoSaturation`), but its video renderer (DirectX and OpenGL)
can apply a 3D colour look-up table (Settings > Display > Colour management, `videoscreen.cmsenabled` / `cmsmode` 0 / `cms3dlut`). So the saturation is written as a small
madVR-format .3dlut file for the wanted level and that file is switched on; 0 switches colour management off again. Both settings are read by the renderer per frame, so a change
shows within a moment, with no restart.

Level scale: the same -50..+50 as the phone's picture page (picture.SATURATION). Factor = 1 + level / 50 (-50 is black and white, 0 unchanged, +50 twice as colourful).
"""
import json
import os
import struct

SIZE_BITS = 5                       # 32 x 32 x 32 entries (196 KB), a size Kodi's loader accepts (any equal power of two)
LOW, HIGH = -50, 50
FOLDER = 'saturation'


def clamp(level):
    try:
        level = int(round(float(level)))
    except (TypeError, ValueError):
        return 0
    return max(LOW, min(HIGH, level))


def factor(level):
    return 1.0 + clamp(level) / 50.0


def lut_bytes(level, bits=SIZE_BITS):
    """A madVR .3dlut (header 96 bytes, then for every input red, green, blue a triple of 16-bit values stored blue, green, red) that scales colour around grey."""
    size = 1 << bits
    k = factor(level)
    header = struct.pack('<4sI32sQ3IIIIIIIIII', b'3DLT', 1, b'Kodi Reimagined saturation'.ljust(32, b'\0'), 1, bits, bits, bits, 0, 16, 0,
                         96, 0, 96, 0, size ** 3 * 6, size ** 3 * 6)
    top = float(size - 1)
    body = bytearray()
    for r in range(size):
        rv = r / top
        for g in range(size):
            gv = g / top
            for b in range(size):
                bv = b / top
                grey = 0.2126 * rv + 0.7152 * gv + 0.0722 * bv
                out = []
                for value in (bv, gv, rv):       # stored blue, green, red
                    mixed = grey + (value - grey) * k
                    out.append(int(round(max(0.0, min(1.0, mixed)) * 65535)))
                body += struct.pack('<3H', *out)
    return header + bytes(body)


def lut_path(profile, level):
    return os.path.join(profile, 'addon_data', 'service.kodi.windows.bootstrap', FOLDER, 'saturation_%+d.3dlut' % clamp(level))


def ensure_lut(profile, level):
    path = lut_path(profile, level)
    if not os.path.isfile(path) or os.path.getsize(path) != 96 + (1 << SIZE_BITS) ** 3 * 6:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = path + '.tmp'
        with open(tmp, 'wb') as handle:
            handle.write(lut_bytes(level))
        os.replace(tmp, path)
    return path


def settings_for(level, path):
    """[(setting id, value)] to send: level 0 turns the colour management off (a plain picture), any other level turns it on first (Kodi refuses the other two while it is off), then selects its file."""
    if clamp(level) == 0:
        return [('videoscreen.cmsenabled', False)]
    return [('videoscreen.cmsenabled', True), ('videoscreen.cmsmode', 0), ('videoscreen.cms3dlut', path)]


def apply(level, profile, rpc):
    """rpc(method, params) -> result. Returns the settings that were sent, or [] when Kodi refused one."""
    path = ensure_lut(profile, level) if clamp(level) else ''
    sent = []
    for key, value in settings_for(level, path):
        result = rpc('Settings.SetSettingValue', {'setting': key, 'value': value})
        if result is None:
            return []
        sent.append((key, value))
    return sent


def run(argv):
    """`RunScript(service.kodi.windows.bootstrap,saturation,LEVEL)` (the shared picture page sends this on Windows instead of the phone's SetVideoSaturation)."""
    import xbmc
    import xbmcvfs

    def rpc(method, params):
        reply = json.loads(xbmc.executeJSONRPC(json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params})))
        if 'error' in reply:
            xbmc.log('Kodi Windows saturation: %s refused: %s' % (params.get('setting'), reply['error'].get('message')), xbmc.LOGWARNING)
            return None
        return reply.get('result', True)
    if argv and argv[0] == 'step':
        # Kodi's own Video settings window: the - and + buttons send `step,5` / `step,-5` (the level is read back from the saved file name)
        import re
        current = rpc('Settings.GetSettingValue', {'setting': 'videoscreen.cms3dlut'})
        found = re.search(r'saturation_([+-]\d+)\.3dlut', str((current or {}).get('value', '')) if isinstance(current, dict) else '')
        level = clamp((int(found.group(1)) if found else 0) + int(argv[1]))
    else:
        level = clamp(argv[0] if argv else 0)
    sent = apply(level, xbmcvfs.translatePath('special://profile/'), rpc)
    xbmc.executebuiltin('SetProperty(WinSaturation,%+d,Home)' % level)
    xbmc.log('Kodi Windows saturation: level %+d, %s' % (level, 'applied' if sent else 'not applied'), xbmc.LOGINFO)
