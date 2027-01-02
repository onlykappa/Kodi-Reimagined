"""Sports pictures fetched ahead of the pages (owner, 2026-12-06: "that should be loaded upon the first setup, caches made, images put in, so it will always
load quickly"). The league logos (light and dark) and the team crests of every live and upcoming game are downloaded once, into the same files the pages
read (sports_logos), so the first Sports page already has them. Anything already on disk is skipped; a `cap` in seconds bounds the first-run wait, and
the rest follows in the background (run). Pure apart from the downloads, which tests replace."""
import time

LIMIT = 80          # games looked at (live first, then the next upcoming), the same reach as the Sports pages
WORKERS = 6         # downloads at once; each is a small PNG
EVERY = 1800        # the background run repeats this often (new games bring new teams)


def dark_url(url):
    """A team logo's address in ESPN's dark-page folder, or '' for an address that is not a team logo (the pages use the same rule)."""
    url = str(url or '')
    return url.replace('/500/', '/500-dark/', 1) if '/i/teamlogos/' in url and '/500/' in url else ''


def team_urls(games):
    import sports_rows
    return list(dict.fromkeys(sports_rows.crest_urls(list(games)[:LIMIT])))


def warm(profile, games, get=None, cap=15.0, clock=time.monotonic, log=None):
    """Download what is missing. Returns {'leagues': n, 'crests': n, 'skipped': n, 'seconds': s, 'capped': bool}."""
    import sports_logos
    from concurrent.futures import ThreadPoolExecutor
    get = get or sports_logos.download
    start, out = clock(), {'leagues': 0, 'crests': 0, 'skipped': 0, 'capped': False}
    over = lambda: clock() - start > cap

    def league(code):
        before = sports_logos.cached(profile, code)
        got = sports_logos.fetch(profile, code, get)
        dark = sports_logos.fetch_dark(profile, code, get)
        return 0 if before else 1 if got or dark else 0

    def crest(url):
        if sports_logos.cached_crest(profile, url):
            return -1
        dark = sports_logos.needs_dark(profile, url, get)
        wanted = (dark_url(url) or url) if dark else url
        got = sports_logos.crest(profile, wanted, get) or (sports_logos.crest(profile, url, get) if wanted != url else '')
        return 1 if got else 0

    def batches(items):
        for i in range(0, len(items), WORKERS):
            yield items[i:i + WORKERS]

    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        for group in batches(sorted(sports_logos.URLS)):
            if over():
                out['capped'] = True
                break
            out['leagues'] += sum(pool.map(league, group))
        for group in batches(team_urls(games)):
            if over():
                out['capped'] = True
                break
            for result in pool.map(crest, group):
                if result < 0:
                    out['skipped'] += 1
                else:
                    out['crests'] += result
    out['seconds'] = round(clock() - start, 1)
    if log:
        log('sports pictures: %d league logos and %d crests fetched, %d already there, %.1f s%s' %
            (out['leagues'], out['crests'], out['skipped'], out['seconds'], ' (cap reached; the rest follows in the background)' if out['capped'] else ''))
    return out


def games_now():
    """The live and upcoming games from the Sports provider (one ESPN answer, kept for the pages too), or [] when nothing answers."""
    import sports_provider
    provider = sports_provider.get()
    try:
        provider.refresh(block=True)
    except TypeError:
        provider.refresh()
    live = []
    try:
        live = list(provider.live_games())   # ISSUE-703: the live games' teams are not in upcoming_games(), so Live Now opened with empty rings on a fresh install (iPhone 7 log 69da5afd)
    except Exception:
        pass
    return live + list(provider.upcoming_games())


def run(calm, profile, log, every=EVERY, games=games_now, warm_it=warm):
    """The background loop (service.defer): fetch what is missing, then again every `every` seconds. `calm.waitForAbort(s)` waits while Sports pages
    are busy and returns True when Kodi is closing."""
    while True:
        try:
            warm_it(profile, games(), cap=120.0, log=log)
        except Exception as error:
            log('sports pictures: %s' % type(error).__name__)
        if calm.waitForAbort(every):
            return
