"""Is a remembered link still listed? (repair system part 10, 1.4). Python 3.8, no Kodi of its own.

A check asks the link's own providers again for that film or episode, through the normal search with its VPN rule. It never asks a tracker or another sharer (that
shows the home address), never asks the debrid service, plays nothing and downloads nothing. Working: a provider that answered still lists it. Broken: providers
answered and none of them does. A provider that is silent, refuses or asks to wait changes nothing and is left alone for the rest of the run."""
import time

import backup_links

LIMIT = 25          # titles in one press of "Check links"
PAUSE = 2           # seconds between two sites
FRESH = 86400       # a link checked within a day is not "waiting"


def request_for(title, meta):
    """The search request of a remembered title: 'movie:949' or 'episode:1396:1:2'."""
    import own_pipeline
    parts = title.split(':')
    values = {'type': parts[0], 'tmdb': parts[1], 'title': meta.get('title_name') or '', 'year': meta.get('year') or ''}
    if parts[0] == 'episode':
        values.update(season=parts[2], episode=parts[3])
    try:      # some sites are asked by IMDb id: TMDb's own, never a made-up one
        import test_titles
        values = test_titles.with_imdb(values)
    except Exception:      # noqa: BLE001
        pass
    return own_pipeline.request_from_params(values)


def ask_site(provider, request, cancel=None):
    """The hashes this one site lists for the request now; None when it did not answer properly (or was not asked)."""
    import independent_sites
    import source_contract
    others = [a.name for a in independent_sites.SIMPLE + (independent_sites.Leet(),) if a.name != provider]
    if len(others) == len(independent_sites.SIMPLE) + 1:
        return None      # not a site this build reads
    outcome, rows, report = independent_sites.search_all(dict(request, **{backup_links.CHECKING: True}), disabled=others, cancel=cancel)
    good = (source_contract.OK, source_contract.EMPTY)
    if outcome not in good or report.get(provider) not in good:
        return None
    return {str(r.get('torrent_hash') or '').lower() for r in rows if not r.get('backup')}


def ask_file(url, fetch=None):
    """True: the file is there. False: its page is gone. None: cannot be told."""
    import hosted_sources
    try:
        status = (fetch or hosted_sources.default_fetch)(url, byte_range='bytes=0-0', timeout=10).get('status')
    except Exception as error:      # noqa: BLE001
        status = getattr(error, 'code', None)
    return True if status in (200, 206) else False if status in (404, 410) else None


def askable(folder, title, skip=(), off=(), only=None):
    """(the title's links, the sites that would be asked, whether a free file of it can be looked at). `only`: one provider's links, asked of that one."""
    rows = backup_links.of_title(folder, title)
    if only:
        rows = [r for r in rows if only in r['providers']]
    names = {p for r in rows if r['kind'] == 'torrent' for p in r['providers']} - set(off) - set(skip)
    if only:
        names &= {only}
    return rows, sorted(names), 'archive' not in off and any(r['kind'] == 'file' for r in rows)


def check_title(folder, title, skip=None, off=(), ask=ask_site, file_ask=ask_file, now=None, stop=None, pause=time.sleep, only=None):
    """One film or episode. `skip` collects the providers that did not answer. -> {link: 'working' | 'broken'} for what could be told."""
    now = time.time() if now is None else now
    skip = set() if skip is None else skip
    stop = stop or (lambda: False)
    rows, names, has_file = askable(folder, title, skip, off, only)
    if names or has_file:
        backup_links.set_tried(folder, title, now)
    answers, request = {}, None
    for provider in names:
        if stop():
            return {}
        if request is None:
            request = request_for(title, rows[0])
        else:
            pause(PAUSE)
        got = ask(provider, request, cancel=stop)
        if got is None:
            skip.add(provider)
        else:
            answers[provider] = got
    out = {}
    for row in rows:
        if row['kind'] == 'file':
            there = None if 'archive' in off or stop() else file_ask(row['link'])
            if there is not None:
                out[row['link']] = backup_links.WORKING if there else backup_links.BROKEN
        elif any(p in answers for p in row['providers']):
            if any(row['link'] in got for got in answers.values()):
                out[row['link']] = backup_links.WORKING
            elif not only or not set(row['providers']) - {only} - set(off):      # one site was asked: another of its providers may still list it
                out[row['link']] = backup_links.BROKEN
    for link, state in out.items():
        backup_links.set_state(folder, title, link, state, now)
    return out


def run(folder, off=(), stop=None, progress=None, limit=LIMIT, now=None, only=None, **ways):
    """"Check links": title by title, `limit` of them that have a site to ask. `only`: one provider's links. -> {'titles', 'working', 'broken', 'left'}."""
    now = time.time() if now is None else now
    stop = stop or (lambda: False)
    todo = backup_links.waiting(folder, now - FRESH, only)
    skip, done, tally = set(), 0, {'working': 0, 'broken': 0}
    for title in todo:
        if done >= limit or stop():
            break
        _rows, names, has_file = askable(folder, title, skip, off, only)
        if not names and not has_file:      # its sites are switched off, or did not answer in this run: it takes no place
            continue
        if progress:
            progress(done, min(limit, len(todo)))
        if done:
            ways.get('pause', time.sleep)(PAUSE)
        for state in check_title(folder, title, skip, off, now=now, stop=stop, only=only, **ways).values():
            tally[state] += 1
        done += 1
    return dict(tally, titles=done, left=len(backup_links.waiting(folder, now - FRESH, only)))
