"""The glow behind the get-it and quality pages (owner, build 1098: "the background isn't a glow colour matching the hero photo, it's just an enlarged image of it").

Kodi cannot blur or sample a picture, so the colour is worked out here: the poster is read (a saved file, or a small download) and only each 8x8 block's average (the DC term of a
baseline JPEG) is decoded, which is enough for a colour and needs no picture library. The most vivid colour becomes a finished glow picture (sports_glow_file: the colour is in
the pixels, so it can never draw white). Anything unexpected (a progressive or non-JPEG picture, no network): no glow, a plain black page, never a wrong one.
Pure Python, read-only apart from the small glow files."""
import colorsys
import os
import re
import threading

ALPHA = 'D8'
MAX_BYTES = 600000
NEUTRAL = '4A6585'      # a soft slate blue: the glow for a picture that cannot be read (a progressive JPEG), never plain black
_memory = {}
_running = set()
_lock = threading.Lock()


class _Stop(Exception):
    pass


def _tables(data):
    """-> (quant, huffman, frame, restart interval, start of the picture data); raises _Stop when this is not a baseline JPEG."""
    if data[:2] != b'\xff\xd8':
        raise _Stop
    quant, huff, frame, restart, pos = {}, {}, None, 0, 2
    while pos + 4 <= len(data):
        if data[pos] != 0xFF:
            pos += 1
            continue
        marker = data[pos + 1]
        if marker == 0xFF:
            pos += 1
            continue
        if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:
            pos += 2
            continue
        size = (data[pos + 2] << 8) | data[pos + 3]
        body = data[pos + 4:pos + 2 + size]
        if marker == 0xDB:
            i = 0
            while i < len(body):
                precision, ident = body[i] >> 4, body[i] & 15
                quant[ident] = ((body[i + 1] << 8) | body[i + 2]) if precision else body[i + 1]
                i += 1 + (128 if precision else 64)
        elif marker == 0xC4:
            i = 0
            while i + 17 <= len(body):
                kind, ident = body[i] >> 4, body[i] & 15
                counts = list(body[i + 1:i + 17])
                total = sum(counts)
                symbols = body[i + 17:i + 17 + total]
                table, code, index = {}, 0, 0
                for length in range(1, 17):
                    for _ in range(counts[length - 1]):
                        table[(length, code)] = symbols[index]
                        code += 1
                        index += 1
                    code <<= 1
                huff[(kind, ident)] = table
                i += 17 + total
        elif marker in (0xC0, 0xC1):
            count = body[5]
            frame = {'w': (body[3] << 8) | body[4], 'h': (body[1] << 8) | body[2],
                     'c': [{'id': body[6 + 3 * k], 'h': body[7 + 3 * k] >> 4, 'v': body[7 + 3 * k] & 15, 'q': body[8 + 3 * k]} for k in range(count)]}
        elif marker in (0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
            raise _Stop      # progressive, lossless, arithmetic: not read
        elif marker == 0xDD:
            restart = (body[0] << 8) | body[1]
        elif marker == 0xDA:
            if frame is None:
                raise _Stop
            for k in range(body[0]):
                for comp in frame['c']:
                    if comp['id'] == body[1 + 2 * k]:
                        comp['dc'], comp['ac'] = body[2 + 2 * k] >> 4, body[2 + 2 * k] & 15
            return quant, huff, frame, restart, pos + 2 + size
        pos += 2 + size
    raise _Stop


def block_colors(data, limit=4000):
    """-> a list of (r, g, b) averages, one per MCU, from the DC terms only. Raises _Stop when the file is not a baseline JPEG."""
    quant, huff, frame, restart, pos = _tables(data)
    comps = frame['c']
    if not comps or any('dc' not in c for c in comps):
        raise _Stop
    hmax, vmax = max(c['h'] for c in comps), max(c['v'] for c in comps)
    mcus_x, mcus_y = -(-frame['w'] // (8 * hmax)), -(-frame['h'] // (8 * vmax))
    if mcus_x * mcus_y > limit:
        raise _Stop      # a picture this large is not worth reading here
    state = {'pos': pos, 'bits': 0, 'n': 0}

    def bit():
        if state['n'] == 0:
            if state['pos'] >= len(data):
                raise _Stop
            byte = data[state['pos']]
            state['pos'] += 1
            if byte == 0xFF:
                if state['pos'] < len(data) and data[state['pos']] == 0:
                    state['pos'] += 1
                else:
                    raise _Stop      # a marker inside the data (restart markers are handled between MCUs)
            state['bits'], state['n'] = byte, 8
        state['n'] -= 1
        return (state['bits'] >> state['n']) & 1

    def read(n):
        value = 0
        for _ in range(n):
            value = (value << 1) | bit()
        return value

    def symbol(table):
        code = 0
        for length in range(1, 17):
            code = (code << 1) | bit()
            found = table.get((length, code))
            if found is not None:
                return found
        raise _Stop

    previous = [0] * len(comps)
    out = []
    for index in range(mcus_x * mcus_y):
        if restart and index and index % restart == 0:
            at = state['pos']
            while at + 1 < len(data) and not (data[at] == 0xFF and 0xD0 <= data[at + 1] <= 0xD7):
                at += 1
            state['pos'], state['n'] = at + 2, 0
            previous = [0] * len(comps)
        levels = []
        for number, comp in enumerate(comps):
            dc_table, ac_table = huff.get((0, comp['dc'])), huff.get((1, comp['ac']))
            if dc_table is None or ac_table is None:
                raise _Stop
            total = 0.0
            for _ in range(comp['h'] * comp['v']):
                size = symbol(dc_table)
                diff = 0
                if size:
                    diff = read(size)
                    if diff < (1 << (size - 1)):
                        diff -= (1 << size) - 1
                previous[number] += diff
                total += previous[number] * quant.get(comp['q'], 8) / 8.0 + 128
                at = 1
                while at <= 63:
                    rs = symbol(ac_table)
                    run, bits = rs >> 4, rs & 15
                    if bits == 0:
                        if run == 15:
                            at += 16
                            continue
                        break
                    at += run + 1
                    read(bits)
            levels.append(total / (comp['h'] * comp['v']))
        y = levels[0]
        cb, cr = (levels[1], levels[2]) if len(levels) >= 3 else (128, 128)
        out.append(tuple(max(0, min(255, int(v))) for v in (y + 1.402 * (cr - 128), y - .344136 * (cb - 128) - .714136 * (cr - 128), y + 1.772 * (cb - 128))))
    return out


def vivid(pixels):
    """'RRGGBB': the most colourful hue of the picture (weighted by how saturated and bright each block is), lifted to a glow-worthy brightness; a grey picture gives a soft grey."""
    bins = [[0.0, 0.0, 0.0, 0.0] for _ in range(12)]
    grey = [0.0, 0.0, 0.0, 0.0]
    for r, g, b in pixels:
        h, s, v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
        weight = (s ** 1.5) * (v ** .8) if v > .12 else 0.0
        slot = bins[int(h * 12) % 12]
        for target, w in ((slot, weight), (grey, .05 + v)):
            target[0] += w
            target[1] += r * w
            target[2] += g * w
            target[3] += b * w
    best = max(bins, key=lambda slot: slot[0])
    if best[0] < max(1.0, len(pixels) * .02):      # almost no colour in the picture
        if grey[0] <= 0:
            return ''
        r, g, b = (grey[i] / grey[0] for i in (1, 2, 3))
        scale = 150 / max(r, g, b, 1)
        return '%02X%02X%02X' % tuple(min(255, int(c * scale)) for c in (r, g, b))
    r, g, b = (best[i] / best[0] / 255 for i in (1, 2, 3))
    h, s, v = colorsys.rgb_to_hsv(r, g, b)
    r, g, b = colorsys.hsv_to_rgb(h, max(.55, min(1.0, s * 1.15)), max(.62, min(.95, v * 1.25)))
    return '%02X%02X%02X' % (int(r * 255), int(g * 255), int(b * 255))


def color_of(data):
    """'RRGGBB' from picture bytes, or '' (not a baseline JPEG, or nothing usable)."""
    try:
        return vivid(block_colors(data))
    except Exception:
        return ''


def small(url):
    """A TMDb picture is asked for in its small size: the colour does not need more."""
    return re.sub(r'/(?:w\d+|original|h\d+)/', '/w185/', url, count=1) if 'image.tmdb.org' in url else url


def read_picture(url, opener=None):
    if not url:
        return b''
    if url.startswith(('http://', 'https://')):
        if opener is not None:
            return opener(small(url))[:MAX_BYTES]
        import urllib.request
        request = urllib.request.Request(small(url), headers={'User-Agent': 'Kodi'})
        with urllib.request.urlopen(request, timeout=5) as answer:
            return answer.read(MAX_BYTES)
    path = url
    try:
        import xbmcvfs
        path = xbmcvfs.translatePath(url) if url.startswith('special://') else url
    except Exception:
        pass
    with open(path, 'rb') as handle:
        return handle.read(MAX_BYTES)


def cached_path(url, folder=None):
    """The glow file for this picture when its colour is already known (no network, no decoding), else ''."""
    colour = _memory.get(url)
    if not colour:
        return ''
    import sports_glow_file
    return sports_glow_file.path_for(ALPHA + colour, folder)


def warm(url, on_ready=None, folder=None, opener=None, wait=False):
    """Work the glow out in the background (once per picture); `on_ready(path)` is called when there is one. Returns at once (`wait` joins the thread: tests)."""
    if not url:
        return
    path = cached_path(url, folder)
    if path:
        if on_ready:
            on_ready(path)
        return
    with _lock:
        if url in _running:
            return
        _running.add(url)

    def work():
        try:
            picture = read_picture(url, opener)
            colour = color_of(picture) or (NEUTRAL if picture else '')
            if colour:
                _memory[url] = colour
                found = cached_path(url, folder)
                if found and on_ready:
                    on_ready(found)
        except Exception:
            pass
        finally:
            with _lock:
                _running.discard(url)
    thread = threading.Thread(target=work, daemon=True)
    thread.start()
    if wait:
        thread.join()
