"""Debrid sign-ins for the built-in add-ons (Version 1.4; Sir: they "should auto configer settings based on whats used like skml and debrid services"). Python 3.8.

scripts/addon_signins.py puts a few marked lines at the start of each of these add-ons' programs; they run this file (runpy). It answers the add-on's own questions about a
debrid account from the app's sign-in, in memory, while the add-on runs:

- only where the add-on holds no key of its own for that service; a service switched off (there, or on our Accounts page) stays off;
- only the access key in use now, never a refresh token or a client secret: only the app renews them;
- nothing is written into the add-on's settings, and a handed key is blanked out of whatever the add-on writes to Kodi's log;
- a handed key is not sent on to other sites (Prism asks Torrentio, AIOStreams and Comet which files are ready; they get no key of ours).

Trakt and Simkl are not handed over: those sign-ins were made for other apps. Anything that goes wrong leaves the add-on as it was."""
import contextlib
import importlib
import os
import sys
import time

# One add-on per entry; an add-on taken out of the app costs its entry here and nothing else.
#   program   where the marked lines go
#   module    the add-on's own file that reads settings, with the reading functions and what each answers for a switch that is on
#   keys      service: the setting that holds its key, then the switches that start off and are turned on with it (a switch that starts on is left to the person)
#   elsewhere functions that pass a key on to another site
ADDONS = {
    'plugin.video.prism': {
        'program': 'prism.py', 'module': 'resources.lib.modules.settings_hot_cache', 'readers': {'get_hot_setting': 'true'},
        'keys': {'alldebrid': ('alldebrid.apikey', 'alldebrid.enabled'), 'torbox': ('tb.token', 'torbox.enabled'),
                 'realdebrid': ('rd.auth', 'realdebrid.enabled'), 'premiumize': ('premiumize.token', 'premiumize.enabled')},
        'elsewhere': ('resources.lib.debrid.external_cache', ('torrentio_check_cache', 'aio_check_cache', 'comet_check_cache'))},
    'plugin.video.pov': {
        'program': 'resources/lib/router.py', 'module': 'modules.kodi_utils', 'readers': {'get_setting': 'true'},
        'keys': {'alldebrid': ('ad.token',), 'torbox': ('tb.token',), 'realdebrid': ('rd.token',), 'premiumize': ('pm.token',)}},
    'plugin.video.otaku': {
        'program': 'default.py', 'module': 'resources.lib.ui.control', 'readers': {'getSetting': 'true', 'getBool': True},
        'keys': {'alldebrid': ('alldebrid.token', 'alldebrid.enabled'), 'torbox': ('torbox.token', 'torbox.enabled'),
                 'realdebrid': ('realdebrid.token', 'realdebrid.enabled'), 'premiumize': ('premiumize.token', 'premiumize.enabled')}},
}


def _log(text):
    try:
        import xbmc
        xbmc.log('Kodi Windows account sign-in: ' + text, xbmc.LOGINFO)
    except Exception:
        pass


@contextlib.contextmanager
def _ours(folder):
    """Our own library for a moment, leaving none of its names behind: the add-on may have modules called the same."""
    before = set(sys.modules)
    sys.path.insert(0, folder)
    try:
        yield
    finally:
        with contextlib.suppress(ValueError):
            sys.path.remove(folder)
        for name in set(sys.modules) - before:
            if str(getattr(sys.modules.get(name), '__file__', None) or '').startswith(folder):
                del sys.modules[name]


def library():
    import xbmcaddon
    import xbmcvfs
    return os.path.join(xbmcvfs.translatePath(xbmcaddon.Addon('service.kodi.ios.bootstrap').getAddonInfo('path')), 'resources', 'lib')


def handed(folder=None, profile=None):
    """{service: access key} for each service the app is signed in to and has switched on."""
    out = {}
    with _ours(folder or library()):
        import debrid_pick
        import debrid_token
        import more_stream
        import more_token
        import torbox_token
        for service in debrid_pick.services(profile, keys=False):      # keys=False: only which are signed in and on; the Accounts page's switches apply
            try:
                if service.name == 'debrid':
                    out['alldebrid'] = debrid_token.get(profile)
                elif service.name == 'torbox':
                    out['torbox'] = torbox_token.get(profile)
                elif service.name == 'realdebrid':
                    client = more_stream.RealDebrid(profile)
                    if client._expired():
                        client.refresh()                              # by the app, with the app's own refresh token, which stays here
                    out['realdebrid'] = client.record.get('access')
                elif service.name == 'premiumize':
                    record = more_token.read('premiumize', profile)
                    ends = float(record.get('expires_at') or 0)
                    # a typed API key only works as an "apikey" field; these add-ons send a sign-in token, so only a sign-in is handed over
                    if record.get('method') != 'apikey' and (not ends or ends > time.time()):
                        out['premiumize'] = record.get('access')
            except Exception as error:
                _log('%s not handed over (%s)' % (service.name, type(error).__name__))
    return {name: key for name, key in out.items() if key}


def own_value(addon, setting):
    """What the add-on itself has saved."""
    import xbmcaddon
    return (xbmcaddon.Addon(addon).getSetting(setting) or '').strip()


def blank_log(xbmc):
    """-> the set of keys that are blanked out of every line this program writes to Kodi's log."""
    current = xbmc.log
    secrets = getattr(current, '_kr_secrets', None)
    if secrets is not None:
        return secrets
    secrets = set()

    def clean(value):
        if isinstance(value, str):
            for secret in tuple(secrets):
                value = value.replace(secret, '***')
        return value

    def log(*args, **kwargs):
        return current(*[clean(a) for a in args], **{k: clean(v) for k, v in kwargs.items()})

    log._kr_secrets = secrets
    xbmc.log = log
    return secrets


def keep_home(where, secrets):
    """The functions that would pass a key on to another site get none where it is one of ours."""
    module = sys.modules.get(where[0])
    if module is None:
        return
    for name in where[1]:
        current = getattr(module, name)
        if getattr(current, '_kr_home', False):
            continue

        def ask(*args, _asked=current, **kwargs):
            mine = lambda value: isinstance(value, str) and value in secrets
            return _asked(*[None if mine(a) else a for a in args], **{k: None if mine(v) else v for k, v in kwargs.items()})

        ask._kr_home = True
        setattr(module, name, ask)


def _answer(addon, spec, module, name, on, secrets, keys, own):
    current = getattr(module, name)
    state = getattr(current, '_kr_signin', None)
    if state is not None:          # Kodi keeps this Python open between the add-on's pages: the same function, and it asks the app afresh
        state.clear()
        return
    state = {}
    wanted = {setting: (service, n > 0) for service, settings in spec['keys'].items() for n, setting in enumerate(settings)}

    def read(*args, **kwargs):
        value = current(*args, **kwargs)
        setting = args[0] if args else kwargs.get('setting_id', kwargs.get('id', kwargs.get('key')))
        if setting not in wanted:
            return value
        try:
            service, switch = wanted[setting]
            if own(addon, spec['keys'][service][0]):
                return value       # the person's own account in this add-on: its key and its switch are theirs
            if 'keys' not in state:
                state['keys'] = keys()
            key = state['keys'].get(service)
            if not key or len(key) < 8:
                return value
            secrets.add(key)
            if 'elsewhere' in spec:
                keep_home(spec['elsewhere'], secrets)
            return on if switch else key
        except Exception as error:
            _log('%s left as it was (%s)' % (addon, type(error).__name__))
            return value

    read._kr_signin = state
    setattr(module, name, read)


def install(addon, keys=handed, own=own_value, load=importlib.import_module):
    """Called by the marked lines at the start of the add-on's program, before the program reads anything."""
    import xbmc
    spec = ADDONS[addon]
    module = load(spec['module'])
    secrets = blank_log(xbmc)
    for name, on in spec['readers'].items():
        _answer(addon, spec, module, name, on, secrets, keys, own)
