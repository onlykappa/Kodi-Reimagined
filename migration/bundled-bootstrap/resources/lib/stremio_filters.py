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
    for reason, pattern in LABELS:
        if pattern.search(text):
            return reason
    return ''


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
