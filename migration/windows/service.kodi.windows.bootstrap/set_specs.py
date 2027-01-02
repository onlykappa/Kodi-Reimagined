"""What each Windows settings page holds, Version 1.2 Set 2 boards 1, 2, 5, 6, 7 and 8 (40 Design/Boards/v1.2/settings-0*-mockups.html, approved 2026-12-22).
Pure data: set_page.py draws and runs it. Wording is the boards'. A row is one of:
  H(text)                                  a grey heading
  K(setting, label, ...)                   one of Kodi's own settings, read and written through JSON-RPC; a boolean is a switch, a list asks with the shared
                                           Choose pop-up (names: Kodi value -> plain words), a number uses minus and plus, text uses the keyboard
  KS((setting, ...), label, ...)           one switch for several of Kodi's switches (video and music updating)
  SK(skin setting, label, inverted, ...)   one of our own switches (the same skin setting the Reimagined pages use, so changing either changes both)
  A(label, action, value, ...)             a row that opens something: a Kodi builtin, or 'py:<name>' for a step in set_page.py
  LANG / AUDIO / SUBS                      the one language choice (board 1 screen 3) and what it uses
level: the lowest Level that shows the row (basic, standard, advanced, expert). needs: a switch (setting id) that must be on, else the row is dimmed.
A section that is only SOON(line) shows "Coming soon".
"""

LEVELS = ('basic', 'standard', 'advanced', 'expert')
LEVEL_NAMES = {'basic': 'Basic', 'standard': 'Standard', 'advanced': 'Advanced', 'expert': 'Expert'}


def H(text, level='basic'):
    return {'kind': 'heading', 'label': text, 'level': level}


def K(setting, label, level='basic', help='', names=None, needs='', unit='', step=None, low=None, high=None, hides=None):
    """hides: the setting is a list of what is still shown; the row is one switch that empties it (on) or puts this back (off)."""
    return {'hides': hides, 'kind': 'kodi', 'setting': setting, 'label': label, 'level': level, 'help': help, 'names': names or {}, 'needs': needs,
            'unit': unit, 'step': step, 'low': low, 'high': high}


def KS(settings, label, level='basic', help=''):
    return {'kind': 'kodis', 'settings': tuple(settings), 'label': label, 'level': level, 'help': help}


def SK(setting, label, inverted=False, level='basic', help='', fresh=False):
    """fresh: the skin setting itself is on when the app is new (Reset puts it back on)."""
    return {'kind': 'skin', 'setting': setting, 'label': label, 'inverted': inverted, 'level': level, 'help': help, 'fresh': fresh}


def A(label, action, value='', level='basic', help='', source=''):
    """source: set_values reads the grey value when the page opens ('library', 'where')."""
    return {'kind': 'action', 'label': label, 'action': action, 'value': value, 'level': level, 'help': help, 'source': source}


def T(text, level='basic'):
    """A group's grey note under its card (boards 4, 6 and 7 .tip). Not a row: focus skips it."""
    return {'kind': 'tip', 'label': text, 'level': level, 'help': ''}


def SOON(line):
    return {'soon': line}


def special(kind, label, help='', level='basic'):
    return {'kind': kind, 'label': label, 'help': help, 'level': level}


# One language for everything (board 1 screen 3, board 6 screen 1B): Kodi's language pack id and the language name Kodi uses for audio and subtitles.
LANGUAGES = (
    ('English', 'resource.language.en_gb'),
    ('Español (Spanish)', 'resource.language.es_es'),
    ('Français (French)', 'resource.language.fr_fr'),
    ('Deutsch (German)', 'resource.language.de_de'),
    ('Italiano (Italian)', 'resource.language.it_it'),
    ('Português (Portuguese)', 'resource.language.pt_pt'),
)
AUDIO_NAMES = {'default': 'My language', 'original': "The video's own language", 'mediadefault': 'What the video says'}
SUBTITLE_NAMES = {'default': 'My language', 'original': "The video's own language", 'forced_only': 'Only when needed', 'none': 'None'}
LANGUAGE_ROW = special('language', 'Language', 'Sets the audio, the subtitles and Kodi\'s own menus.')
AUDIO_ROW = K('locale.audiolanguage', 'Audio', names=AUDIO_NAMES, help='Which audio track plays first.')
SUBTITLES_ROW = K('locale.subtitlelanguage', 'Subtitles', names=SUBTITLE_NAMES, help='Which subtitles show first.')

STREAM_QUALITY = 'Stream.AutoQuality'
MUSIC_SOON = SOON('Music settings will arrive in a later update.')

PLAYER = {
    'title': 'Player', 'level': True,
    'sections': [
        ('Videos', [
            H('TV shows'),
            SK('Stream.NoAutoNext', 'Auto-play next episode', True, help='Starts the next episode when one ends. Stopping it yourself never does.'),
            SK('Stream.NoSkipIntro', 'Skip intro button', True, help='Shows a button while an opening plays. One press goes to the end of the opening. Nothing skips by itself.'),
            SK('Stream.NoSeasonKeep', 'Keep my quality for a season', True, help='Next episodes use the quality you chose.'),
            H('Quality'),
            SK(STREAM_QUALITY, 'Auto select quality', help='Plays the best match, no question.'),
            H('Skipping'),
            K('videoplayer.seeksteps', 'Skip steps', help='Each quick press of Left or Right jumps further.'),
            H('Playback'),
            K('winsystem.ishdrdisplay', 'Adjust display HDR mode', level='advanced'),
            K('videoplayer.usedisplayasclock', 'Sync playback to display'),
            K('videoplayer.adjustrefreshrate', 'Match the screen to the video', level='advanced'),
            K('videoplayer.errorinaspect', 'Minimise black bars', level='advanced'),
            K('videoplayer.stretch43', 'Display 4:3 videos as', level='advanced'),
            H('Picture', level='advanced'),
            K('videoplayer.rendermethod', 'Render method', level='advanced'),
            K('videoplayer.hqscalers', 'Use better scaling above', level='expert', unit='%'),
        ]),
        ('Music', MUSIC_SOON),
        ('Discs', [
            H('Discs'),
            K('dvds.autorun', 'Play discs when they go in'),
            K('disc.playback', 'Blu-ray playback'),
            K('dvds.playerregion', 'DVD region', level='advanced'),
        ]),
        ('Pictures', [
            H('Slideshow'),
            K('slideshow.staytime', 'Time per picture', unit=' sec'),
            K('slideshow.displayeffects', 'Pan and zoom'),
            K('slideshow.shuffle', 'Shuffle'),
        ]),
        ('Language', [
            H('My language'), LANGUAGE_ROW,
            H('What it uses'), AUDIO_ROW, SUBTITLES_ROW,
            H('More'),
            A('Accessibility', 'py:accessibility', help="Kodi's hearing and sight choices."),
        ]),
        ('Subtitles', [
            H('Getting subtitles'),
            A('Subtitle service', 'RunScript(service.kodi.windows.bootstrap,subtitlekey)', help='Your key for finding subtitles.', source='subtitles'),
            H('How they look'),
            K('subtitles.fontname', 'Font'),
            K('subtitles.charset', 'Character set'),
            K('subtitles.parsecaptions', 'Read closed captions'),
        ]),
    ],
}

MEDIA = {
    'title': 'Media', 'level': True,
    'sections': [
        ('Library', [
            H('Our library'),
            A('Library status', 'RunScript(service.kodi.ios.bootstrap,library_status)', help='Shows what is ready, waiting or paused.', source='library'),
            A('Where downloads go', 'RunScript(service.kodi.ios.bootstrap,download_route_page)', help='Where finished downloads are kept.', source='where'),
            H('Folders'),
            A('Video folders', 'py:folders_video', help='This PC, Google Drive or Premiumize cloud.'),
            A('Music folders', '', 'Coming soon'),
            A('Picture folders', 'py:folders_pictures'),
            H('Updating'),
            KS(('videolibrary.updateonstartup', 'musiclibrary.updateonstartup'), 'Update libraries at start-up'),
            KS(('videolibrary.backgroundupdate', 'musiclibrary.backgroundupdate'), 'Hide update progress'),
            K('videolibrary.ignorevideoversions', 'Skip extra versions'),
            K('videolibrary.ignorevideoextras', 'Skip extras'),
            H('Tidy up', level='advanced'),
            A('Clean the library', 'CleanLibrary(video)', level='advanced', help='Removes films and shows whose files are gone.'),
            A('Export the library', 'ExportLibrary(video)', level='advanced'),
        ]),
        ('General', [
            H('Lists'),
            K('filelists.showparentdiritems', 'Show a “go up” item in folders', help='Adds an item at the top of a folder to go back up.'),
            K('filelists.ignorethewhensorting', 'Ignore “The” when sorting'),
            H('Files'),
            K('filelists.showextensions', 'Show file extensions'),
            K('filelists.showaddsourcebuttons', 'Show “Add source” buttons'),
        ]),
        ('Videos', [
            H('When you press a poster'),
            K('myvideos.selectaction', 'What happens', help='Open its page first, or play straight away.'),
            H('Our film and show pages'),
            K('videolibrary.groupmoviesets', 'Group film series together'),
            K('videolibrary.showunwatchedplots', 'Hide details until watched', hides=(0, 1, 2)),
        ]),
        ('Music', MUSIC_SOON),
        ('Pictures', [
            H('Files'),
            K('pictures.usetags', 'Show photo details (date, camera)', help='Shows when and how a photo was taken, if the photo says.'),
            K('pictures.generatethumbs', 'Make thumbnails automatically'),
            K('pictures.showvideos', 'Show videos in picture folders'),
        ]),
    ],
}

INTERFACE = {
    'title': 'Interface', 'level': True,
    'sections': [
        ('Look', [
            H('On your screen'),
            K('lookandfeel.skinzoom', 'Size on screen', unit='%'),
            T('Make everything a little smaller if edges are cut off on your TV.'),
            H('Language'), LANGUAGE_ROW,
            T('One choice for the whole app.'),
        ]),
        ('Time and region', [
            H('Formats'),
            K('locale.country', 'Region', help='Sets dates, clock and units together.'),
            K('locale.timeformat', 'Clock'),
            K('locale.temperatureunit', 'Temperature'),
            K('locale.shortdateformat', 'Short dates', level='advanced'),
            K('locale.speedunit', 'Speed', level='advanced'),
            H('Typing'),
            K('locale.keyboardlayouts', 'Keyboard layouts'),
        ]),
        ('Screensaver', [
            H('When nothing is happening'),
            K('screensaver.mode', 'Screensaver', help='Dim or a black screen.'),
            K('screensaver.time', 'Start after', unit=' min'),
            A('Try it now', 'ActivateScreensaver'),
            H('While you watch'),
            K('screensaver.usedimonpause', 'Dim when paused'),
            H(''),
            A('Get more screensavers', 'ActivateWindow(addonbrowser,addons://all/xbmc.ui.screensaver/,return)'),
        ]),
        ('Start-up', [                                  # screens 4 and 5: set_extra.py
            H('When the app opens'),
            special('sx_open', 'Open on'),
            T('Which of our pages you see first.'),
        ]),
        ('Lock', [H('App lock'), special('sx_lock', '')]),
    ],
}

SYSTEM = {
    'title': 'System', 'level': True,
    'sections': [
        ('Display', [
            H('Screen'),
            K('videoscreen.screen', 'Show the app', help='Full screen or a window.'),
            K('videoscreen.resolution', 'Resolution', help='The size of the picture on your screen.'),
            T('Read from your screen. You are asked to keep a change. If the picture goes black, wait 10 seconds and it goes back.'),
        ]),
        ('Sound', [
            H('Speakers'),
            K('audiooutput.channels', 'Speaker setup', help='Match this to your speakers.'),
            K('audiooutput.passthrough', 'Send surround sound to my receiver'),
            H('App sounds'),
            special('clicks', 'Clicks when you move around'),
            K('audiooutput.guisoundvolume', 'Click volume', unit='%', step=10, low=0, high=100),
            T('Turn on the receiver switch only if you have a receiver or soundbar that supports it.'),
        ]),
        ('Controls', [
            H(''),                                   # the first card starts where every page's does
            A('Add a controller or remote', 'py:add_controller', help='Walks you through each kind.'),
            H('Game controller'),
            K('input.enablejoystick', 'Use it to move around the app'),
            K('input.rumblenotify', 'Buzz for notifications'),
            K('input.controllerpoweroff', 'Turn it off when I close the app'),
        ]),
        ('Internet and power', [
            H('Internet'),
            K('network.bandwidth', 'Limit download speed'),
            A('Proxy server', 'py:proxy', help='Only if your network needs one.'),
            T('A speed limit also slows films and shows.'),
            H('Power'),
            K('powermanagement.displaysoff', 'Turn the screen off when idle'),
        ]),
        ('Add-ons', [
            H('Updates'),
            K('general.addonupdates', 'When an add-on has an update',
              names={0: 'Install it for me', 1: "Tell me, don't install", 2: 'Never check'}),
            K('general.addonnotifications', 'Tell me after one updates'),
            H('Safety'),
            special('unknown_sources', 'Allow add-ons from unknown sources'),
            T('Needed for add-ons that are not from the official Kodi store.'),
        ]),
        ('Help and logs', [
            H('When something goes wrong'),
            K('debug.showloginfo', 'Record extra details for a bug report', help='Kodi shows small numbers at the top of the screen while this is on. Turn it off when you are done.'),
            A('What happened lately', 'RunScript(service.kodi.windows.bootstrap,events_page)', help='The event log in plain words.'),
            A('System information', 'RunScript(service.kodi.windows.bootstrap,setpage,sysinfo)'),
            H('Screenshots'),
            K('debug.screenshotpath', 'Save screenshots to', help='The folder for pictures of the app.'),
        ]),
    ],
}

def LIVE(label, source):
    """A line of facts (board 10): source is a Kodi info label, or 'py:<name>' worked out by set_page."""
    return {'kind': 'live', 'label': label, 'source': source, 'level': 'basic', 'help': ''}


def LV(kind, label, help='', **extra):
    row = {'kind': kind, 'label': label, 'help': help, 'level': 'basic'}
    row.update(extra)
    return row


LIVETV = {
    'title': 'Live TV', 'level': False,
    'sections': [
        ('Channels', [
            H('Your channels'),
            LV('lv_choose', 'Choose channels', 'Opens the channel chooser.'),
            LV('lv_set', "Hide channels that don't work", "They come back if they start working.", key='hide_dead'),
            LV('lv_set', 'Show a picture from the channel', 'Uses a little data as you scroll.', key='frames'),
            H('TV guide'),
            LV('lv_guide', 'Update the guide now', 'Reads the TV guide again for every playlist and free service.'),
        ]),
        ('Playlists', [
            H('Your playlists'),
            LV('lv_playlists', ''),
            LV('lv_add', 'Add a playlist', 'Live TV from your own provider. The link is checked before saving.'),
            H('Free channels'),
        ] + [LV('lv_free', name, 'Free channels from %s on the Live page.' % name, id=ident) for ident, name in (
            ('pluto', 'Pluto TV'), ('plex', 'Plex'), ('samsung', 'Samsung TV Plus'), ('roku', 'The Roku Channel'), ('tubi', 'Tubi'))]),
        ('Local', [
            H('Your area'),
            LV('lv_area', 'City, town or state', 'Your area decides which local channels show.'),
            H('On the Live page'),
            LV('lv_local', 'Show local news and weather', 'Used to find local news, weather and community channels.'),
        ]),
    ],
}

SYSINFO = {
    'title': 'System information', 'level': False, 'reset': False, 'credits': 'More details',      # the section with the credits at its foot (board v1.5/credits-01)
    'sections': [
        ('Summary', [
            H('This app'),
            LIVE('Version', 'py:version'),
            LIVE('Running for', 'py:uptime'),
            H('This PC'),
            LIVE('Windows', 'py:windows'),
            LIVE('Screen', 'py:screen'),
            LIVE('Free space', 'py:space'),
            H('Help'),
            A('Report a problem', 'RunScript(service.kodi.windows.bootstrap,report)', help='One file about what went wrong, to send yourself'),
        ]),
        ('More details', [
            H('Internet'),
            LIVE('Connected by', 'py:link'),
            LIVE('Address on this network', 'py:address'),
            LIVE('Last speed test', 'py:speed'),
            H('Hardware'),
            LIVE('Processor', 'py:processor'),
            LIVE('Memory in use', 'py:memory'),
            LIVE('Graphics', 'py:graphics'),
        ]),
    ],
}

SERVICES = {
    'title': 'Services', 'level': True,
    'sections': [
        ('Play on TV', [
            H('Your TVs'),
            special('tvs', 'Your TVs', help='Press a TV to forget it.'),
            special('find_tvs', 'Find TVs on this Wi-Fi', help='TVs are found when you press Play on TV, and saved here after their PIN.'),
            H('When sending'),
            special('h264', 'TVs that need a different picture', help='TVs that could not play the first picture they were sent get one they can play.'),
        ]),
        ('Sharing', [
            H('This PC on your Wi-Fi'),
            K('services.devicename', 'Name', help='The name TVs and phones see.'),
            K('services.zeroconf', 'Let other devices find it'),
            H('Share my library'),
            K('services.upnpserver', 'Show my films and shows to TVs'),
            K('services.upnprenderer', 'Let other apps control what plays'),
        ]),
        ('Remote control', [
            H('Phone or browser remote'),
            special('webremote', 'Control this PC from your phone', help='Turn this on to use your phone as a remote. The steps and the address appear here.'),
            special('remote_steps', ''),
            H('Apps on this PC'),
            K('services.esenabled', 'Let apps on this PC control Kodi', help="Uses Kodi's built-in web remote."),
        ]),
        ('Buffering', [
            H(''),
            special('speedtest', 'Test my speed', help='Downloads a few MB and times it. Stop any big downloads first.'),
            H('Buffering streams'),
            special('memory', 'Memory for buffering'),
            T('Loads streams ahead of where you are. The PC uses about three times this much memory.'),
            H(''),
            special('factor', 'How fast to fill it'),
            T('How quickly it loads ahead. Changes start with the next video you open.'),
        ], 'advanced'),
        ('Network folders', [                           # screen 5; Kodi for Windows leaves the SMB rows to Windows itself, and a row Kodi does not offer is not shown
            H('Windows and NAS shares (SMB)'),
            K('services.wsdiscovery', 'Look for shares on the network', help='Lets Video folders find shared computers.'),
            K('smb.workgroup', 'Workgroup'),
            K('smb.minprotocol', 'Oldest version allowed'),
            K('smb.maxprotocol', 'Newest version allowed'),
            H('NFS'),
            K('nfs.version', 'Version', low=3, high=4),
            H('Your network folders'),
            special('sx_folders', ''),
            special('sx_addfolder', 'Add a network folder', help='For videos on another computer or a storage box at home.'),
        ]),
    ],
}

GAMES = {'title': 'Games', 'level': False, 'sections': [('Games', SOON('Games will arrive in a later update.'))]}
PROFILES = {'title': 'Profiles', 'level': False, 'sections': [('Profiles', SOON('Profiles will arrive in a later update.'))]}

# Skin (board settings-16-skin, approved 2026-12-23). The board copied the rows of the skin this app is built on; Home, the title pages and the player are our own now, and most of
# those settings no longer do anything there. Here are only the ones that do. Left out, because nothing on our pages reads them: Start on the rows, Menu position, Weather, Now
# playing, Studio logo, Ratings on films and shows, Ratings style, Star rating, Short story line, Audio channels and HDR badge, Time on the seek bar, When paused a while, Background
# video, everything under Moving around, and the seasonal themes.
SKIN = {
    'title': 'Skin', 'level': False,
    'sections': [
        ('Home screen', [
            H('Home'),
            A('Shortcuts and rows', 'RunScript(service.kodi.windows.bootstrap,custom,tabs)', help='Choose what Home shows.'),
        ]),
        ('Film and show pages', [
            H('What the page shows'),
            SK('VideoInfo.Widgets.DisableStarring', 'Starring', inverted=True),
            SK('VideoInfo.Widgets.DisableCrew', 'Crew', inverted=True),
            SK('VideoInfo.Widgets.DisableSeasons', 'Seasons', inverted=True),
            SK('VideoInfo.Widgets.DisableCollection', 'Collection', inverted=True),
            SK('VideoInfo.Widgets.DisableRecommendations', 'Recommendations', inverted=True),
            SK('VideoInfo.Widgets.DisableVideos', 'Videos and trailers', inverted=True),
            H('Posters'),
            A('Badges on posters', 'RunScript(service.kodi.windows.bootstrap,custom,badges)'),
        ]),
        ('Playing', [
            H('Controls'),
            special('sx_hide', 'Hide controls after', 'How long the controls stay after your last press.'),
            H('Info over the video'),
            SK('OSD.InfoOverlay.DisableLandscapeOnInfo', 'Picture', inverted=True),
            SK('OSD.InfoOverlay.DisablePlotRatingsOnInfo', 'Story and ratings', inverted=True, fresh=True),
        ]),
    ],
}

PAGES = {'skin': SKIN, 'livetv': LIVETV, 'sysinfo': SYSINFO, 'services': SERVICES, 'player': PLAYER, 'media': MEDIA, 'interface': INTERFACE, 'system': SYSTEM, 'games': GAMES, 'profiles': PROFILES}


def shown(rows, level):
    """The rows a Level shows (headings with nothing under them are left out)."""
    limit = LEVELS.index(level)
    rows = [r for r in rows if LEVELS.index(r.get('level', 'basic')) <= limit]
    out = []
    for n, row in enumerate(rows):
        if row['kind'] == 'heading' and (n + 1 >= len(rows) or rows[n + 1]['kind'] in ('heading', 'tip')):
            continue
        if row['kind'] == 'tip' and (not out or out[-1]['kind'] in ('heading', 'tip')):
            continue          # a note belongs to the card above it: when that card has no rows at this Level, the note goes too
        out.append(row)
    return out


def sections(spec, level):
    """The sections a Level shows: (name, body) for those without a level or with one at or under it (Buffering is Advanced, board 4 screen 4)."""
    limit = LEVELS.index(level) if spec.get('level') else len(LEVELS) - 1
    return [(entry[0], entry[1]) for entry in spec['sections'] if len(entry) < 3 or LEVELS.index(entry[2]) <= limit]


def soon_page(spec):
    """The grey line when the whole page is only Coming soon (boards 5 and 8: Games, Profiles; no sections, Level or Reset), else ''."""
    entries = spec.get('sections') or []
    if spec.get('level') or len(entries) != 1 or not isinstance(entries[0][1], dict):
        return ''
    return entries[0][1].get('soon', '')


def next_level(level):
    return LEVELS[(LEVELS.index(level) + 1) % len(LEVELS)] if level in LEVELS else 'standard'
