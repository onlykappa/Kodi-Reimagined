"""The subtitle a person sees in Kodi, for the TV (Sir, 2026-12-30: "streams have subtitle options for english and other languages, just no duplicates and
subtitles gotta match up properly"). Off stays off, a chosen track goes out as that very track, and when it cannot, nothing goes in its place.

Measured in Kodi 21.3 with a made-up film: a file that comes with the film (beside it, or ListItem.setSubtitles) is number 0 and moves the film's own tracks
up; a file added while it plays comes last. Both are named "... (External)". The framework counts only the tracks inside the film, so the files are taken off."""
import os
import re

import subtitle_match

MARK = '(External)'
TEXT = ('.srt', '.vtt', '.ass', '.ssa')
PICTURES = ('.sup', '.idx')
COUNTRY = re.compile(r'(?:pt-(?:br|pt)|zh-(?:tw|hk|cn|sg|hant|hans))$')
LIMIT = 8 * 1024 * 1024
# What a file that is not UTF-8 is written in, by its language. Kodi finds this out by itself; the framework takes everything for Western European.
CODEC = {'ar': 'cp1256', 'fa': 'cp1256', 'ja': 'cp932', 'ko': 'cp949', 'zh': 'gb18030', 'ru': 'cp1251', 'uk': 'cp1251', 'bg': 'cp1251', 'sr': 'cp1251',
         'el': 'cp1253', 'tr': 'cp1254', 'he': 'cp1255', 'pl': 'cp1250', 'cs': 'cp1250', 'sk': 'cp1250', 'hu': 'cp1250', 'ro': 'cp1250', 'hr': 'cp1250',
         'sl': 'cp1250', 'th': 'cp874', 'vi': 'cp1258', 'et': 'cp1257', 'lv': 'cp1257', 'lt': 'cp1257'}


def outside(stream):
    """True for a file Kodi was handed; False for a track inside the film."""
    return str((stream or {}).get('name') or '').rstrip().endswith(MARK)


def chosen(props):
    """{'kind': 'off' | 'own' | 'download', 'track', 'stem', 'language', 'why'} from Player.GetProperties (subtitleenabled, currentsubtitle, subtitles).
    'track' is the number inside the film. Whatever Kodi does not say clearly is off: nothing shows by itself."""
    off = {'kind': 'off', 'track': -1, 'stem': '', 'language': '', 'why': ''}
    if not isinstance(props, dict) or 'subtitleenabled' not in props:
        return dict(off, why='unknown')
    if not props['subtitleenabled']:
        return off
    now, every = props.get('currentsubtitle') or {}, props.get('subtitles') or []
    index, language = now.get('index'), str(now.get('language') or '')[:15]
    if outside(now):
        return dict(off, kind='download', stem=now['name'].rstrip()[:-len(MARK)].strip(), language=language)
    if not isinstance(index, int) or isinstance(index, bool) or not any(s.get('index') == index for s in every):
        return dict(off, why='unknown')
    return dict(off, kind='own', track=index - sum(1 for s in every if outside(s) and s.get('index', 0) < index), language=language)


def _words(text):
    return re.findall(r'[^\W_]+', str(text or '').lower())


def find(stem, language, files, video=''):
    """The one file behind Kodi's '<stem> (External)', or None. Kodi leaves out the language, the ending and the film's own name; two files that fit equally
    well are a guess, and a guess is not sent."""
    want, lang, film = _words(stem), subtitle_match.base(language), _words(os.path.splitext(os.path.basename(video or ''))[0])
    code, fits = subtitle_match.language(language), []
    for path, when in files:
        name = os.path.splitext(os.path.basename(path))[0]
        have = _words(name)
        beside = bool(film) and have[:len(film)] == film
        if not want and not beside:
            continue
        if want and not any(have[n:n + len(want)] == want for n in range(len(have) - len(want) + 1)):
            continue
        spare = have[len(film):] if beside else have
        tail = spare[-3:]
        pair = next(('-'.join(two) for two in zip(tail, tail[1:]) if COUNTRY.match('-'.join(two))), '')      # 'pt', 'br' are one language in two words
        tags = [pair] if pair else tail
        said = {subtitle_match.base(word) for word in tags} - {''}
        if lang and said and lang not in said or subtitle_match.other_country({'language': pair}, language):
            continue
        near = code != lang and code not in {subtitle_match.language(word) for word in tags}      # Portuguese, the country not said
        fits.append((len(spare) - len(want) - (2 if pair else bool(said)), not (lang and lang in said), near, path, when))
    if not fits:
        return None
    best = min(fit[:3] for fit in fits)
    fits = [fit for fit in fits if fit[:3] == best]
    if len({os.path.basename(fit[3]).lower() for fit in fits}) > 1:
        return None
    return max(fits, key=lambda fit: fit[4])[3]


def text_of(data, language=''):
    if data[:3] != b'\xef\xbb\xbf' and data[:2] not in (b'\xff\xfe', b'\xfe\xff'):
        for codec in ('utf-8', CODEC.get(subtitle_match.base(language), '')):
            try:
                return data.decode(codec)
            except (UnicodeDecodeError, LookupError):
                continue
    import subtitle_format
    return subtitle_format.text_of(data)


def for_tv(name, data, language='', delay=0.0):
    """(ending, bytes) every TV way can read: UTF-8 SubRip or WebVTT, moved by the shift set in Kodi (more is later). None: it holds no lines."""
    import speech_check
    import subtitle_format
    made = subtitle_format.usable(os.path.basename(name), text_of(data, language).encode('utf-8'))
    if not made or not subtitle_match.cue_times(made[1], made[0]):
        return None
    out = made[1] if abs(delay) < 0.05 else speech_check.shift_file(made[1], made[0], delay)
    return os.path.splitext(made[0])[1].lower(), out


def delay_of(label):
    """Kodi's Player.SubtitleDelay ('-0.300 s') in seconds."""
    found = re.match(r'\s*([-+\u2212]?\d+(?:[.,]\d+)?)', str(label or ''))
    return float(found.group(1).replace('\u2212', '-').replace(',', '.')) if found else 0.0


def hand_over(choice, files, video, folder, delay=0.0):
    """(ordinal, file, why) for kodi_airplay_subtitles: a track inside the film by its number, a file as a copy in `folder`, else (-1, '', why)."""
    if choice['kind'] == 'off':
        return -1, '', choice['why']
    if choice['kind'] == 'own':
        return choice['track'], '', ''
    path = find(choice['stem'], choice['language'], files, video)
    if not path:
        return -1, '', 'no_file'
    if path.lower().endswith(PICTURES):
        return -2, path, ''
    try:
        if os.path.getsize(path) > LIMIT:
            return -1, '', 'format'
        with open(path, 'rb') as f:
            made = for_tv(path, f.read(), choice['language'], delay)
        if not made:
            return -1, '', 'format'
        os.makedirs(folder, exist_ok=True)
        out = os.path.join(folder, 'subtitle' + made[0])
        with open(out, 'wb') as f:
            f.write(made[1])
        return -2, out, ''
    except OSError:
        return -1, '', 'no_file'
