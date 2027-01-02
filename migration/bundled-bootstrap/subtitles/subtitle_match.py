"""Conservative subtitle matching, independent of Kodi and of the menu layout.

Cues are seconds on the video's clock. Embedded picture tracks with no cue metadata stay unchecked;
this module never claims to recognise speech from a stream's language tag. Callers may supply measured
speech intervals (or an offset with its confidence) when available. No network/media scanning runs here.
"""
import bisect
import json
import re
import os
import threading
import zlib
from reimagined_words import t

# code: English name, then every other way a file, Kodi or a service writes it.
_TABLE = """en English eng;es Spanish spa castilian;fr French fre fra;de German ger deu;it Italian ita;pt Portuguese por;ja Japanese jpn jp;ko Korean kor;zh Chinese chi zho;
nl Dutch dut nld flemish;ru Russian rus;ar Arabic ara;sv Swedish swe;da Danish dan;no Norwegian nor nob nno nb nn;fi Finnish fin;pl Polish pol;tr Turkish tur;
el Greek gre ell;he Hebrew heb iw;hi Hindi hin;cs Czech cze ces;hu Hungarian hun;ro Romanian rum ron moldavian;uk Ukrainian ukr;vi Vietnamese vie;th Thai tha;
id Indonesian ind;ms Malay may msa;fa Persian per fas farsi;hr Croatian hrv scr;sr Serbian srp scc;sk Slovak slo slk;sl Slovenian slv;bg Bulgarian bul;lt Lithuanian lit;
lv Latvian lav;et Estonian est;ca Catalan cat;eu Basque baq eus;gl Galician glg;is Icelandic ice isl;mk Macedonian mac mkd;sq Albanian alb sqi;bs Bosnian bos;
bn Bengali ben bangla;ta Tamil tam;te Telugu tel;ml Malayalam mal;mr Marathi mar;kn Kannada kan;gu Gujarati guj;pa Punjabi pan;ur Urdu urd;ka Georgian geo kat;
hy Armenian arm hye;az Azerbaijani aze;kk Kazakh kaz;uz Uzbek uzb;mn Mongolian mon;my Burmese bur mya;ne Nepali nep;si Sinhala sin sinhalese;km Khmer khm;lo Lao lao;
tl Tagalog tgl fil filipino;af Afrikaans afr;sw Swahili swa;ga Irish gle;cy Welsh wel cym;be Belarusian bel;eo Esperanto epo;la Latin lat;ku Kurdish kur;mt Maltese mlt"""
NAMES, LANGUAGES = {}, {}
for _row in _TABLE.replace('\n', '').split(';'):
    _code, _name, *_other = _row.split()
    NAMES[_code] = _name
    LANGUAGES.update({word.lower(): _code for word in [_name] + _other})
# A country that makes it another subtitle: Brazil ('pb' is Kodi's own code for it) and the traditional Chinese of Taiwan and Hong Kong.
REGIONS = (('pb', re.compile(r'(?i)^(?:pob|pb|pt[ _-]br|br[ _-]pt|(?:portuguese|por)\W+(?:brazil(?:ian)?|br)\b.*|brazill?ian.*)$')),
           ('zt', re.compile(r'(?i)^(?:zht|zt|zh[ _-](?:hant|tw|hk).*|(?:chinese|chi|zho)\W+(?:traditional|tw|hk|hant|taiwan).*)$')))
BASE = {'pb': 'pt', 'zt': 'zh'}
TEXT_EXT = ('.srt', '.vtt', '.ass', '.ssa', '.sub')
STAMP = r'(?:\d{1,3}:)?\d{2}:\d{2}[,.]\d{1,3}'
RANGE = re.compile(r'(' + STAMP + r')\s*-->\s*(' + STAMP + r')')
EPISODE = re.compile(r'(?i)(?:\bs(\d{1,2})[ ._-]*e(\d{1,3})\b|\b(\d{1,2})x(\d{1,3})\b)')
ABSOLUTE = re.compile(r'(?i)(?:\bepisode[ ._-]*(\d{1,4})\b|[ ._-]+-[ ._-]+(\d{1,4})(?=[ ._\[]|$))')


class Mismatch(ValueError):
    """A subtitle was read successfully but clearly belongs to something else."""


def language(value):
    """'uk' for 'ukr', 'Ukrainian', 'uk-UA'; 'pb' for Brazilian Portuguese; '' for no language or one nobody knows."""
    text = str(value or '').strip()
    for code, written in REGIONS:
        if written.match(text):
            return code
    word = re.split(r'[-_/;,(\s]', text.lower(), maxsplit=1)[0]
    return LANGUAGES.get(word, word if len(word) == 2 and word.isalpha() and word != 'un' else '')


def base(value):
    """The language without the country: 'pt' for Brazilian too. For what is spoken, and for whether something readable is there."""
    code = language(value)
    return BASE.get(code, code)


# The other side of REGIONS, when a file or a service says so. 'por' and 'chi' alone say nothing about the country.
PLAIN = {'pb': re.compile(r'(?i)^(?:pt[ _-]pt|(?:european|iberian) portuguese|(?:portuguese|por)\W+(?:portugal|european|iberian|pt)\b.*)'),
         'zt': re.compile(r'(?i)^(?:zh[ _-](?:cn|hans|sg).*|chs|simplified chinese|(?:chinese|chi|zho)\W+(?:simplified|cn|hans|mainland).*)')}


def other_country(track, wanted):
    """True when Brazilian (or Taiwanese) is wanted and the track says it is the other one."""
    want = language(wanted)
    texts = [str(track.get(what) or '').strip() for what in ('language', 'name')]
    return want in PLAIN and not any(language(text) == want for text in texts) and any(PLAIN[want].match(text) for text in texts)


CUT = re.compile(r"(?i)\b(extended|theatrical|director'?s|unrated|uncut|final[ ._-]?cut|ultimate|special[ ._-]?edition|alternate|assembly|redux)\b")


def _cuts(filename):
    return {re.sub(r"[^a-z]", '', m.lower()) for m in CUT.findall(str(filename or '').replace('_', ' '))}


def cut(filename):
    """The cut a release name speaks of ('extended'), '' for the usual one or when it says nothing."""
    return ' '.join(sorted(_cuts(filename) - {'theatrical'}))


def _years(*texts):
    return {int(y) for text in texts for y in re.findall(r'(?<!\d)((?:19|20)\d\d)(?!\d|p\b|\s*x\s*\d)', str(text or ''))}


def _another_film(names, video):
    """True when every name that gives a year gives one that is not this film's. A year off is common; '2001' may be in the title."""
    ours = _years(video.get('filename'), video.get('title'), video.get('year'))
    theirs = [_years(name) for name in names if _years(name)]
    return bool(ours and theirs) and not any(abs(a - b) <= 1 for years in theirs for a in years for b in ours)


def _another_cut(names, video):
    """'known' when both sides name a cut and it is not the same, 'maybe' when only the subtitle names one."""
    ours, theirs = _cuts(video.get('filename')), [_cuts(name) for name in names if _cuts(name)]
    if not theirs or ours in theirs:
        return ''
    return 'known' if ours else 'maybe' if all(cuts - {'theatrical'} for cuts in theirs) else ''


SOURCE = {'bluray': 'disc', 'bdrip': 'disc', 'brrip': 'disc', 'bdremux': 'disc', 'remux': 'disc', 'web': 'web', 'webrip': 'web', 'webdl': 'web', 'hdtv': 'tv', 'dvdrip': 'dvd', 'dvd': 'dvd'}


def _release(name):
    """(all words, group, source) of a release name."""
    name = re.sub(r'(?i)\.(srt|vtt|ass|ssa|sub|idx|zip|mkv|mp4|m4v|avi|mov|ts|webm)$', '', str(name or '').strip())
    words = re.findall(r'[^\W_]+', name.lower())
    group = re.search(r'-\s*([A-Za-z0-9]{2,})(?:\[[^\]]*\])?$', name)
    return words, group.group(1).lower() if group else '', next((SOURCE[w] for w in words if w in SOURCE), '')


def _title(name):
    """The words in front of the year, the episode, the size or the source; None when nothing marks the end of the title."""
    name = str(name or '').replace('_', ' ')
    end = re.search(r'(?i)(?<=[ .([-])(?:(?:19|20)\d\d(?!\d)|s\d{1,2}[ .-]?e\d|\d{3,4}p\b|(?:%s)\b)' % '|'.join(SOURCE), name)
    return re.findall(r'[^\W_]+', name[:end.start()].lower()) if end else None


def same_release(names, filename):
    """True when a subtitle was made for the very release that plays: the same name, or the same title, group and kind of source."""
    words, group, source = _release(filename)
    if len(words) < 3:
        return False
    for name in names:
        theirs = _release(name)
        if theirs[0] == words or group and source and theirs[1:] == (group, source) and _title(name) and _title(name) == _title(filename):
            return True
    return False


def _pal(fps):
    """True for 25 pictures a second (PAL), False for the film and US speeds, which run on one clock; None when not known."""
    try:
        fps = float(fps or 0)
    except (TypeError, ValueError):
        return None
    return None if fps < 1 else 24.5 < fps < 25.5 or 49 < fps < 51


def _seconds(value):
    parts = str(value).replace(',', '.').split(':')
    return sum(float(p) * 60 ** n for n, p in enumerate(reversed(parts)))


def _in_pictures(data):
    """True for a file that counts pictures and does not say how many a second there are."""
    text = data.decode('latin-1') if isinstance(data, bytes) else str(data or '')
    first = re.match(r'\s*\{(\d+)\}\{\d+\}([^\r\n]*)', text)
    return bool(first) and not (first[1] in '01' and re.fullmatch(r'\s*\d+(?:\.\d+)?\s*', first[2]))


def cue_times(data, filename='', fps=None):
    """Read SRT, VTT, ASS/SSA, MicroDVD text .sub, or VobSub .idx cue times. No subtitle text is retained."""
    if isinstance(data, bytes):
        data = data.decode('utf-16' if data.startswith((b'\xff\xfe', b'\xfe\xff')) else 'utf-8-sig', 'replace')
    text = str(data or '')
    cues = [(_seconds(m[1]), _seconds(m[2])) for m in RANGE.finditer(text)]
    if not cues:
        for line in text.splitlines():
            line = line.strip()
            if line.lower().startswith('dialogue:'):
                fields = line.split(',', 3)
                try:
                    cues.append((_seconds(fields[1]), _seconds(fields[2])))
                except (IndexError, ValueError):
                    continue
        if not cues:
            frame_rows = re.findall(r'(?m)^\{(\d+)\}\{(\d+)\}([^\r\n]*)', text)
            fps = float(fps or 25)
            if frame_rows and frame_rows[0][:2] in (('1', '1'), ('0', '0')):
                try:
                    fps = float(frame_rows.pop(0)[2])
                except ValueError:
                    pass
            if not 1 <= fps <= 240:
                fps = 25.0
            cues = [(int(a) / fps, int(b) / fps) for a, b, _ in frame_rows]
        if not cues and str(filename).lower().endswith('.idx'):
            for h, m, s, ms in re.findall(r'(?i)timestamp:\s*(\d+):(\d+):(\d+):(\d+)', text):
                start = int(h) * 3600 + int(m) * 60 + int(s) + int(ms) / 1000.0
                cues.append((start, start + .1))  # IDX gives starts, not the bitmap's display duration.
    return sorted((a, b) for a, b in cues if b > a)


def _intervals(values):
    out = []
    for cue in values or []:
        try:
            a, b = (cue['start'], cue['end']) if isinstance(cue, dict) else cue[:2]
            a, b = float(a), float(b)
            if b > a:
                out.append((a, b))
        except (KeyError, IndexError, TypeError, ValueError):
            continue
    return sorted(out)


OUT_OF_SYNC = 2.0      # seconds: a shift that was measured, not a guess


def _spread(values, most):
    """At most `most` of them, evenly from the first to the last."""
    if len(values) <= most:
        return list(values)
    return [values[round(n * (len(values) - 1) / (most - 1))] for n in range(most)]


def estimate_offset(cues, speech):
    """(seconds to shift cues, confidence), only for a strong improvement against measured speech intervals.

    This is timing evidence, not a speech/text recognition claim. Sparse or already aligned evidence is unknown.
    Sampling bounds the work even for a long movie. Periodic/ambiguous evidence does not establish an offset.
    """
    cues, speech = _intervals(cues), _intervals(speech)
    if len(cues) < 8 or len(speech) < 8:
        return None, 0.0
    points = [(a + b) / 2 for a, b in _spread(cues, 200)]
    starts = [a for a, _ in speech]

    def fit(shift):
        hits = 0
        for point in points:
            at = point + shift
            n = bisect.bisect_right(starts, at + .75) - 1
            if n >= 0 and at <= speech[n][1] + .75:
                hits += 1
        return hits / len(points)
    baseline = fit(0)
    coarse = [(fit(n), n) for n in range(-180, 181, 2)]
    best, shift = max(coarse, key=lambda p: (p[0], -abs(p[1])))
    if baseline >= .6 or best < .75 or best - baseline < .35:
        return None, 0.0
    # More than one separate offset explains the cues: do not call it a measured mismatch.
    if any(value >= best - .05 and abs(n - shift) > 5 for value, n in coarse):
        return None, 0.0
    refined = [(fit(shift + n / 2), shift + n / 2) for n in range(-4, 5)]
    best = max(value for value, _ in refined)
    peak = [n for value, n in refined if value == best]
    shift = (min(peak) + max(peak)) / 2
    return round(shift, 1), round(best, 3)


def _spaced(filename):
    # Keep separators so a language tag cannot be mistaken for the end of a word in a title. 'E01E02' becomes 'E01 E02': EPISODE wants the end of a word.
    return re.sub(r'(?i)(\bs\d{1,2}[ .-]*e\d{1,3})(?=e\d)', r'\1 ', str(filename or '').rsplit('/', 1)[-1].replace('_', ' '))


def episode_identity(filename):
    m = EPISODE.search(_spaced(filename))
    return (int(m[1] or m[3]), int(m[2] or m[4])) if m else None


def last_episode(filename):
    """2 for 'S01E01E02', 'S01E01-E02' and 'S01E01-02'; the episode itself for one episode; None without a number."""
    name = _spaced(filename)
    m = EPISODE.search(name)
    if not m:
        return None
    first = int(m[2] or m[4])
    more = re.match(r'(?i)(?:[ .-]*e|-)(\d{1,3})(?![\da-z])', name[m.end():])
    return int(more[1]) if more and int(more[1]) > first else first


def _file_language(filename):
    name = str(filename or '').rsplit('/', 1)[-1]
    name = re.sub(r'(?i)\.(srt|vtt|ass|ssa|sub|idx|sup)$', '', name)
    hindi = ''
    for word in reversed(re.split(r'[ ._\[\]()-]+', name)[-4:]):
        tag = word.lower()
        if tag in {'forced', 'sdh', 'hi', 'cc', 'utf8', 'default', 'full'}:
            hindi = hindi or 'hi' * (word == 'hi')      # '.en.hi' is English for the hard of hearing, 'WEB.HI' too; a lone '.hi' is Hindi
            continue
        if tag in LANGUAGES or tag in NAMES and word in (tag, word.upper()):      # 'What.It.Is' is a title
            return language(tag)
        break   # A title like It.2017 is not an Italian language suffix.
    return hindi


# ISSUE-339 (owner, Naruto Shippuden 1x01 in English: "the subtitles … were near but not exactly what they say"): a
# subtitle written from the original-language script is a translation, not the English dub's words. Captions made from
# the English audio are marked CC / SDH / dub (or hearing impaired). When the video is dubbed (dubbed()), those come
# first and an unmarked track in the audio's language comes after them.
DUB_MARK = re.compile(r'(?i)(?:\b(?:dub|dubbed|dubtitles?|cc|sdh|closed[ ._-]?captions?|hearing[ ._-]?impaired)\b|\[cc\]|\(cc\))')


FORCED = re.compile(r'(?i)(?<![a-z])(?:forced|foreign[ ._-]?parts|signs?[ ._-]*(?:&|and|\+|/)?[ ._-]*songs?|signs[ ._-]only)(?![a-z])')
IMPAIRED = re.compile(r'(?<![A-Za-z])(?:SDH|sdh|Sdh|HI|CC)(?![A-Za-z])|(?i:hearing[ ._-]?impaired|closed[ ._-]?captions?)')


def _said(track):
    return ' '.join(str(text or '') for text in [track.get('name'), track.get('filename')] + list(track.get('releases') or []))


def _behind_title(track):
    """The names without the title in front of the year or the episode: 'Forced March 2013' is a film, not a mark."""
    names = [track.get('name'), track.get('filename')] + list(track.get('releases') or [])
    return ' '.join(re.sub(r'(?i)^.+?[ ._(\[-](?=(?:19|20)\d\d(?:\D|$)|s\d{1,2}[ ._-]?e\d)', '', str(name or '')) for name in names)


def forced(track):
    """Only signs, songs or foreign lines: Kodi's or a service's mark, or the name."""
    return bool(track.get('isforced') or track.get('forced') or FORCED.search(_behind_title(track)))


def impaired(track):
    """For the hard of hearing: with sounds and speakers."""
    return bool(track.get('isimpaired') or track.get('impaired') or IMPAIRED.search(_behind_title(track)))


def whole(results):
    """The found subtitles that hold the whole dialogue: what is put on without picking it is never a forced one. The country asked for; the other one
    (Portugal's for Brazil's) only when there is nothing else."""
    good = [r for r in results if not forced(r)]
    return [r for r in good if not r.get('other_country')] or good


def dubbed(audio_streams, current_audio, subtitle_language):
    """True when the file carries audio in more than one language and the one playing is the subtitle language: the
    usual dual-audio anime or foreign release with its English dub on."""
    langs = {base(a.get('language')) for a in (audio_streams or []) if base(a.get('language'))}
    playing = base((current_audio or {}).get('language'))
    wanted = base(subtitle_language)
    return bool(wanted and playing == wanted and len(langs) > 1)


def dub_marked(track):
    return bool(track.get('isimpaired') or track.get('impaired') or DUB_MARK.search(_said(track)))


def assess(track, video):
    """Return score/rejected/reason/timing_checked/cue_count/offset_s for one track.

    track: filename/name/language, cues=[(start,end)] or data; isforced exempts intentionally short tracks.
    video: duration seconds, season/episode, language; optional absolute_episode and measured speech intervals.
    'why' is the refusal as one word for the code ('language', 'episode', 'sync'...); 'reason' is translated.
    A distant opening/closing cue lowers rank, but credits/forced captions alone never prove a mismatch.
    """
    name = track.get('filename') or track.get('name') or ''
    names = [name] + list(track.get('releases') or [])
    expected = (video.get('season'), video.get('episode'))
    wanted_language = language(video.get('language'))
    declared = language(track.get('language'))
    tagged = _file_language(name)
    if declared and tagged == 'hi':
        tagged = ''      # what the service or the file says wins over a letter pair with two meanings
    score, rejected, reason = 70, False, t('Timing not checked')

    def refuse(said, why):
        return {'score': 0, 'rejected': True, 'reason': said, 'why': why, 'timing_checked': checked,
                'cue_count': len(cues), 'offset_s': offset, 'offset_confidence': confidence}

    data = track.get('data')
    cues = _intervals(track.get('cues')) if 'cues' in track else cue_times(data, name, video.get('fps')) if data is not None else []
    unknown_speed = 'cues' not in track and data is not None and not video.get('fps') and _in_pictures(data)
    if unknown_speed:
        cues = []
    picture_sub = str(name).lower().endswith('.sub') and isinstance(data, bytes) and (b'\x00' in data or data.startswith(b'\x00\x00\x01'))
    checked = bool(cues) or data is not None and not picture_sub and str(name).lower().endswith(TEXT_EXT + ('.idx',)) and not unknown_speed
    offset, confidence = None, 0.0
    numbered = False
    for candidate in names:
        episode = episode_identity(candidate)
        if episode and all(v is not None for v in expected):
            whole = last_episode(video.get('filename')) if episode_identity(video.get('filename')) == episode else episode[1]
            if episode != tuple(int(v) for v in expected) or last_episode(candidate) != whole:
                return refuse(t('Different episode'), 'episode')
            numbered = True
        absolute = ABSOLUTE.search(str(candidate or ''))
        wanted = video.get('absolute_episode')
        if wanted is None and video.get('season') in (1, '1'):
            wanted = video.get('episode')
        if absolute and wanted is not None and int(absolute[1] or absolute[2]) != int(wanted):
            return refuse(t('Different episode'), 'episode')
    score += 8 * numbered
    files = [track.get('filename')] + list(track.get('releases') or [])      # a built-in track's own name says nothing about the film
    if video.get('episode') is None and _another_film(files, video):
        return refuse(t('These subtitles are for another video. Try Find another'), 'film')
    another_cut = _another_cut(files, video)
    if another_cut == 'known':
        return refuse(t('These subtitles are for another video. Try Find another'), 'cut')
    another_speed = None not in (_pal(track.get('fps')), _pal(video.get('fps'))) and _pal(track.get('fps')) != _pal(video.get('fps'))
    exact = not another_cut and not another_speed and same_release(files, video.get('filename'))
    score += 5 * exact - 15 * bool(another_cut) - 20 * another_speed
    if tagged and declared and base(tagged) != base(declared):
        return refuse(t('Language tag does not match'), 'language')
    spoken = declared if declared and base(declared) == base(tagged) else tagged or declared
    if wanted_language and spoken and base(spoken) != base(wanted_language):
        return refuse(t('Different language'), 'language')
    if wanted_language and spoken:
        score += 10 if spoken == wanted_language else 6
    if video.get('dubbed'):   # ISSUE-339: the dub's own captions before a translation of the original script
        score += 12 if dub_marked(track) else -8
    partial = forced(track)
    if partial:
        score -= 25      # behind every whole one
    duration = max(0.0, float(video.get('duration') or 0))
    if track.get('sample_count') is not None and int(track['sample_count']) <= 1 and not partial:
        return refuse(t('Empty subtitle track'), 'empty')   # an embedded track the file itself holds no (or one) subtitle for (mp4_tracks)
    if checked and not cues:
        return refuse(t('Empty subtitle track'), 'empty')
    if track.get('offset_s') is not None and float(track.get('offset_confidence') or 0) >= .75:
        offset, confidence = float(track['offset_s']), float(track['offset_confidence'])
        if abs(offset) >= OUT_OF_SYNC:
            return refuse(t('Subtitles are out of sync'), 'sync')
    if cues:
        if duration:
            beyond = sum(1 for a, b in cues if a >= duration + 2 or b > duration + max(15, duration * .03))
            if beyond and (beyond / len(cues) >= .1 or cues[-1][0] > duration + 60):
                return refuse(t('Timing does not fit this video'), 'timing')
            if not partial and duration >= 600 and (len(cues) < 5 or cues[-1][1] - cues[0][0] < min(30, duration * .03)):
                return refuse(t('Subtitle track is too short'), 'short')
            far_start = cues[0][0] > max(180, duration * .2)
            far_end = cues[-1][1] < duration * .55
            score -= 12 * int(far_start) + 12 * int(far_end)
            if not partial and far_start and far_end:
                return refuse(t('Timing does not fit this video'), 'timing')
        if offset is None:
            offset, confidence = estimate_offset(cues, video.get('speech') or [])
        if offset is not None and abs(offset) >= OUT_OF_SYNC and confidence >= .75:
            return refuse(t('Subtitles are out of sync'), 'sync')
        score += 10
        checked = bool(duration) and (numbered or exact)      # times inside the film's length alone prove nothing (Sir: say so, keep it)
        if not duration:
            reason = t('Video duration not known')
        elif checked:
            reason = t('Matches this episode') if numbered else t('Timing fits this video')
        if duration and (far_start or far_end):
            reason = t('Only part of this video has subtitles')
    return {'score': max(0, min(100, score)), 'rejected': rejected, 'reason': reason, 'why': '',
            'timing_checked': checked, 'cue_count': len(cues), 'offset_s': offset, 'offset_confidence': confidence}


def annotate(track, video):
    """A copy of a track with flat match_* fields for models and ListItem properties."""
    return dict(track, **{'match_' + k: v for k, v in assess(track, video).items()})


def wrong(track):
    """An annotated track that belongs to something else or cannot be read along. Another language is not wrong: somebody chose it."""
    return bool(track.get('match_rejected')) and track.get('match_why') != 'language'


def rank(tracks, video):
    """Keep rejected rows for explanations, after usable tracks, in best-match order."""
    return sorted((annotate(t, video) for t in tracks), key=lambda t: (t['match_rejected'], -t['match_score']))


def preferred(tracks, current, enabled, video):
    """Best allowed stream index, or None for Off. An owner's Off choice stays Off."""
    if not enabled:
        return None
    usable = [t for t in rank(tracks, video) if not t['match_rejected']]
    if not usable:
        return None
    best = usable[0]
    # Keep the current track on a tie (e.g. two embedded DVD tracks with no timing evidence).
    return next((t.get('index') for t in usable if t.get('index') == current and t['match_score'] == best['match_score']),
                best.get('index'))


def fingerprint(data, filename=''):
    """One short mark for the times and the words of a text subtitle, however it is numbered or its lines end; '' when it holds no cues."""
    cues = cue_times(data, filename)
    if not cues:
        return ''
    import subtitle_format
    words = re.sub(RANGE, ' ', subtitle_format.text_of(data)) if isinstance(data, bytes) else re.sub(RANGE, ' ', str(data))
    words = ' '.join(line for line in (part.strip() for part in words.splitlines()) if line and not line.isdigit())
    return '%08x' % (zlib.crc32((repr([(round(a, 1), round(b, 1)) for a, b in cues]) + words).encode('utf-8', 'replace')) & 0xffffffff)


def distinct(results):
    """Found subtitles without the doubles, best first as they came: one entry a service gave twice, one release two services have, one text already seen
    ('print', from choose_download). What is left out waits in the kept one's 'also'."""
    kept, seen = [], {}
    for result in results:
        name = re.sub(r'(?i)\.(srt|vtt|ass|ssa|sub|zip)$', '', str((result.get('releases') or [''])[0]).strip())
        kind = (language(result.get('language')), impaired(result), forced(result))
        words = ' '.join(re.findall(r'[^\W_]+', name.lower()))
        marks = [mark for mark in (('id', result.get('source'), result['id']) if result.get('id') is not None else None, ('name', words) + kind if words else None,
                                   ('print', result['print']) if result.get('print') else None) if mark]
        first = next((seen[mark] for mark in marks if mark in seen), None)
        if first is None:
            first = result
            kept.append(result)
        else:
            first.setdefault('also', []).append(result)
        for mark in marks:
            seen.setdefault(mark, first)
    return kept


def choose_download(results, fetch, video, limit=5, dialogue=False):
    """Validate before installing; try the next release after a mismatch or failed download.

    Release ranking is retained for equally good matches. At most five downloads per tap; providers have quotas. The same release elsewhere ('also', distinct)
    is asked only when the first one failed. One whose name proves the episode or the release ends the search; without proof one more is read and the better
    one taken, but not from OpenSubtitles, which gives only a few a day. `dialogue`: nobody picked this one, so a file that turns out
    to be forced is passed over. Assessments are copied back to result records for the Choose another model. Returns (result, name, bytes).
    """
    best, last_error, asked, unproven = None, None, 0, 0
    candidates = sorted(((annotate(r, video), r) for r in results), key=lambda c: (c[0]['match_rejected'], -c[0]['match_score']))
    for result, original in candidates:
        original.update({k: v for k, v in result.items() if k.startswith('match_')})
    waiting = list(candidates)
    while waiting and asked < max(1, limit):
        result, original = waiting.pop(0)
        if best is not None and original.get('source') == 'opensubtitles':
            continue
        asked += 1
        if result['match_rejected']:
            last_error = Mismatch(result['match_reason'])
            continue
        elsewhere = [(annotate(r, video), r) for r in original.get('also') or []]
        try:
            got = fetch(original)
            if not got:
                raise Mismatch('No subtitle file for this episode')
            name, data = got
            tested = annotate(dict({k: v for k, v in original.items() if k != 'cues'}, filename=name, data=data), video)
            original.update({k: v for k, v in tested.items() if k.startswith('match_')}, print=fingerprint(data, name))
            if tested['match_rejected']:
                last_error = Mismatch(tested['match_reason'])
                waiting[:0] = elsewhere
                continue
            if dialogue and forced(tested):
                original['forced'] = True      # the list shows it
                last_error = Mismatch('No matching subtitle track')
                waiting[:0] = elsewhere
                continue
            if video.get('heard'):   # ISSUE-347: the words spoken in the video, when the phone could listen
                import speech_check
                data, why = speech_check.apply(original, tested, data, name, video['heard'])
                if why:
                    original.update(match_rejected=True, match_reason=why)
                    last_error = Mismatch(why)
                    continue
            if best is None or tested['match_score'] > best[0]['match_score']:
                best = (original, name, data)
            unproven += 1
            if tested['match_timing_checked'] or original.get('match_timing_checked') or unproven == 2:
                break
        except Exception as error:
            last_error = error
            waiting[:0] = elsewhere
    if best is not None:
        return best
    if last_error is not None:
        raise last_error
    raise Mismatch('No matching subtitle track')


class PlaybackMatcher:
    """One check per opened video; allow time for Kodi to publish its streams, preserve later manual choices."""
    def __init__(self):
        self.file, self.done, self.tries = '', False, 0
        self.state, self.dub_started = None, False   # ISSUE-342: what the check saw; a dub caption asked for once per video

    def step(self, playing_file, snapshot, select, publish=lambda value: None):
        if playing_file != self.file:
            self.file, self.done, self.tries = playing_file, False, 0
            self.state, self.dub_started = None, False
            publish('[]')
        if not playing_file or self.done:
            return
        self.tries += 1
        if self.tries > 10:
            self.done = True
            return
        state = self.state = snapshot()
        if state.get('off') and state.get('enabled'):   # switched off by the viewer; Kodi opens a new link or the next episode with its own idea
            select(None)
            state['enabled'] = False
        streams, video = state.get('streams') or [], state.get('video') or {}
        if not streams or not video.get('duration'):
            if self.tries >= 10:
                self.done = True
            return
        models = rank(streams, video)
        # Export only indices and evidence: no playing URL, filename, subtitle text or account data.
        publish(json.dumps([dict(index=t.get('index'), **{k: v for k, v in t.items() if k.startswith('match_')})
                            for t in models], separators=(',', ':')))
        chosen = preferred(streams, state.get('current'), state.get('enabled'), video)
        # Off only when the track on screen is known to be wrong (Sir, 2026-12-30); one nobody can judge stays (ISSUE-298, review of PR #30).
        on_screen = next((m for m in models if m.get('index') == state.get('current')), None)
        if state.get('chosen'):
            chosen = state.get('current')      # the viewer's own choice for this film or show: any language, nobody corrects it
            on_screen = None
        if state.get('enabled') and chosen != state.get('current') and (chosen is not None or on_screen and wrong(on_screen)):
            select(chosen)
        self.done = True


ITEM_NAMES = {'title': 'VideoPlayer.Title', 'showtitle': 'VideoPlayer.TVShowTitle', 'season': 'VideoPlayer.Season', 'episode': 'VideoPlayer.Episode', 'year': 'VideoPlayer.Year'}
ITEM_TMDB, ITEM_FILE = 'VideoPlayer.UniqueID(tmdb)', 'Player.FilenameAndPath'


def named_item(item, labels):
    """Player.GetItem's item, with its name from Kodi's labels when it has none: for an address that was played before Kodi answers "unknown", without title, show or year
    (a test Kodi, 2026-12-31: the search asked for ''). `labels(names)` -> {name: text}. They are taken only when they belong to the same file, never the film's before."""
    item = item or {}
    if item.get('title') or item.get('showtitle') or not item.get('file'):
        return item
    try:
        said = labels(list(ITEM_NAMES.values()) + [ITEM_TMDB, ITEM_FILE]) or {}
    except Exception:
        return item
    if said.get(ITEM_FILE) != item['file']:
        return item
    found = {key: str(said.get(name) or '').strip() for key, name in ITEM_NAMES.items()}
    found = {key: int(text) if key in ('season', 'episode', 'year') else text for key, text in found.items() if text and (key in ('title', 'showtitle') or text.isdigit())}
    if said.get(ITEM_TMDB):
        found['uniqueid'] = dict(item.get('uniqueid') or {}, tmdb=str(said[ITEM_TMDB]))
    return dict(item, **found)


def run(xbmc, xbmcgui, monitor):
    """Playback-start service hook. Kodi currently supplies names/languages, but no embedded subtitle cues."""
    matcher = PlaybackMatcher()
    home = xbmcgui.Window(10000)

    def rpc(method, params=None):
        response = json.loads(xbmc.executeJSONRPC(json.dumps({'jsonrpc': '2.0', 'id': 1,
                                                             'method': method, 'params': params or {}})))
        if response.get('error'):
            raise ValueError('Kodi subtitle metadata is not available')
        return response.get('result')

    def viewer():
        try:
            import subtitle_memory
            import xbmcvfs
            return subtitle_memory.viewer_entry(xbmc, xbmcgui, xbmcvfs)
        except Exception:
            return {}

    while not monitor.waitForAbort(2):
        try:
            playing = xbmc.Player().getPlayingFile() if xbmc.Player().isPlayingVideo() else ''
            player_id = [None]

            def snapshot():
                player_id[0] = next(p['playerid'] for p in rpc('Player.GetActivePlayers') if p.get('type') == 'video')
                props = rpc('Player.GetProperties', {'playerid': player_id[0],
                                                    'properties': ['subtitles', 'currentsubtitle', 'subtitleenabled',
                                                                   'audiostreams', 'currentaudiostream']}) or {}
                item = (rpc('Player.GetItem', {'playerid': player_id[0],
                                              'properties': ['file', 'title', 'season', 'episode', 'showtitle', 'year',
                                                             'uniqueid']}) or {}).get('item') or {}
                item = named_item(item, lambda names: rpc('XBMC.GetInfoLabels', {'labels': names}))
                preference = (rpc('Settings.GetSettingValue', {'setting': 'locale.subtitlelanguage'}) or {}).get('value')
                if not language(preference):      # no language chosen: only a track of the same language may take the place of the one that is on
                    preference = (props.get('currentsubtitle') or {}).get('language')
                identity = episode_identity(item.get('file')) or episode_identity(item.get('title'))
                entry = viewer()
                subtitle = entry.get('subtitle') or {}
                return {'off': bool(subtitle.get('off')), 'chosen': bool(subtitle) and not subtitle.get('off'), 'rev': entry.get('rev', 0), 'streams': props.get('subtitles'), 'current': (props.get('currentsubtitle') or {}).get('index'),
                        'enabled': props.get('subtitleenabled'), 'item': item,
                        'video': {'duration': xbmc.Player().getTotalTime(), 'language': language(preference),
                                  'filename': os.path.basename(str(item.get('file') or '').split('?')[0].split('|')[0]),
                                  'dubbed': dubbed(props.get('audiostreams'), props.get('currentaudiostream'), preference),
                                  'season': item.get('season') if item.get('season') is not None and item['season'] >= 0 else identity[0] if identity else None,
                                  'episode': item.get('episode') if item.get('episode') is not None and item['episode'] > 0 else identity[1] if identity else None}}

            def select(index):
                import subtitle_memory
                subtitle_memory.by_app(home)      # no choice of the viewer
                rpc('Player.SetSubtitle', {'playerid': player_id[0], 'subtitle': index if index is not None else 'off',
                                           'enable': index is not None})
            matcher.step(playing, snapshot, select, lambda value: home.setProperty('KodiIOS.SubtitleMatches', value))
            # ISSUE-342: a dubbed video with no caption made from the dub gets one downloaded and turned on, once.
            if matcher.done and matcher.state and not matcher.dub_started:
                matcher.dub_started = True
                state = matcher.state
                try:
                    import dub_captions
                    import subtitle_sources
                    import xbmcvfs
                    keys = subtitle_sources.load_keys(xbmcvfs.translatePath('special://profile/addon_data/service.kodi.ios.bootstrap/'))
                    if not state.get('chosen') and dub_captions.wanted(state.get('video'), state.get('streams'), state.get('enabled'), keys):
                        log = lambda m: xbmc.log('Kodi iOS ' + m, xbmc.LOGINFO)
                        log('dub captions: dubbed video with no CC / SDH / dub track; looking for one')
                        threading.Thread(target=dub_captions.start, args=(xbmc, xbmcvfs, state.get('item'), state.get('video'),
                                                                          playing, log, lambda: viewer().get('rev', 0) == state.get('rev')), daemon=True).start()
                except Exception as error:
                    xbmc.log('Kodi iOS dub captions: not started (%s)' % type(error).__name__, xbmc.LOGWARNING)
        except Exception as error:
            if matcher.tries <= 1:
                xbmc.log('Kodi iOS subtitle match: metadata unavailable (%s)' % type(error).__name__, xbmc.LOGWARNING)
