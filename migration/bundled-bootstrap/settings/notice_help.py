"""What a notification means and what can be done about it (DEC-046, docs/design/notification-detail-mockups.html).

explain(item) turns a stored notice ({'kind', 'title', 'text', 'action'}) into the sheet's plain parts:
  {'title', 'line', 'happened', 'safe', 'good', 'fixes': [(label, sub, action)], 'facts': [(label, value)]}
'title' and 'line' are also the Notifications list row (two lines each, never cut to "…": owner, DEC-046). 'fixes[0]'
is the primary capsule and the list row's Fix button. An action is a key notifications.py runs (FIX_ACTIONS) or the
notice's own builtin ('notice'). Unknown problems get the H2 shape: plain words, Share the log.
Pure: no Kodi calls, so every entry is host-tested.
"""
import re
from reimagined_words import day_month, english, say, t

FIX_ACTIONS = {
    'library_status': 'RunScript(service.kodi.ios.bootstrap,library_status)',
    'library_files': 'RunScript(service.kodi.ios.bootstrap,library_manager)',
    'problems': 'RunScript(service.kodi.ios.bootstrap,copy_problems)',
    'accounts': 'RunScript(service.kodi.ios.bootstrap,accounts_page)',
    'alldebrid_again': 'RunScript(service.kodi.ios.bootstrap,debrid_signin_page,again)',
    'share_log': 'RunScript(service.kodi.ios.bootstrap,export_logs)',
    'setup': 'RunScript(service.kodi.ios.bootstrap,recover)',
    'upscale': 'RunScript(service.kodi.ios.bootstrap,upscale_settings)',
    'addon_updates': 'RunScript(service.kodi.ios.bootstrap,addon_updates)',
    'retry_copies': '',      # notifications.py: debrid_drive.retry_failed
}


def _video(text):
    """'Naruto Shippuuden · S1 E16' from 'Naruto Shippuuden · S1 E16: This file has …'."""
    head = str(text or '').split(': ', 1)
    if len(head) == 2 and re.match(r'E\d+(?:, E\d+)*(?: \u00b7 |$)', head[1]):      # "2 episodes queued in 1080p · not found yet: E02, E03" names no video: the row said only "E02, E03"
        return ''
    return head[0] if len(head) == 2 and len(head[0]) < 80 else ''


# (pattern on 'title: text', builder(item, video) -> dict). First match wins.
def _kept_tracks(item, video):
    return {'title': t("Couldn't prepare %s") % (video or t('this video')),
            'line': t("It has a track an MP4 can't keep"),
            'happened': t('This file has DVD picture subtitles or a second video track an MP4 can\'t keep, so it couldn\'t be made '
                        'ready for AirPlay.'),
            'safe': t('Nothing was lost: the original is on Google Drive and plays in Kodi.'),
            'fixes': [(t('Find Another Version'), t("In the show's page: ••• › Pick Better Versions"), 'library_files'),
                      (t('Open Library status'), t('See this video and what waits'), 'library_status')]}


def _prep_problem(item, video):
    return {'title': t("Couldn't prepare %s") % (video or t('a video')),
            'line': t('It will try again by itself'),
            'happened': t('Getting this video ready for Kodi and AirPlay stopped: %s.') % _plain(item.get('text')),
            'safe': t('Nothing was lost: the original is on Google Drive and plays in Kodi.'),
            'fixes': [(t('Open Library status'), t('Try it again, or keep it as it is'), 'library_status')]}


def _copy_problem(item, video):
    text = str(item.get('text') or '')
    import copy_errors
    if copy_errors.is_terminal(text):
        return {'title': t("Couldn't copy %s") % video if video else t("Couldn't download to Google Drive"),
                'line': t('This copy needs your attention'), 'warn': True,
                'happened': t('The copy stopped: %s.') % _plain(text),
                'banner': ('red', t('Needs you'), t('This copy stopped and will not carry on by itself.')),
                'safe': t('No unverified copy replaced the original.'),
                'fixes': [(t('Open Download problems'), t('See the reason and choose what to do'), 'problems')]}
    blocked = re.search(r'(?i)blocked|sign-?in|unauthor|401|403', text)
    busy = re.search(r'(?i)busy|503|502|timed out|network|connection', text)
    # ISSUE-277: "is waiting" only when it really waits (busy or blocked); a copy that ended says it couldn't be copied.
    out = {'title': (t('%s is waiting') % video) if video and (blocked or busy) else (t("Couldn't copy %s") % video) if video
           else t("Couldn't download to Google Drive"),
           'line': t('AllDebrid blocked the sign-in') if blocked else t('AllDebrid was busy') if busy else t('It stopped; see why'),
           'happened': (t('AllDebrid blocked the sign-in from this network. Copies wait and carry on by themselves once it lets '
                        'them in.')) if blocked else (t('AllDebrid or the connection was busy. Copies wait and carry on by '
                                                     'themselves.')) if busy else t('The copy to Google Drive stopped: %s.') % _plain(text),
           'warn': bool(blocked or busy),
           'banner': ('orange', t('Waiting, not stopped'), t('It tries again by itself; nothing needs doing unless it keeps waiting.')) if (blocked or busy) else ('red', t('Needs you'), t('The copy stopped.')),
           'fixes': [(t('Open Download problems'), t('Everything that stopped, in one place'), 'problems'),
                     (t('Retry now'), t('Try the copy again straight away'), 'retry_copies')]}
    if blocked:
        out['fixes'].insert(0, (t('Sign in to AllDebrid again'), t('A new code, or open the e-mail AllDebrid sent'), 'alldebrid_again'))
    return out


def _fetching(item, video):
    """ISSUE-277 (owner screenshot, build 430): "AllDebrid is fetching it" is news, not a failure. It opened as "Couldn't
    download to Google Drive · The copy to Google Drive stopped" because the copy-problem rule matched the word AllDebrid."""
    what = str(item.get('text') or '').strip() or t('this video')
    return {'title': t('AllDebrid is fetching %s') % what, 'line': t('The copy starts once AllDebrid has it'),
            'happened': t("AllDebrid didn't have this version stored, so it is downloading it first. The copy to Google Drive "
                        "starts by itself once it has it. If nobody shares this version, it moves to Download problems so you "
                        "can pick another one."),
            'safe': t('Nothing else waits for it: the next episodes copy in the meantime.'),
            'fixes': [(t('Open Library status'), t('See what is copying and what waits'), 'library_status')]}


def _saved(item, video):
    return {'title': str(item.get('title') or t('Saved to Google Drive')), 'line': str(item.get('text') or ''), 'good': True,
            'banner': ('green', t('Done'), t('It is on Google Drive and ready to watch.')),
            'happened': str(item.get('text') or ''),
            'fixes': [(t('Open Library'), t('See it in your Library'), 'library_files')]}


def _setup_problem(item, video):
    return {'title': t('Setup and repair stopped'), 'line': t('Run it again or share the log'),
            'happened': t('The automatic setup that checks add-ons and settings stopped before it finished, and it didn\'t say why.'),
            'safe': t('Everything that was already set up still works.'),
            'fixes': [(t('Run Setup Again'), t('Checks add-ons and settings now'), 'setup'),
                      (t('Share the log'), t('Send it to whoever helps you with the app'), 'share_log')]}


def _trakt(item, video):
    return {'title': t('Trakt connected'), 'line': t('Your Trakt lists can fill Home'), 'good': True,
            'happened': t('TMDb Helper signed in to Trakt. Your Trakt lists and "Because you watched" rows can now fill Home.'),
            'fixes': [(t('Open Accounts'), t("See every service you're signed in to"), 'accounts')]}


def _drive_signin(item, video):
    return {'title': t('Sign in to Google Drive again'), 'line': t('Copies and preparation wait for it'),
            'happened': t('Google Drive refused the saved sign-in. Copies, uploads and preparation wait until you sign in again.'),
            'safe': t('Nothing was lost: everything carries on from where it stopped.'),
            'banner': ('red', t('Needs you'), t('Copies and preparation are paused until you sign in.')),
            'fixes': [(t('Open Accounts'), t('Sign in to Google Drive'), 'accounts')]}


def _kept_as_is(item, video):
    v = _video(item.get('text')) or str(item.get('text') or '').split(' still plays')[0]
    return {'title': t('%s is kept as it is') % v if v else t('Kept as it is'), 'line': t('It still plays in Kodi'),
            'happened': str(item.get('text') or ''), 'safe': t('Nothing was lost.'),
            'fixes': [(t('Find Another Version'), t("In the show's page: ••• › Pick Better Versions"), 'library_files')]}


def _upscale_ready(item, video):
    return {'title': t('AI Upscale copy ready'), 'line': str(item.get('text') or ''), 'good': True,
            'banner': ('green', t('Done'), t('The upscaled copy is ready.')),
            'happened': t('%s now plays on the TV from its upscaled copy.') % (str(item.get('text') or t('This video'))),
            'fixes': [(t('Open AI Upscale'), t('See what is made and what waits'), 'upscale')]}


def _quality_choice(item, video):
    """DEC-049 board A: one notice per season when the chosen quality does not exist; Choose opens board B."""
    return {'title': str(item.get('title') or t('Choose a version')), 'line': str(item.get('text') or ''), 'warn': True,
            'happened': t('No version of this season is really the quality you chose, so nothing was downloaded for it yet.'),
            'safe': t('Nothing was downloaded at a lower quality without asking you.'),
            'fixes': [(t('Choose'), t('Use the best, pick another version, or keep looking'), 'notice')]}


def _uploaded(item, video):
    return {'title': t('Uploaded to Google Drive'), 'line': str(item.get('text') or ''), 'good': True,
            'banner': ('green', t('Done'), t('It is in Kodi Downloads and ready to watch.')),
            'happened': str(item.get('text') or t('New videos were copied to Google Drive.')),
            'fixes': [(t('Open Library status'), t('See what arrived and what waits'), 'library_status')]}


def _elementum_toast(item, video):
    return {'title': 'Elementum', 'line': t('Nothing found for that search'),
            'happened': t('Elementum looked for a match in its sources and found nothing for the last search.'),
            'list': (t('WHAT YOU CAN TRY'), [(t('Search again in a minute'), t('New releases often appear later'), ''), (t('Pick another version'), t('Choose a version lists what else exists'), '')]),
            'fixes': [(t('Open Download problems'), t('Everything that stopped, in one place'), 'problems')]}


def _duplicates(item, video):
    n = re.search(r'(?i)removed (\d+) duplicate sources?', '%s %s' % (item.get('title', ''), item.get('text', '')))
    count = int(n.group(1)) if n else 0
    return {'title': str(item.get('title') or ''), 'line': t('Removed %d duplicate source from the list' if count == 1 else 'Removed %d duplicate sources from the list') % count, 'good': True,
            'happened': t('While looking for sources, %d repeated link was removed from the list. Nothing is wrong and nothing was lost.' if count == 1 else 'While looking for sources, %d repeated links were removed from the list. Nothing is wrong and nothing was lost.') % count}


def _app_update(item, video):
    build = re.search(r'(?i)build\s*(\d+)', str(item.get('title') or ''))
    label = t('Update available: build %s') % build.group(1) if build else t('Update available')
    mine = int(item.get('installed') or 0)
    out = {'title': label, 'line': t('Tap to see what is new and install it'),
           'happened': (t('Build %s is ready to download.') % build.group(1) if build else t('A newer build is ready to download.')) + (t(' You have build %d.') % mine if mine else ''),
           'fixes': [(t('Update now'), t('Download it to the Files app'), 'notice')]}
    notes = [str(n) for n in (item.get('notes') or []) if str(n).strip()][:4]
    if notes:
        out['list'] = (t('WHAT IS NEW'), [(n, '', '') for n in notes])
    return out


def _addon_updates(item, video):
    count = int(item.get('folded') or 1)
    return {'title': t('%d add-on updates') % count if count > 1 else t('Add-on update'), 'line': t('Newer versions are available'),
            'happened': t('Newer versions of %s are available. Updating keeps them working with the sources they read.') % (t('%d add-ons') % count if count > 1 else t('an add-on')),
            'fixes': [(t('Open Add-on updates'), t('See them and install them'), 'addon_updates')]}


RULES = (
    (r'(?i)^elementum:\s*not found', _elementum_toast),
    (r'(?i)removed \d+ duplicate sources?', _duplicates),
    (r'(?i)^add-?ons?:\s*add-?on updates?', _addon_updates),
    (r'(?i)^.*is available: tap to update|\(build \d+\) is available', _app_update),
    (r'(?i)^uploaded to google drive', _uploaded),
    (r'(?i)^no real .* for season', _quality_choice),
    (r'tracks MP4 cannot preserve|MP4 can.t keep', _kept_tracks),
    (r'(?i)^kept as it is', _kept_as_is),
    (r'(?i)trakt authori[sz]ed|trakt connected', _trakt),
    (r'(?i)automatic setup|setup and repair', _setup_problem),
    (r'(?i)sign in to google drive|drive sign-?in', _drive_signin),
    # ISSUE-277: matched on the notice's title. "alldebrid" anywhere also caught "AllDebrid is fetching it" and every
    # "Saved to Google Drive · straight from AllDebrid", which opened as "Couldn't download to Google Drive".
    (r'(?i)^alldebrid is fetching', _fetching),
    (r'(?i)^saved to google drive', _saved),
    (r'(?i)^couldn.t download to google drive', _copy_problem),
    (r'(?i)ai upscale ready', _upscale_ready),
    (r'(?i)video preparation paused|preparation (failed|stopped)', _prep_problem),
)


def _plain(text):
    """The raw message in plain words: no 'original retained', no Python error names, no trailing dot."""
    text = re.sub(r'(?i);?\s*original retained', '', str(text or ''))
    text = re.sub(r'\b[A-Z][A-Za-z]+Error:\s*', '', text)
    text = text.split(': ', 1)[1] if _video(text) else text
    return say(text.strip().rstrip('.')) or t('no reason was given')


_MARKUP = re.compile(r'\[/?(?:COLOR[^\]]*|B|I|LIGHT|UPPERCASE|LOWERCASE|CAPITALIZE|CR)\]', re.I)
_SMALL = {'a', 'an', 'and', 'as', 'at', 'but', 'by', 'for', 'in', 'of', 'on', 'or', 'the', 'to', 'vs', 'with'}


def clean_title(text):
    """A notice's title for the list and the sheet: Kodi colour and style tags removed, and a title other add-ons wrote in capitals
    (owner screenshot: THE FURTHER MIS-ADVENTURES OF CLIFF BOOTH, in yellow) set in title case. Mixed case is left as it is."""
    text = re.sub(r'\s+', ' ', _MARKUP.sub('', str(text or ''))).strip()
    letters = [c for c in text if c.isalpha()]
    if len(letters) > 3 and not any(c.islower() for c in letters):
        words = text.lower().split(' ')
        text = ' '.join(w if (n and w in _SMALL) else re.sub(r"(^|[-/(:])([a-z])", lambda m: m.group(1) + m.group(2).upper(), w) for n, w in enumerate(words))
    return text


NO_POSTER = ("Couldn't download this", "Couldn't save to this PC", "Couldn't save to this iPhone")      # a PC download's failure row wears the warning glyph, not the poster


def poster_name(item):
    """The film or show a notice is about, for its poster ('' when it names none): a title written as "Name (2026)", or the video its
    text starts with ("Man Of Steel: AllDebrid blocked ...")."""
    item = item or {}
    item = dict(item, title=english(item.get('title')), text=english(item.get('text')))
    title = clean_title(item.get('title'))
    if title in NO_POSTER:
        return ''
    if re.search(r'\(\d{4}\)$', title):
        return title
    video = _video(item.get('text'))
    return video if video and item.get('kind') in ('problem', 'drive', 'download') else ''


def download_action(item, jobs, slack=60):
    """The way to its Try again for the notice of a failed download that was written before notices carried one: the job of that name that ended as the notice was written. '' when
    the list does not have it (any more), and for every other notice."""
    if item.get('action') or clean_title(english(item.get('title'))) not in NO_POSTER:
        return ''
    import pc_downloads
    text, when = str(item.get('text') or ''), float(item.get('time') or 0)
    near = [(abs(float(job.get('ended') or 0) - when), str(job.get('id'))) for job in jobs if job.get('status') == 'failed' and text.startswith(pc_downloads.label(job) + ': ')]
    return 'RunScript(service.kodi.ios.bootstrap,transfers,history,%s)' % min(near)[1] if near and min(near)[0] <= slack else ''


def explain(item):
    item = item or {}
    known = dict(item, title=english(item.get('title')), text=english(item.get('text')))   # the rules read English words, whatever language the notice was written in
    joined = '%s: %s' % (known['title'], known['text'])
    video = _video(known['text'])
    for pattern, build in RULES:
        if re.search(pattern, joined):
            out = build(known, video)
            break
    else:
        problem = item.get('kind') == 'problem'
        out = {'title': _tidy_title(item.get('title')), 'line': _plain(item.get('text')) if item.get('text') else '',
               'happened': _plain(item.get('text')) if problem else str(item.get('text') or ''),
               'good': not problem, 'generic': True, 'fixes': [(t('Share the log'), t('Send it to whoever helps you with the app'), 'share_log')] if problem else []}
    if out.get('generic') and video and out['line'] and clean_title(known['title']) in NO_POSTER:
        out['line'] = '%s \u00b7 %s' % (_video(item.get('text')) or video, out['line'])      # no poster on this row says which one: "Chernobyl · S01 E04 · Choose another source"
    out.setdefault('safe', '')
    out.setdefault('good', False)
    out.setdefault('warn', False)
    out.setdefault('fixes', [])
    out.setdefault('banner', None)
    out.setdefault('list', None)
    if poster_name(item) and not out.get('line'):
        out['line'] = t('Nothing to do')
    if poster_name(item) and not out.get('happened'):
        out['happened'] = t('The app showed this while it worked on this title. There is nothing to do.')
    if item.get('action') and not any(a == 'notice' for _, _, a in out['fixes']):
        out['fixes'].insert(0, (t('Open'), t('Where this happened'), 'notice'))
    out['fixes'] = out['fixes'][:3]
    out['title'] = clean_title(out.get('title'))
    import notice_models
    out['timeline'] = notice_models.timeline(item)
    return out


def _tidy_title(title):
    """'Kodi iOS Automatic Setup and Repair' -> 'Automatic Setup and Repair' (the app's own name says nothing here)."""
    return re.sub(r'^Kodi iOS\s+', '', str(title or '')).strip() or 'Kodi iOS'


def facts(item, records, probe=None):
    """Technical details' table: what step, which video, when (no JSON)."""
    import time as _time
    out = []
    m = re.search(r'phase=([^;]+)', ' '.join(str(r.get('text') or r.get('message') or '') for r in records or []))
    if m:
        out.append((t('Step'), m.group(1).replace('Step 3 of 3 · ', '').strip()))
    video = probe or {}
    if not video:
        m = re.search(r'video=(\{.*?\})', ' '.join(str(r.get('text') or '') for r in records or []))
        if m:
            try:
                import json
                video = json.loads(m.group(1))
            except ValueError:
                video = {}
    if video.get('height'):
        bits = ['%sp %s' % (video.get('height'), str(video.get('codec') or '').upper().replace('H264', 'H.264').replace('HEVC', 'HEVC'))]
        if video.get('audio_tracks'):
            bits.append(t('%d audio') % int(video['audio_tracks']))
        if video.get('subtitle_tracks'):
            bits.append(t('%d subtitle' if int(video['subtitle_tracks']) == 1 else '%d subtitles') % int(video['subtitle_tracks']))
        out.append((t('Video'), ' · '.join(bits)))
        if video.get('other_image_subtitles'):
            out.append((t('Subtitles'), t('DVD picture subtitles')))
    if (item or {}).get('time'):
        out.append((t('When'), day_month(_time.localtime(item['time']), '%02d %s') + _time.strftime(' %H:%M', _time.localtime(item['time']))))
    return out


def folded(items):
    """C1 list model, ready for the UI to bind count/lines without changing notices.add/load/filter."""
    import notice_models
    return notice_models.fold(items)


def detail_model(item, records=(), profile=None):
    """N2: explanation plus up to three timed steps (time, colour_kind, kind, text, at)."""
    import notice_models
    item = dict(item or {})
    if profile is not None and not item.get('timeline'):
        item['timeline'] = notice_models.steps_for(profile, item)
    out = explain(item)
    out['timeline'] = notice_models.timeline(item)   # only real events; raw log lines stay in Technical details (owner, 2026-11-29: cut off and unrelated)
    return out
