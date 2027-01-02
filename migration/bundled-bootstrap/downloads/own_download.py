"""Our own Download (DEC-103, step b): the app's own search, ranking and quality card, then straight into the Drive queue. No Elementum.

find -> check -> rank (own_pipeline, the same functions Stream uses) -> the quality card (`choose`, one tap, or Auto select) -> `queue_fn` (debrid_drive.queue).
Kodi-free: every outside piece is injected (search, the services pool, the chooser, the queue, the notice, the log), so host tests use doubles and never touch a site.

Nothing is resolved or unlocked here: a download only needs the torrent's hash and name. AllDebrid is asked later by debrid_drive.step, which fetches uncached torrents,
copies them to Drive in bounded pieces and keeps everything resumable. This module only decides WHAT to queue.

Log lines (`Kodi iOS own: download ...`) carry counts, qualities and class names, never a link, a token, a hash, a magnet or a release name.
Results: QUEUED, NO_SERVICE (the caller keeps today's route: Elementum's torrent gate and the peer prompt), NONE, FAILED, CANCELED.
"""
import os
import time
import device_words
import download_fallback
import own_pipeline
from reimagined_words import t

QUEUED, NO_SERVICE, NONE, FAILED, CANCELED = 'queued', 'no_service', 'none', 'failed', 'canceled'
SWITCH = 'Stream.OwnDownloads'            # skin setting (Settings > Streaming > Downloads (testing)); off until the owner has tried it on the phone


class Outcome(object):
    """kind is one of the five results. `jobs`: what was queued; `item`: the best row (NO_SERVICE) or the one queued (one episode);
    `quality`/`wanted`: the quality queued and the one asked for (they differ only when it had to be dropped); `missing`: season episodes with no source;
    `failed`: season episodes whose queueing raised."""
    def __init__(self, kind, jobs=None, item=None, quality='', wanted='', why='', missing=(), failed=()):
        self.kind, self.jobs, self.item, self.quality, self.wanted, self.why = kind, list(jobs or []), item, quality, wanted, why
        self.missing, self.failed = list(missing), list(failed)


def enabled(visible=None):
    import p2p_switch
    if not p2p_switch.windows():
        return True      # a phone has no engine: the app's own search is the only way to download
    import stream_quality
    return stream_quality.skin_on(SWITCH, visible)


def _hash(item):
    value = str(item.get('torrent_hash') or '').lower()
    return value if len(value) == 40 and all(c in '0123456789abcdef' for c in value) else ''


def downloadable(ranked):
    """Rows with a usable info-hash, in rank order. A row without one (a direct host link) cannot be queued as a torrent."""
    return [item for item in ranked if _hash(item)]


def pick_for(ranked, wanted, episode=False, film=None):
    """-> (item, bucket, dropped). The best row of the wanted quality; when it has none, the best row of any quality (dropped=True). The row is the one the quality card showed:
    for an episode a single file beats a season pack (stream_quality.model), so the file that downloads weighs what the box said."""
    rows = downloadable(ranked)
    if not rows:
        return None, '', False
    if wanted:
        mine = [i for i in rows if own_pipeline.bucket_of(i.get('quality')) == wanted]
        if mine:
            import stream_quality
            return next((i for i in mine if not stream_quality.is_pack(i, episode, film)), mine[0]), wanted, False
    return rows[0], own_pipeline.bucket_of(rows[0].get('quality')), bool(wanted)


def survey(request, search_fn, pool, cancel=None, log=None, fit=None, refused=None):
    """find + check + rank for one request -> (ranked, why). Same calls and order as own_pipeline.run, minus the resolving."""
    try:
        found, _ = own_pipeline.find(request, search_fn, cancel=cancel, log=log)
    except Exception as error:
        own_pipeline.line(log, 'download result=failed why=search_error:%s' % type(error).__name__)
        return [], 'search_error'
    if not found:
        return [], 'no_sources'
    ranked = own_pipeline.rank(own_pipeline.check(found, pool, log=log, refused=refused if refused is not None else own_pipeline.Refusals()),
                               episode=request.get('media_type') == 'episode', fit=fit, titles=own_pipeline.titles_of(request))
    own_pipeline.line(log, 'download rank rows=%d top=%s' % (len(ranked), ' | '.join('%s %s' % (i.get('cache'), i.get('quality')) for i in ranked[:3])))
    return ranked, ''


def _ask(choose, ranked, log):
    """-> a quality bucket, '' (Best match), own_pipeline.CANCEL, or own_pipeline.NOBODY (from peers only: p2p_offer)."""
    if not choose:
        return ''
    try:
        answer = choose(ranked)
    except Exception as error:
        own_pipeline.line(log, 'download quality card failed:%s' % type(error).__name__)
        return ''
    return answer if answer in (own_pipeline.CANCEL, own_pipeline.NOBODY) or answer in own_pipeline.BUCKETS else ''


def run(request, search_fn, pool, queue_fn, choose=None, cancel=None, clock=time.monotonic, log=None, fit=None, refused=None, note=None):
    """One movie or one episode. `queue_fn(item, request, quality)` -> the job (debrid_drive.queue); `choose(ranked)` as in own_pipeline.run;
    `note(title, text)` tells the person (notification center) when the best available quality was queued instead of the one asked for."""
    started = clock()
    ranked, why = survey(request, search_fn, pool, cancel=cancel, log=log, fit=fit, refused=refused)
    if why == 'search_error':
        return Outcome(FAILED, why=why)
    if not ranked:
        own_pipeline.line(log, 'download result=none why=no_sources took=%.1fs' % (clock() - started))
        return Outcome(NONE, why='no_sources')
    if not pool:
        own_pipeline.line(log, 'download result=no_service rows=%d' % len(ranked))
        return Outcome(NO_SERVICE, item=ranked[0])
    wanted = _ask(choose, ranked, log)
    if wanted == own_pipeline.CANCEL:
        own_pipeline.line(log, 'download result=canceled at=quality')
        return Outcome(CANCELED)
    if cancel and cancel():
        return Outcome(CANCELED)
    item, bucket, dropped = pick_for(ranked, wanted, (request or {}).get('media_type') == 'episode', request)
    if item is None:
        own_pipeline.line(log, 'download result=none why=no_torrent')
        return Outcome(NONE, why='no_torrent')
    try:
        job = queue_fn(download_fallback.with_alternates(ranked, item), request, '' if dropped else wanted)      # the next-best sources ride along: a dead one is replaced, not waited for
    except Exception as error:
        own_pipeline.line(log, 'download result=failed why=queue:%s' % type(error).__name__)
        return Outcome(FAILED, item=item, why='queue')
    if isinstance(job, dict) and job.get('status') == 'failed':      # it said so itself
        own_pipeline.line(log, 'download result=failed why=queue:%s' % job.get('error'))
        return Outcome(FAILED, item=item, why='told')
    if dropped and note:
        _tell(note, request, wanted, bucket)
    own_pipeline.line(log, 'download result=queued quality=%s%s took=%.1fs' % (bucket or '-', ' wanted=%s' % wanted if dropped else '', clock() - started))
    return Outcome(QUEUED, jobs=[job], item=item, quality=bucket, wanted=wanted)


def _tell(note, request, wanted, got):
    try:
        note(t('No %s version') % own_pipeline_label(wanted), t('%s: no real %s version was found, so %s was added instead.') % (
            request.get('show_title') or request.get('title') or t('This title'), own_pipeline_label(wanted), own_pipeline_label(got)))
    except Exception:
        pass


def season_summary(title, season, outcome):
    """(heading, text) for the one notice after a season: 'Show season 1' / '8 episodes queued in 1080p · not found yet: E03, E04'."""
    got = len(outcome.jobs)
    text = t('%d episode queued' if got == 1 else '%d episodes queued') % got
    if outcome.quality:
        text += t(' in %s') % own_pipeline_label(outcome.quality)
    if outcome.missing:
        text += t(' \u00b7 not found yet: ') + ', '.join('E%02d' % n for n in outcome.missing)
    if outcome.failed:
        text += t(' \u00b7 could not queue: ') + ', '.join('E%02d' % n for n in outcome.failed)
    return t('%s season %s') % (title, season), text


def own_pipeline_label(bucket):
    return {'4k': '4K', '1080p': '1080p', '720p': '720p', 'sd': 'SD'}.get(bucket, str(bucket or '').upper())


def season_cards(per_episode, usable=downloadable):
    """The season's four cards for the quality card: one synthetic row per quality, sized as the whole season (the best row of each episode added up), only
    counting episodes that have that quality. `per_episode` {episode: ranked}. Quality is offered when at least one episode has it; the row says how many (its `episodes`)."""
    import provider_fallback
    rows = {}
    for number, ranked in per_episode.items():
        seen = set()
        import stream_quality
        # one episode's own file first, a season pack only when that is all there is (the same pick as the episode card and the download)
        for item in sorted(usable(ranked), key=lambda i: stream_quality.is_pack(i, True)):
            bucket = own_pipeline.bucket_of(item.get('quality'))
            if bucket in seen:
                continue
            seen.add(bucket)
            row = rows.setdefault(bucket, {'row': dict(item), 'size': 0, 'episodes': 0})
            row['size'] += own_pipeline.size_gb(item)
            row['episodes'] += 1
    out = []
    for bucket, row in rows.items():
        # the size goes back in the unit size_gb() reads it in: a free hosted file's is GB already, and the card said "14364565979.0 GB" (PC, 2026-12-31)
        own = row['row'].get('provider') in provider_fallback.INDEPENDENT
        merged = dict(row['row'], quality=bucket, size=int(row['size'] * (1 << 30)) if own else row['size'], episodes=row['episodes'])
        out.append(merged)
    return own_pipeline.rank(out)


SURVEY_WORKERS = 3          # episodes searched at the same time for a season download


def run_season(requests, search_fn, pool, queue_fn, choose=None, skip=(), cancel=None, clock=time.monotonic, log=None, fit=None, refused=None, note=None, progress=None,
               source=None):
    """A whole season, one quality for all (owner: "ensure the season picker is the same"). `requests` {episode number: request}; `skip` episodes already on Drive or
    queued. The search runs once per wanted episode, the card is asked ONCE with the season's totals, then each episode gets the best row of that quality (or the best
    available, noted once). `progress(done, total)` is called after each episode. Episodes with no source are listed in `missing`, never silently dropped.
    `source`: where the files come from when it is not the torrent search (hosted_download.Season)."""
    started = clock()
    wanted_eps = [n for n in sorted(requests) if n not in set(skip)]
    if not wanted_eps:
        return Outcome(NONE, why='nothing_to_do')
    per_episode, missing = {}, []
    from concurrent.futures import ThreadPoolExecutor
    state = {'done': 0}

    def look(number):
        if cancel and cancel():
            return number, None
        ranked = source.look(requests[number]) if source else survey(requests[number], search_fn, pool, cancel=cancel, log=log, fit=fit, refused=refused)[0]
        state['done'] += 1
        if progress:
            progress(state['done'], len(wanted_eps))
        return number, ranked
    # Build 1081: ten episodes searched one after another took 60 s before the card could ask. SURVEY_WORKERS at a time (the scraper pool already sizes itself to the
    # threads the phone can still start), the answers read back in episode order.
    with ThreadPoolExecutor(max_workers=max(1, min(source.workers if source else SURVEY_WORKERS, len(wanted_eps)))) as workers:
        found = list(workers.map(look, wanted_eps))
    if cancel and cancel():
        return Outcome(CANCELED)
    usable, pick, ready = (source.usable, source.pick, source.ready) if source else (downloadable, pick_for, download_fallback.with_alternates)
    for number, ranked in found:
        if ranked and usable(ranked):
            per_episode[number] = ranked
        else:
            missing.append(number)
    if not per_episode:
        own_pipeline.line(log, 'download season result=none episodes=%d' % len(wanted_eps))
        return Outcome(NONE, why='no_sources', missing=missing)
    if not pool and not source:
        first = per_episode[min(per_episode)]
        return Outcome(NO_SERVICE, item=first[0], missing=missing)
    cards = season_cards(per_episode, usable)
    wanted = _ask(choose, cards, log)
    if wanted == own_pipeline.CANCEL:
        own_pipeline.line(log, 'download season result=canceled at=quality')
        return Outcome(CANCELED)
    jobs, failed, other, told = [], [], 0, False
    for number in sorted(per_episode):
        if cancel and cancel():
            break
        item, bucket, dropped = pick(per_episode[number], wanted, True)
        if item is None:
            missing.append(number)
            continue
        other += 1 if dropped else 0
        try:
            job = queue_fn(ready(per_episode[number], item), requests[number], '' if dropped else wanted)
            if isinstance(job, dict) and job.get('status') == 'failed':
                told = True
                raise OSError('not queued')
            jobs.append(job)
        except Exception as error:
            own_pipeline.line(log, 'download season episode failed why=queue:%s' % type(error).__name__)
            failed.append(number)
    if other and note:
        _tell(note, requests[min(per_episode)], wanted, t('another quality'))
    own_pipeline.line(log, 'download season result=queued jobs=%d missing=%d failed=%d quality=%s took=%.1fs' % (len(jobs), len(missing), len(failed), wanted or '-', clock() - started))
    kind = QUEUED if jobs else FAILED
    return Outcome(kind, jobs=jobs, quality=wanted, wanted=wanted, missing=sorted(missing), failed=failed, why='' if jobs else 'told' if told else 'queue')


# ---- the phone glue --------------------------------------------------------------------------------------------------------------------------------

def state_dir(profile):
    """The add-on's own data folder (`<profile>/addon_data/service.kodi.ios.bootstrap`), where download_route.json, premiumize.token, pc-downloads.json and pm-transfers.json live. The caller
    hands over Kodi's profile folder, so the routing read the wrong folder on a real install (Version 1.1 beta, 2026-12-22: a download with Premiumize cloud chosen went to Google Drive).
    A folder without that sub-folder (a host test's temporary one) is used as it is."""
    try:
        inner = os.path.join(str(profile), 'addon_data', 'service.kodi.ios.bootstrap')
        return inner if os.path.isdir(inner) else profile
    except Exception:
        return profile


def make_queue(profile, notice=None, queue=None, paused=None, route=None):
    """-> queue_fn(item, request, quality) for debrid_drive.queue. Download only (no "download and watch" question: the card is the one tap). The job is named for the
    show and filed by its season and episode from the request, never guessed from the release name, so an episode never lands under Movies and is never copied twice
    (debrid_drive._queue already refuses a second job for the same torrent or the same episode). `notice(status, text)` goes to the notification center."""
    def queue_fn(item, request, quality, deps_request=None):
        import debrid_drive
        kind = 'movie' if request.get('media_type') == 'movie' else 'episode'
        title = (request.get('title') if kind == 'movie' else request.get('show_title') or request.get('title')) or ''
        season = str('' if request.get('season') is None else request['season']) if kind == 'episode' else ''
        episode = str(request.get('episode') or '') if kind == 'episode' else ''
        torrent = {'id': _hash(item), 'name': str(item.get('name') or title)}
        alts = item.get('alternates')           # the next-best sources (download_fallback): kept on the job, tried when this one fails or stands still
        where = _destination(state_dir(profile), queue, route, kind)
        if where == 'premiumize':
            return _to_premiumize(state_dir(profile), torrent, kind, title, season, episode, notice, deps_request, service='Premiumize', alternates=alts)
        if where == 'pc':
            return _to_pc(state_dir(profile), item, request, kind, title, season, episode, notice, service=service_name(item, state_dir(profile)))
        # The service that said "cached" fetches it (instant there), and the magnet this job adds is removed once the file is on Drive (DEC-103).
        prefer = {'debrid': 'debrid', 'alldebrid': 'debrid', 'torbox': 'torbox', 'realdebrid': 'realdebrid', 'premiumize': 'premiumize'}.get(item.get('cache_service') or '', '') if item.get('cache') == 'cached' else ''
        extra = {'alternates': alts} if isinstance(alts, list) else {}
        job = (queue or debrid_drive.queue)(profile, torrent, kind, title, season, episode, watch=False,
                                            show_tmdb=(request.get('tmdb') if kind == 'episode' else None), quality=quality or '',
                                            prefer=prefer, cleanup=True, **extra)
        if notice:
            held = False
            try:
                held = bool(paused()) if paused else False
            except Exception:
                held = False
            label = '%s%s' % (title, ' · S%02d E%02d' % (int(season), int(episode)) if season.isdigit() and episode.isdigit() else '')
            notice(t('Queued · uploads paused') if held else t('Queued for Google Drive'), '%s · %s' % (label, t('Resume uploads in Library status to start') if held else t('AllDebrid → Drive → Prepare')))
        return job
    return queue_fn


def _destination(profile, queue, route, kind='movie'):
    """'pc', 'premiumize' or 'drive': where this download goes (download_route.py: the single choice, or the one for its kind with Advanced: per type). A test that passes its own queue is never routed."""
    if route is not None:
        try:
            return route(kind)
        except TypeError:
            return route()
    if queue is not None:
        return 'drive'
    try:
        import download_route
        return download_route.for_kind(profile, kind, download_route.drive_signed(), download_route.premiumize_signed(profile), download_route.pc_available()) or 'drive'
    except Exception:
        return 'drive'


def service_name(item, profile=None):
    """The debrid service a release comes from, for the Transfers page ('Real-Debrid'): the one that said it is cached, else the one in use when it was queued ('' for none)."""
    word = str((item or {}).get('cache_service') or '').lower()
    if not word:
        try:
            import debrid_choice
            word = debrid_choice.read(profile)
        except Exception:
            word = ''
    return {'debrid': 'AllDebrid', 'alldebrid': 'AllDebrid', 'torbox': 'TorBox', 'realdebrid': 'Real-Debrid', 'premiumize': 'Premiumize'}.get(word, '')


def _to_pc(profile, item, request, kind, title, season, episode, notice, service='', instead=''):
    """The job for a download to This PC (Windows): `instead`: why it is saved here although another place was chosen. Kept in pc-downloads.json; the service fetches the direct link and saves it into Videos\\Kodi Downloads (pc_downloads.py)."""
    import pc_downloads
    try:
        job = pc_downloads.add(profile, item, request, kind, title, season, episode, service=service)
    except OSError:      # the list could not be saved (a full disk): never called queued
        if notice:
            notice(t(device_words.here("Couldn't save to this PC")), '%s: %s' % (title, t(device_words.here('Not enough free space on this PC.'))))
        return {'status': 'failed', 'destination': 'pc', 'error': 'list'}
    if notice:
        label = '%s%s' % (title, ' \u00b7 S%02d E%02d' % (int(season), int(episode)) if str(season).isdigit() and str(episode).isdigit() else '')
        if not job.get('duplicate'):
            notice(t(device_words.here('Saving to This PC')), '%s \u00b7 %s' % (label, instead) if instead else t('%s \u00b7 It is in Library when it finishes') % label)
        elif job.get('status') == 'done':       # never a silent "queued": the card said yes, so say that it is already here
            notice(t(device_words.here('Already on this PC')), t('%s \u00b7 It is in Library') % label)
        else:
            notice(t('Already in the list'), t('%s \u00b7 It is saving now' if job.get('status') == 'working' else '%s \u00b7 It is waiting its turn') % label)
    return dict(job, status=job.get('status', 'queued'))


def _to_premiumize(profile, torrent, kind, title, season, episode, notice, request=None, service='Premiumize', alternates=None):
    """The job for a download sent to Premiumize cloud: Premiumize fetches it itself. A failure is said in plain words and ends this download (it is never quietly done another way)."""
    import premiumize_cloud
    label = '%s%s' % (title, ' \u00b7 S%02d E%02d' % (int(season), int(episode)) if str(season).isdigit() and str(episode).isdigit() else '')
    try:
        job = premiumize_cloud.send(profile, torrent['id'], kind, title, request)
    except Exception as error:
        if notice:
            head, text = premiumize_cloud.say(error)
            notice(head, '%s: %s' % (label, text))
        return {'status': 'failed', 'destination': 'premiumize', 'error': type(error).__name__}
    try:      # remember it so its progress shows in the download list (premiumize_transfers.py)
        import premiumize_transfers
        premiumize_transfers.add(profile, job.get('transfer'), kind, title, season, episode, digest=torrent.get('id', ''), service=service,
                                    alternates=alternates, name=torrent.get('name', ''))
    except Exception:
        pass
    if notice:
        notice(t('Sent to Premiumize cloud'), t('%s \u00b7 Premiumize fetches it, then it is in Library') % label)
    return job


def _services(deps):
    if 'pool' in deps:
        return deps['pool']
    import debrid_pick
    import debrid_token
    pool = debrid_pick.services(alldebrid_token=debrid_token.get())
    if not pool and _destination(None, None, None) == 'premiumize':      # downloads go to Premiumize cloud and no streaming service is on: Premiumize itself looks the sources up
        pool = [service for service in debrid_pick.services(alldebrid_token=debrid_token.get(), choose=False) if service.name == 'premiumize']
    return pool


def _search(deps, pool=()):
    """`pool`: the debrid services these sources are for. With one, the search is a debrid search and does not need P2P (torrent_gate.py)."""
    if 'search' in deps:
        return deps['search']
    import independent_sites
    search = lambda request, cancel=None, timeout=0: independent_sites.search_all(request, cancel=cancel, timeout=timeout, patient=True)      # every site is waited for
    if pool:
        import torrent_gate
        return torrent_gate.for_debrid(search)
    return search


def _closed(deps, pool):
    """True when nobody debrid is to get these sources, the torrent search is behind a closed gate and the card has said so (torrent_gate.py)."""
    if pool or 'search' in deps:
        return False
    import torrent_gate
    return not torrent_gate.ask(log=lambda text: own_pipeline.line(deps.get('log'), text))


def _profile(deps):
    if 'profile' in deps:
        return deps['profile']
    import own_play
    return own_play.profile_dir()


def _notice(deps):
    if 'notice' in deps:
        return deps['notice']
    import notices
    return lambda status, text: notices.note('download', status, text)


def _chooser(values, deps, keep=True, verb='download'):
    """The one card, opened at once (the tap is answered before anything is searched): (choose, closer, state)."""
    if 'chooser' in deps:
        return deps['chooser']
    import own_play
    chooser = own_play.make_chooser(values, lambda: deps.get('fit'), None, deps.get('log'), verb=verb, keep=keep)
    chooser[2]['begin']()
    return chooser


def _free_route(profile):
    """Nobody is signed in and P2P is off: what is downloaded is a free hosted file, always saved on this device."""
    try:
        import free_http
        return free_http.route(profile) == 'free'
    except Exception:      # noqa: BLE001
        return False


def _no_folder(deps, kind):
    """True when this download would be saved on this device and its folder cannot be used: said at once, before a card opens or anything is searched."""
    if 'folder' not in deps and any(name in deps for name in ('search', 'hosted', 'chooser', 'request')):      # a test's own route never touches this device's folder
        return False
    try:
        profile = _profile(deps)
        if _destination(profile, None, None, kind) != 'pc' and not _free_route(profile):
            return False
        import folder_check
        import pc_downloads
        state, folder = deps['folder']() or ('', '') if 'folder' in deps else tuple(reversed(pc_downloads.usable_folder(ask=True)))
        if not state:
            return False
        own_pipeline.line(deps.get('log'), 'download result=not_searched why=folder:%s' % state)
        head, text = t(device_words.here("Couldn't save to this PC")), folder_check.words(state, folder)
        if 'say' in deps:
            deps['say'](head, text)
        else:
            import win_dialogs
            import xbmcgui
            win_dialogs.wrap(xbmcgui.Dialog()).ok(head, text)
        return True
    except Exception as error:      # noqa: BLE001 - the queue looks again before it fetches anything
        own_pipeline.line(deps.get('log'), 'download folder: not looked at (%s)' % type(error).__name__)
        return False


def start_one(values, deps=None):
    """One movie or episode from the Download button (download.py). `values`: type (movie|episode), title, year, tmdb, season, episode.
    -> True when this route handled it (queued, or the person cancelled); False to carry on with Elementum's route as before (no service signed in, nothing found, an error)."""
    deps = dict(deps or {})
    log = deps.get('log')
    if _no_folder(deps, 'movie' if values.get('type') == 'movie' else 'episode'):
        return True
    try:
        choose, close, how = _chooser(values, deps)
    except Exception as error:
        own_pipeline.line(log, 'download card: not opened (%s)' % type(error).__name__)
        choose, close, how = None, (lambda: None), {'sheet': None}
    try:
        import own_play
        request = deps['request'] if 'request' in deps else own_pipeline.request_from_params(
            values, enrich=own_play.tv_details if values.get('type') == 'episode' else None, offset=own_play.season_offset)
        if request is None:
            own_pipeline.line(log, 'download result=unsupported')
            return False
        try:                      # the poster travels with the job, so Transfers shows the title's own picture (a saved file; nothing is fetched here)
            request['poster'] = str((own_play.page_art(values, cached_only=True)[0] or {}).get('poster') or '')
        except Exception:
            request['poster'] = ''
        stop = deps.get('cancel') or (lambda: False)

        def cancel():
            sheet = how.get('sheet')
            return bool(stop() or (sheet is not None and getattr(sheet, 'cancelled', lambda: False)()))
        pool = _services(deps)
        if not pool and ('hosted' in deps or 'search' not in deps):      # nobody signed in: free hosted files, the whole route with P2P off, or what is left when peers had nothing
            import hosted_download
            if hosted_download.start(values, request, choose, how, cancel, deps, _profile(deps), _notice(deps)):
                return True
            if os.name != 'nt' or hosted_download.searched(_profile(deps)):      # no peers to turn to (a phone, or P2P is off): the card says that nothing was found
                return _no_sources(how, values, deps, cancel)
        if _closed(deps, pool):
            own_pipeline.line(log, 'download result=not_searched why=gate')
            return True
        outcome = run(request, _search(deps, pool), pool, make_queue(_profile(deps), notice=_notice(deps), paused=deps.get('paused')),
                      choose=choose, cancel=cancel, log=log, fit=deps.get('fit'), note=lambda title, text: _notice(deps)(title, text))
        if outcome.kind == NONE and pool:
            return _no_sources(how, values, deps, cancel)
    except Exception as error:
        own_pipeline.line(log, 'download result=failed why=error:%s' % type(error).__name__)
        return False
    finally:
        close()
    return outcome.kind in (QUEUED, CANCELED) or outcome.why == 'told'


def hosted_or(values, deps, otherwise):
    """Peers had nothing for this title: a free hosted file, with its own card, else `otherwise()` says what was said before."""
    import hosted_download
    import own_play
    close = lambda: None
    try:
        choose, close, how = _chooser(values, deps)
        request = own_pipeline.request_from_params(values, enrich=own_play.tv_details if values.get('type') == 'episode' else None, offset=own_play.season_offset)
        stop = deps.get('cancel') or (lambda: False)
        cancel = lambda: bool(stop() or (how.get('sheet') is not None and getattr(how['sheet'], 'cancelled', lambda: False)()))
        if request is not None and hosted_download.start(values, request, choose, how, cancel, deps, _profile(deps), _notice(deps)):
            return True
    except Exception as error:
        own_pipeline.line(deps.get('log'), 'download hosted: not asked (%s)' % type(error).__name__)
    finally:
        close()
    return otherwise()


def _no_internet(sheet, values, deps):
    """Phones (board mobile-17): nothing was found because there is no internet -> True when the card said so."""
    try:
        import p2p_cards
        import why_not
        if 'search' in deps and 'offline' not in deps or not (deps.get('offline') or why_not.offline)():      # a test's search says nothing about the internet
            return False
        again = deps.get('again') or (lambda: start_one(values))
        tapped = []
        why_not.say('offline', {}, values, sheet, deps.get('last_ops') or p2p_cards.Last(), again=lambda: tapped.append(1))
        if tapped:
            sheet.close()
            again()
        return True
    except Exception as error:
        own_pipeline.line(deps.get('log'), 'download card: why not said (%s)' % type(error).__name__)
        return False


def _no_sources(how, values, deps, cancel):
    """Nothing was found for the title and a service IS signed in: the quality card (already open, as for streaming) shows all four qualities as 'Not found' and waits for Close; it is
    never the 'Sign in to AllDebrid or TorBox' box (that one is only for no service). With no card (Auto select) a notice says so. True: this route handled it."""
    sheet = how.get('sheet')
    if sheet is not None and not cancel() and os.name != 'nt' and _no_internet(sheet, values, deps):
        return True
    if sheet is not None and not cancel():
        try:
            sheet.end('none')
            sheet.wait_closed()
        except Exception as error:
            own_pipeline.line(deps.get('log'), 'download card: could not say no sources (%s)' % type(error).__name__)
    elif sheet is None:
        try:
            _notice(deps)(t('No sources found'), '%s: %s' % (values.get('title') or t('This title'), t('Nothing matched this title right now. Try again later.')))      # peers, a service or hosted files alike
        except Exception:
            pass
    return True


def quiet_one(values, profile, excluded=(), prefer=(), lower=(), log=None, cancel=None, deps=None):
    """One episode queued with the debrid service and nothing on screen (the automatic download of a followed show on a phone, which has no engine to search with).
    `excluded`: release names never taken again; `prefer` first and `lower` last among the rest. -> True only when it was queued."""
    deps = dict(deps or {})
    import own_play
    request = deps['request'] if 'request' in deps else own_pipeline.request_from_params(values, enrich=own_play.tv_details, offset=own_play.season_offset)
    pool = _services(deps)
    if request is None or not pool:
        return False
    ranked, why = survey(request, _search(deps, pool), pool, cancel=cancel, log=log, fit=deps.get('fit'))
    low = lambda item: str(item.get('name') or '').lower()
    never, first, last = ({str(n).lower() for n in names} for names in (excluded, prefer, lower))
    rows = [item for item in downloadable(ranked) if low(item) not in never]
    rows.sort(key=lambda item: (low(item) in last, low(item) not in first))      # stable: the ranking stays the order within each group
    if not rows or (cancel and cancel()):
        return False
    queue = deps.get('queue_fn') or make_queue(profile, notice=_notice(deps))
    job = queue(download_fallback.with_alternates(rows, rows[0]), dict(request, auto=True), '')      # auto: on a phone it waits for Wi-Fi (pc_downloads.for_wifi)
    return bool(job) and not (isinstance(job, dict) and job.get('status') == 'failed')


def season_requests(values, numbers, deps=None, workers=4):
    """{episode: request} for the wanted episodes. The offset (episodes before the season) is read once; TMDb's per-episode details run in a few short-lived threads."""
    deps = dict(deps or {})
    import own_play
    if 'request_for' in deps:
        make = deps['request_for']
    else:
        try:
            base = own_play.season_offset({'tmdb': values.get('tmdb'), 'season': values.get('season')})
        except Exception:
            base = None

        def make(number):
            return own_pipeline.request_from_params(dict(values, type='episode', episode=str(number)), enrich=own_play.tv_details, offset=(lambda exp: base))
    out = {}
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=max(1, min(workers, len(numbers) or 1))) as pool:
        for number, request in zip(numbers, pool.map(lambda n: _safe(make, n), numbers)):
            if request is not None:
                out[number] = request
    return out


def _safe(make, number):
    try:
        return make(number)
    except Exception:
        return None


def start_season(values, numbers, owned=(), deps=None):
    """A whole season from the seasons page (download.py), one quality for every aired episode in `numbers` that is not in `owned`. -> True when handled, False to carry on
    with Elementum's season route."""
    given, deps = deps, dict(deps or {})
    deps.setdefault('again', lambda: start_season(values, numbers, owned, given))      # Try again on the no-internet card: the same episodes (start_one knows no season)
    log = deps.get('log')
    if _no_folder(deps, 'episode'):
        return True
    try:
        choose, close, how = _chooser(values, deps, keep=False)      # a season is always asked: the quality kept from streaming one episode must not queue ten
    except Exception as error:
        own_pipeline.line(log, 'download card: not opened (%s)' % type(error).__name__)
        choose, close, how = None, (lambda: None), {'sheet': None}
    try:
        wanted = [n for n in numbers if n not in set(owned)]
        requests = season_requests(values, wanted, deps)
        stop = deps.get('cancel') or (lambda: False)

        def cancel():
            sheet = how.get('sheet')
            return bool(stop() or (sheet is not None and getattr(sheet, 'cancelled', lambda: False)()))
        notice = _notice(deps)
        def progress(done, total):
            if deps.get('progress'):
                deps['progress'](done, total)
            sheet = how.get('sheet')
            if sheet is not None and getattr(sheet, 'set_sub', None):
                try:       # the card's line under the title says where the search is: ten episodes take a while
                    sheet.set_sub(t('Season %s \u00b7 Searching %d of %d') % (values.get('season'), done, total))
                except Exception:
                    pass
        progress(0, len(requests))
        pool = _services(deps)
        source, more = None, ''
        if not pool:      # nobody signed in and P2P off: free hosted files, episode by episode
            import hosted_download
            if 'hosted' in deps or ('search' not in deps and hosted_download.first(_profile(deps))):
                source = hosted_download.Season(cancel, deps, _profile(deps))
        if source:
            outcome = run_season(requests, None, pool, source.queue, choose=choose, cancel=cancel, log=log, fit=deps.get('fit'), note=notice, progress=progress, source=source)
            if outcome.kind == NONE:
                own_pipeline.line(log, 'download season hosted result=none')
                if os.name != 'nt' or hosted_download.searched(_profile(deps)):      # as for one film: the card says that nothing was found, and nothing about P2P
                    return _no_sources(how, values, deps, cancel)
                source = None
            else:
                more = source.instead()
        if not source and _closed(deps, pool):
            own_pipeline.line(log, 'download season result=not_searched why=gate')
            return True
        outcome = outcome if source else run_season(requests, _search(deps, pool), pool, make_queue(_profile(deps), notice=None), choose=choose, cancel=cancel, log=log,
                             fit=deps.get('fit'), note=notice, progress=progress)
        if outcome.kind == NONE and pool:
            return _no_sources(how, values, deps, cancel)
        if outcome.kind == QUEUED or outcome.why == 'told':
            heading, text = season_summary(values.get('title') or t('Season'), values.get('season'), outcome)
            notice(heading, text + more)       # one notice for the whole season, not one per episode
    except Exception as error:
        own_pipeline.line(log, 'download season result=failed why=error:%s' % type(error).__name__)
        return False
    finally:
        close()
    return outcome.kind in (QUEUED, CANCELED) or outcome.why == 'told'
