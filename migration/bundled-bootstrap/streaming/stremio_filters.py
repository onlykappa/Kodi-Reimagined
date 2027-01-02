"""Conservative filename hints for an addon's supplementary media.

Only explicit whole-word labels are considered. Requested title words are
removed first so titles such as Extras, Sample This and Trailer Park Boys
remain eligible. This is not content, duration or audio-track verification.
"""
import re
import unicodedata


LABELS = (
    ('sample', re.compile(r'\bsamples?\d*\b')),
    ('trailer', re.compile(r'\btrailers?\d*\b')),
    ('extras', re.compile(r'\bextras?\d*\b')),
    ('featurette', re.compile(r'\bfeaturettes?\d*\b')),
    ('bonus', re.compile(r'\bbonus\b')),
    ('deleted scenes', re.compile(r'\bdeleted\s+scenes?\b')),
    ('behind the scenes', re.compile(r'\bbehind\s+the\s+scenes\b')),
)
FILM_LABELS = (      # films only: an episode's own title may say one of these, and is not always known here
    ('making of', re.compile(r'\bmaking\s+of\b')),
    ('teaser', re.compile(r'\bteasers?\d*\b')),
    ('bloopers', re.compile(r'\b(?:bloopers?|gag\s+reel)\b')),
)


def words(value):
    text = unicodedata.normalize('NFKC', str(value or '')).casefold()
    return ' '.join(re.findall(r'[^\W_]+', text, re.UNICODE))


def _titles(request):
    values = [request.get(key) for key in ('title', 'original_title', 'episode_title')]
    aliases = request.get('aliases')
    if isinstance(aliases, (tuple, list)):
        values.extend(aliases[:8])
    return sorted({words(value) for value in values if isinstance(value, str) and value.strip()}, key=len, reverse=True)


def non_feature_reason(candidate, request):
    """label_reason, and for a film a year that is not its own."""
    return _reason(candidate, request, True)


def label_reason(candidate, request):
    return _reason(candidate, request, False)


def _reason(candidate, request, years):
    """A plain skip reason, or ''. Never logs/opens a media address.

Inspect the adapter's filename (or display title when no filename was supplied).
Strip one occurrence of each distinct known title, protecting legitimate title
words while leaving a second, separate supplementary label visible.
"""
    text = words(str(candidate.get('name') or '')[:300])
    if not text:
        return ''
    removed = []
    for title in _titles(request or {}):
        # A shorter alias inside an already removed title must not remove a
        # second supplementary label (Extras.2005.Extras.01, for example).
        if any(re.search(r'\b' + re.escape(title) + r'\b', old) for old in removed):
            continue
        pattern = re.compile(r'\b' + re.escape(title) + r'\b')
        text, count = pattern.subn(' ', text, count=1)
        if count:
            removed.append(title)
    film = ((request or {}).get('media_type') or 'movie') == 'movie'
    for reason, pattern in LABELS + (FILM_LABELS if film else ()):
        if pattern.search(text):
            return reason
    return other_year(text, request or {}) if years else ''


def other_year(text, request):
    """'another year' when a film's file name (its title taken out) names years and none is the film's, give or take one. No year in it, or none known: ''."""
    year = str(request.get('year') or '')
    if (request.get('media_type') or 'movie') != 'movie' or not re.fullmatch(r'\d{4}', year):
        return ''
    named = [int(y) for y in re.findall(r'\b((?:19|20)\d\d)\b', text)]
    return 'another year' if named and all(abs(y - int(year)) > 1 for y in named) else ''


def primary_candidates(candidates, request):
    """Preserve order and candidate objects; count rejected filename hints."""
    kept, dropped = [], {}
    for candidate in candidates:
        reason = non_feature_reason(candidate, request)
        if reason:
            dropped[reason] = dropped.get(reason, 0) + 1
        else:
            kept.append(candidate)
    return kept, dropped
