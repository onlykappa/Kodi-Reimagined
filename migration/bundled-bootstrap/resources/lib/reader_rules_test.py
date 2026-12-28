"""The page test of new reader rules (repair part 5): the new and the present rules read the same pages of the real site. Python 3.8, no Kodi.

True: the new rules read something and at least as much. False: the present ones read more. None: it cannot be told now (no answer, refusal, wait, VPN, no game
listed, the test titles not there)."""
import reader_rules


def _cached(fetch):
    pages = {}

    def get(url, *args, **kwargs):
        if url not in pages:
            pages[url] = fetch(url, *args, **kwargs)
        return pages[url]
    return get


def verdict(new, old):
    if new > 0 and new >= old:
        return True
    return False if old > new else None


def p2p(reader, entry, profile, fetch=None):
    import check_verdict
    import independent_search
    import independent_sites
    import own_pipeline
    import stream_providers as sp
    import torrent_gate
    name = reader.split(':', 1)[1]
    adapter = next(a for a in independent_sites.SIMPLE + (independent_sites.Leet(),) if a.name == name)
    if name in sp.off_keys(profile) or sp.asked_until(str(profile), name) or not torrent_gate.may_search():
        return None
    label, request = sp.sample_for(adapter)
    if request is None:
        return None
    best = None
    with torrent_gate.search(fetch or independent_search.default_fetch) as gate:
        if not gate.ok():
            return None
        get = _cached(gate.guard(fetch or independent_search.default_fetch))
        for values in sp.titles_for(label):
            request = own_pipeline.request_from_params(dict(values))
            counts = []
            for trial in (entry, None):
                with reader_rules.trying(reader, trial) if trial else _nothing():
                    try:
                        text = get(adapter.plan(request)[0], independent_search.FETCH_SECONDS)
                    except Exception:      # noqa: BLE001 - a refusal or no answer: not the rule's fault, not judged
                        return None
                    if check_verdict.bot_page(text):
                        return None
                    try:
                        counts.append(len(adapter.parse(text, request)))
                    except ValueError:
                        counts.append(0)
            best = verdict(*counts)
            if best is not None:
                break
    return best


class _nothing(object):
    def __enter__(self):
        pass

    def __exit__(self, *exc):
        pass


def sports(reader, entry, profile, fetch=None):
    import check_verdict
    import own_providers as op
    import own_sources
    key = reader.split(':', 1)[1]
    extractor = next(e() for e in own_sources.EXTRACTORS if e.key == key)
    if op.load(str(profile)).get(key, {}).get('off'):
        return None
    get = _cached(fetch or (lambda url, headers=None: own_sources.real_fetch(url, headers, own_sources.STEP)))
    counts = []
    for trial in (entry, None):
        with reader_rules.trying(reader, trial) if trial else _nothing():
            record = op.check(extractor, get)
        if record.get('verdict') in (check_verdict.REFUSES, check_verdict.NO_ANSWER) or record.get('kind') == 'canceled':
            return None
        counts.append(record.get('listed', 0))
    return verdict(*counts)


def run(reader, entry, profile):
    return (p2p if reader.startswith('p2p:') else sports)(reader, entry, profile)
