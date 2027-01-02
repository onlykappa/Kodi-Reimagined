"""Download and apply keeps only SubRip (.srt) and WebVTT (.vtt) files (owner, 2026-12-05): an Apple TV reads those, and a file that
is anything else is turned into SubRip here or skipped. ASS/SSA (anime releases) become SubRip text; picture subtitles and
frame-numbered .sub files cannot, so the next release is tried."""
import re

KEEP = ('.srt', '.vtt')
CONVERT = ('.ass', '.ssa')


def text_of(data):
    if data[:3] == b'\xef\xbb\xbf':
        return data[3:].decode('utf-8', 'replace')
    if data[:2] in (b'\xff\xfe', b'\xfe\xff'):
        return data.decode('utf-16', 'replace')
    try:
        return data.decode('utf-8')
    except UnicodeDecodeError:
        return data.decode('cp1252', 'replace')


def _seconds(stamp):
    m = re.fullmatch(r'\s*(\d+):(\d{1,2}):(\d{1,2})[.,](\d{1,3})\s*', stamp or '')
    if not m:
        return None
    h, mi, s, frac = int(m[1]), int(m[2]), int(m[3]), m[4].ljust(3, '0')[:3] if len(m[4]) == 3 else str(int(m[4]) * (10 ** (3 - len(m[4])))).rjust(3, '0')
    return h * 3600 + mi * 60 + s + int(frac) / 1000.0


def _stamp(t):
    ms = int(round(max(t, 0) * 1000))
    return '%02d:%02d:%02d,%03d' % (ms // 3600000, ms // 60000 % 60, ms // 1000 % 60, ms % 1000)


def ass_to_srt(data):
    """SubRip bytes for an ASS/SSA file, or None when it holds no dialogue. Override tags and drawings are dropped; \\N is a line break;
    a line repeated on stacked layers (outline, fill) is kept once."""
    fields, cues = None, []
    for raw in text_of(data).splitlines():
        line = raw.strip()
        if line.lower().startswith('format:') and fields is None and 'text' in line.lower() and 'start' in line.lower():
            fields = [f.strip().lower() for f in line.split(':', 1)[1].split(',')]
            continue
        if not line.lower().startswith('dialogue:') or not fields:
            continue
        parts = line.split(':', 1)[1].lstrip().split(',', len(fields) - 1)
        if len(parts) < len(fields):
            continue
        row = dict(zip(fields, parts))
        start, end = _seconds(row.get('start')), _seconds(row.get('end'))
        text = row.get('text', '')
        if start is None or end is None or end <= start or re.search(r'\\p[1-9]', text):
            continue
        text = re.sub(r'\{[^}]*\}', '', text).replace('\\N', '\n').replace('\\n', '\n').replace('\\h', ' ').strip()
        if text:
            cues.append((start, end, text))
    cues.sort(key=lambda c: (c[0], c[1]))
    kept = []
    for start, end, text in cues:
        if any(t == text and start < e + 0.05 and end > s - 0.05 for s, e, t in kept[-12:]):
            continue
        kept.append((start, end, text))
    if not kept:
        return None
    return ''.join('%d\n%s --> %s\n%s\n\n' % (i, _stamp(s), _stamp(e), t) for i, (s, e, t) in enumerate(kept, 1)).encode('utf-8')


def usable(name, data):
    """(name, bytes) of a SubRip or WebVTT file, converting ASS/SSA; None for anything else (the caller tries the next release)."""
    if not name or not data:
        return None
    lower = name.lower()
    if lower.endswith(KEEP):
        return name, data
    if lower.endswith(CONVERT):
        converted = ass_to_srt(data)
        return (name.rsplit('.', 1)[0] + '.srt', converted) if converted else None
    return None
