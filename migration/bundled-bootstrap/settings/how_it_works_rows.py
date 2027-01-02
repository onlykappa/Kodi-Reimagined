"""Settings > How it works (DEC-076, mockup boards K1-K4 in docs/design/how-it-works-mockups.html).

Plain words for what each part of the app does. Pure data and window properties; how_it_works_page.py shows them. The wording
follows docs/HOW-IT-WORKS.md and must stay true to the code: when behaviour changes, change the words here in the same commit.
Sports is on main (Library > Sports, DEC-054); its page says plainly that live playback is still being tested on the phone.
"""
import os
TITLE = 'How it works'
LEAD = 'What each part of the app does, and where your downloads go.'
FOOT = 'The same guide, with diagrams, is in the project on GitHub.'
MAX_STEPS = 5
SWITCH = (('stream', 'Stream'), ('without', 'Download'))   # Watching only (boards K2, K3)

BLUE, GREEN, SILVER, PURPLE, ORANGE, RED = 'FF0A84FF', 'FF30D158', 'FF8E8E93', 'FF5E5CE6', 'FFFF9F0A', 'FFFF453A'

# key, row name, second line (short: one line on the phone), icon, tint
ROWS = (
    ('watching', 'Watching', 'Stream or download a title', 'circle-play.png', BLUE),
    ('downloading', 'Downloading', 'Where a download goes', 'circle-down.png', GREEN),
    ('preparing', 'Preparing', 'How a file plays everywhere', 'gear.png', SILVER),
    ('tv', 'Watching on a TV', 'Roku and AirPlay', 'tv.png', PURPLE),
    ('episodes', 'New episodes', 'The bell, alerts and downloads', 'bell.png', ORANGE),
    ('favourites', 'Favourites', 'Import a list and sort it', 'star.png', ORANGE),
    ('sports', 'Sports', 'Games, sources and reminders', 'trophy.png', RED),
)
COMING_LATER = ()   # rows that show but do not open; empty now that Sports exists

PAGES = {
    'watching': {
        'title': 'Watching',
        'variants': {
            'stream': {
                'lead': 'Tap a title and choose how to watch. Stream plays it live from the app\u2019s own sources.',
                'steps': (
                    ('Tap a movie or episode', 'The app asks “How would you like to watch?”'),
                    ('Pick Stream', 'It picks the best source for the quality you choose.'),
                    ('It plays live', 'Nothing is kept afterwards, so there is no copy for AirPlay and no AI Upscale.'),
                )},
            'without': {
                'lead': 'A download keeps a copy. Google Drive and files on the phone open straight away.',
                'steps': (
                    ('Tap a movie or episode', 'The app lists what is available for it.'),
                    ('Elementum or a copy you have', 'Elementum downloads it first. A copy in Google Drive or on the phone opens straight away.'),
                    ('It plays from the prepared copy', 'It works with AirPlay, and AI Upscale can use it.'),
                )},
        }},
    'downloading': {
        'title': 'Downloading',
        'lead': 'A download goes through these steps. Nothing large stays on the phone.',
        'steps': (
            ('Pick a source', 'Elementum finds one. Choose Download only, or Download and watch after preparation.'),
            ('AllDebrid fetches it', 'So the phone does not carry the torrent.'),
            ('Uploaded to Google Drive', 'Into Kodi Downloads, in Movies or TV Shows.'),
            ('Prepared for Kodi and AirPlay', 'Checked, then it replaces the original in Drive.'),
            ('Ready in Library', 'If a check fails the original is kept and Notifications says why.'),
        )},
    'preparing': {
        'title': 'Preparing',
        'lead': 'One file that plays in Kodi and over AirPlay, with no drop in picture quality.',
        'steps': (
            ('The original goes to Drive', 'Downloads are uploaded first, then prepared.'),
            ('Compatible video is copied', 'H.264 and HEVC keep their size, frame rate and HDR.'),
            ('Audio and subtitles fit', 'Other audio becomes AAC, up to 5.1. Text subtitles stay as text. Picture subtitles cannot, so the original is kept.'),
            ('It is checked first', 'Duration, size, tracks and seeking must all pass before it replaces the original.'),
            ('Ready', 'If any check fails, the original stays and the job says why.'),
        )},
    'tv': {
        'title': 'Watching on a TV',
        'lead': 'Play on TV is on the finished movie’s page.',
        'steps': (
            ('Roku with Media Assistant', 'Best for 4K. Kodi on your iPhone is the server, so keep it open.'),
            ('Or the Roku’s own AirPlay', 'It sends the prepared file in pieces as the TV asks for them.'),
            ('If a TV refuses it', 'The app tries once more as 1080p H.264.'),
            ('Captions', 'On a Roku they follow the Roku’s own caption setting.'),
        )},
    'episodes': {
        'title': 'New episodes',
        'lead': 'A bell appears top right of a show that has an episode still to come.',
        'steps': (
            ('Alert me', 'A notification when an episode comes out. It never downloads anything.'),
            ('Add to downloads automatically', 'Each new episode is searched and downloaded when it airs. It is checked when the app opens.'),
            ('Only stream a show?', 'Turn on Alert me and leave downloads off.'),
            ('The bell fills when on', 'Turning automatic downloads off in Library settings leaves alerts working.'),
        )},
    'favourites': {
        'title': 'Favourites',
        'lead': 'Library, then Favourites. Import a list you keep in Notes.',
        'steps': (
            ('Paste the list', 'Or choose a text file. Only the names are used; numbers, ticks and notes are skipped.'),
            ('Titles are looked up', 'A misspelling gets a choice, never a guess. The first name on your list is number 1.'),
            ('Read the report', 'Duplicates, questions and anything not found.'),
            ('Sort it', 'By list order, year, name, list or date added.'),
        )},
    'sports': {
        'title': 'Sports',
        'lead': 'Games come from ESPN; the app finds the streams itself. Live playback is still being tested on the phone.',
        'steps': (
            ('Open Sports', ('Open the Sports tab.' if os.name == 'nt' else 'Library, then Sports.') + ' Live now and upcoming games are listed.'),
            ('Games come from ESPN', 'Schedules, scores and whether a game is live all come from ESPN.'),
            ('Sources are found for the game', 'The app looks for streams for that game on its own list of sports sites.'),
            ('Pick a source', 'Several can be listed. If one does not open, the app can try another.'),
            ('Remind me', 'A reminder tells you before a game starts.'),
        )},
}


def properties(key, variant='stream'):
    """Window properties for IOSHowSteps.xml."""
    page = PAGES[key]
    switch = 'variants' in page
    body = page['variants'][variant if variant in page['variants'] else 'stream'] if switch else page
    props = {'title': page['title'], 'lead': body['lead'], 'switch': 'true' if switch else '', 'variant': variant if switch else '',
             'steps': str(len(body['steps']))}
    for n in range(1, MAX_STEPS + 1):
        step = body['steps'][n - 1] if n <= len(body['steps']) else ('', '')
        props['step.%d.title' % n] = step[0]
        props['step.%d.text' % n] = step[1]
    return props


def list_properties():
    """Window properties for IOSSection.xml (the page of rows, board K1)."""
    props = {'title': TITLE, 'foot': FOOT, 'rows': str(len(ROWS))}
    for n in range(1, 10):
        r = ROWS[n - 1] if n <= len(ROWS) else ('', '', '', '', '')
        props['sec.%d.name' % n], props['sec.%d.sub' % n], props['sec.%d.icon' % n], props['sec.%d.tint' % n] = r[1], r[2], r[3], r[4]
    return props
