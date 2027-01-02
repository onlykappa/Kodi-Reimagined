"""Why a check found nothing, told apart (Sir, 2026-12-27: "is source truly down we need a genuine way"). Pure Python.

A check keeps what it saw (the evidence) and gets one verdict:
no-answer  no connection, a time-out or a server error. The only one that may ever be called down, and only when another provider answered in the same run.
refuses    401, 403, 429, 451 and their kind, or a bot-check page. Never got round.
changed    it answered, but not in the form we read (or the page we ask for is gone): our reader needs work.
empty      it answered in the right form and nothing at all could be read from it.
no-match   entries were read, none was one of the test titles.
no-seeders the titles were there, nobody is sharing them.
uncounted  the titles were there; the site never says how many people share a link, so only a debrid service that has it can use it.
no-stream  a live site: games were listed and tried, none gave a stream."""
import source_contract as contract

NO_ANSWER, REFUSES, CHANGED, EMPTY, NO_MATCH, NO_SEEDERS, NO_STREAM = 'no-answer', 'refuses', 'changed', 'empty', 'no-match', 'no-seeders', 'no-stream'
UNCOUNTED = 'uncounted'
REFUSAL_CODES = (401, 402, 403, 407, 429, 451)
BOT_MARKS = ('cf-chl-', 'cf_chl_', '<title>just a moment', 'attention required! | cloudflare', 'ddos-guard', 'checking your browser')
SHOWN = ('http', 'moved', 'mark', 'entries', 'matched', 'seeded', 'listed', 'on', 'stage', 'step', 'seconds', 'tried',
         'requests', 'reader', 'search', 'coverage', 'comparison_count')
CHECK_RESULTS = ('Working', 'Works but had no test title', 'Search broken', 'Site changed', 'Refuses us', 'No answer', 'Needs setup')


def bot_page(text):
    """True for a page that asks a browser to prove itself. Only looked at when nothing could be read."""
    head = str(text or '')[:6000].lower()
    return any(mark in head for mark in BOT_MARKS)


def of_error(kind, code=0):
    """The verdict for a request that failed; '' when the error says nothing about the site."""
    if code in REFUSAL_CODES or kind in (contract.REFUSED, contract.ACCOUNT_REQUIRED):
        return REFUSES
    if isinstance(code, int) and code >= 500:
        return NO_ANSWER
    if code in (404, 410) or kind in (contract.UNSUPPORTED, contract.EXPIRED):
        return CHANGED
    if kind in (contract.TIMEOUT, contract.OFFLINE):
        return NO_ANSWER
    return ''


def of_exception(error, kind, code=0):
    """The same for the error itself: a reader that stumbled over an answer had an answer, just not the one it reads."""
    if not code and isinstance(error, (ValueError, LookupError, TypeError, AttributeError)) and not isinstance(error, (OSError, contract.Outcome)):
        return CHANGED
    return of_error(kind, code)


def of_reading(entries, matched, seeded, bot=False, counted=True):
    """The verdict for an answer that was read."""
    if seeded:
        return ''
    if not entries:
        return REFUSES if bot else EMPTY
    return (NO_SEEDERS if counted else UNCOUNTED) if matched else NO_MATCH


def line(key, record):
    """The log line: the verdict and the numbers, never a title, an address or a key."""
    seen = dict(record.get('evidence') or {})
    return 'Kodi provider check: site=%s verdict=%s %s' % (key, record.get('verdict') or record.get('state') or 'none',
                                                           ' '.join('%s=%s' % (name, seen[name]) for name in SHOWN if name in seen))


def log(key, record):
    try:
        import xbmc
        xbmc.log(line(key, record), xbmc.LOGINFO)
    except ImportError:
        pass


def settle(records):
    """Compare silence with TWO other working providers, never one failing peer.

    These are the same run's answers (or provider_results' recent answers), not
    extra unbudgeted requests. Even two failed controls do not prove an outage.
    Existing `alone` remains readable; new fields state the actual comparison.
    """
    newest = max([r.get('at') or 0 for r in records.values()] or [0])
    heard = [key for key, r in records.items() if r.get('state') in ('working', 'listing', 'unmatched')
             and r.get('network_comparison_eligible', True)
             and r.get('verdict') not in (NO_ANSWER, REFUSES, CHANGED)
             and (not newest or 0 <= newest - (r.get('at') or 0) <= 120)]
    silent = [key for key, r in records.items() if r.get('verdict') == NO_ANSWER]
    for key in silent:
        controls = [value for value in heard if value != key][:2]
        records[key]['alone'] = len(controls) < 2
        records[key]['comparison_count'] = len(controls)
        records[key]['network_result'] = 'target-path-failed' if len(controls) == 2 else 'inconclusive'
        records[key]['network_certainty'] = 'PROVEN' if len(controls) == 2 else 'GUESS'
        records[key]['comparison_source'] = 'same-run-or-recent-checks'
        records[key].setdefault('evidence', {})['comparison_count'] = len(controls)
        if records[key].get('check_version') == 2:
            records[key]['reason'] = ('This site did not answer while two other providers worked. The failure is specific to this route.'
                                     if len(controls) == 2 else 'No answer. Fewer than two recently working providers were available; the cause is uncertain.')
    return [] if len(heard) >= 2 else silent
