"""The source fallback downloads share with streams (owner, 2026-12-22): "downloading should use the same fallback so we aren't waiting 10 minutes and things can start nearly
immediately as it finds sources". A download that fails, or whose service stops moving for STALL seconds, tries the next-best source of the same quality, then the next quality
down: up to TOTAL sources in all. Every route (This PC, Premiumize cloud, Google Drive; AllDebrid, TorBox, Real-Debrid, Premiumize) keeps the alternates on its job record
and calls `advance`. Plain Python, no Kodi. A record only keeps what is needed to try a source again (hash, name, quality, size, seeders, provider), never a link or a token."""
import own_pipeline
from reimagined_words import t

TOTAL = 3                 # sources tried for one download, the first included
STALL = 120               # seconds a service's own fetch may stand still before the source is given up
FAILED_HEAD = "Couldn't download this"
FAILED_TEXT = "Couldn't download this. Choose another source."
KEYS = ('torrent_hash', 'name', 'quality', 'size', 'seeders', 'provider', 'cache', 'cache_service')


def _hash(row):
    value = str((row or {}).get('torrent_hash') or '').lower()
    return value if len(value) == 40 and all(c in '0123456789abcdef' for c in value) else ''


def small(row):
    """The few fields a saved alternate needs (and the PC route needs to check it matches the title)."""
    return {key: row[key] for key in KEYS if row.get(key) not in (None, '')}


def alternates(ranked, chosen, limit=TOTAL - 1):
    """Up to `limit` rows to fall back on, in order: the next-best rows of the chosen row's quality, then the next quality down (best first within each). A row without an
    info-hash cannot be sent to a service and is skipped; so is the chosen one, and a quality higher than the chosen one."""
    first = own_pipeline.BUCKETS.index(own_pipeline.bucket_of((chosen or {}).get('quality')))
    seen, rows = {_hash(chosen)}, []
    for position, row in enumerate(ranked or []):
        digest = _hash(row)
        if not digest or digest in seen:
            continue
        seen.add(digest)
        index = own_pipeline.BUCKETS.index(own_pipeline.bucket_of(row.get('quality')))
        if index >= first:
            rows.append((index != first, index, position, row))
    rows.sort(key=lambda entry: entry[:3])
    return [small(entry[3]) for entry in rows[:limit]]


def with_alternates(ranked, chosen):
    """The chosen row, carrying its `alternates` (a list, empty when there are none) for the queue."""
    return dict(chosen, alternates=alternates(ranked, chosen))


def trying(job):
    """'Trying another source (2 of 3)' for a job on its second or third source, else ''."""
    try:
        number = int(job.get('source') or 1)
    except (TypeError, ValueError):
        return ''
    return t('Trying another source (%d of %d)') % (number, TOTAL) if number > 1 else ''


def words(job, default=''):
    """The line a row shows: the 'Trying another source' words on a later source, else `default`."""
    return trying(job) or default


def lower(job):
    """'4K \u2192 720p' when another source gave a lower quality than was asked for, else ''. The same quality is not worth a word."""
    asked, item = (job or {}).get('asked'), (job or {}).get('item')
    got = own_pipeline.bucket_of(item.get('quality')) if isinstance(item, dict) else ''
    order = own_pipeline.BUCKETS
    if asked not in order or got not in order or order.index(got) <= order.index(asked):
        return ''
    return '%s \u2192 %s' % tuple({'4k': '4K', 'sd': 'SD'}.get(quality, quality) for quality in (asked, got))


def enabled(job):
    """Jobs queued by the own download route carry an `alternates` list (maybe empty); only those use the fallback words."""
    return isinstance(job.get('alternates'), list)


def advance(job):
    """The job's first source failed: take the next alternate. Returns it (the job's `alternates` and `source` are moved on), or None when there is none left."""
    left = job.get('alternates')
    if not isinstance(left, list) or not left or int(job.get('source') or 1) >= TOTAL:
        return None
    nxt = left.pop(0)
    if isinstance(job.get('item'), dict) and not job.get('asked'):
        job['asked'] = own_pipeline.bucket_of(job['item'].get('quality'))
    job['source'] = int(job.get('source') or 1) + 1
    return nxt
