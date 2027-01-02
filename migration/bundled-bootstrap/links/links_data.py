"""The one place the link pages of Version 1.5 (Saved links, Free hosted files, Link history) ask for data. A backend module is loaded when it is first needed.

`profile` is always Kodi's userdata folder (special://profile/). saved_links_backend takes it as it is; the hosted and history modules want the add-on's data folder
inside it (data_folder)."""
import os

EXPORT_NAME = 'Kodi-shared-links-v1.json'      # the name saved_sources.py has always written


def data_folder(profile):
    return os.path.join(str(profile), 'addon_data', 'service.kodi.ios.bootstrap')


# ---- saved links (saved_links_backend.py) ---------------------------------------------------------------------------------------------------------------------------

def saved_state(profile):
    import saved_links_backend
    return saved_links_backend.get_state(profile)


def saved_configure(profile, **choices):
    import saved_links_backend
    return saved_links_backend.configure(profile, **choices)


def saved_save_now(profile):
    import saved_links_backend
    return saved_links_backend.save_now(profile)


def saved_stop(profile):
    import saved_links_backend
    return saved_links_backend.stop_save(profile)


def saved_import(profile, filename):
    import saved_links_backend
    return saved_links_backend.import_links(profile, filename)


def saved_export(profile, filename):
    import saved_links_backend
    return saved_links_backend.export_links(profile, filename)


# ---- free hosted files (provider_results.py / hosted_backend.py; checks and Repair run through the Providers pages' own one-at-a-time runner) --------------------------

def hosted_state(profile, checking=()):
    import provider_results
    return provider_results.hosted_state(profile, checking=checking)


def hosted_set_off(profile, key, off):
    import hosted_providers
    hosted_providers.set_off(data_folder(profile), key, off)


def hosted_runner(profile, state):
    """-> start(items, repair=False): the checks in a background thread, one site at a time, as the Providers pages do them. `state` is filled as they go."""
    import providers_board
    return providers_board.runner(profile, data_folder(profile), [], state)[0]


def check_running():
    """A check is running, also one started from another window."""
    import providers_board
    return providers_board.busy()


def check_stop():
    import providers_board
    providers_board.halt()


def check_limit():
    import hosted_providers
    return hosted_providers.CHECK_SECONDS


# ---- link history (backup_links.py and link_check.py, as the Providers pages use them) ---------------------------------------------------------------------------------

def history_count(profile, provider=None, state=None):
    import backup_links
    return backup_links.page(data_folder(profile), count=0, provider=provider, state=state)[0]


def history_rows(profile, offset, count, provider=None, state=None):
    """(how many there are, one page of them, the last seen first)."""
    import backup_links
    return backup_links.page(data_folder(profile), offset, count, provider, state)


def history_stamp(profile):
    """Changes when the saved links do: a check anywhere writes what it finds."""
    import os
    import backup_links
    try:
        info = os.stat(backup_links.path(data_folder(profile)))
        return info.st_mtime_ns, info.st_size
    except OSError:
        return 0


def history_one(profile, title, link):
    import backup_links
    return backup_links.one(data_folder(profile), title, link)


def history_remove(profile, link):
    import backup_links
    return backup_links.remove(data_folder(profile), link)


def history_ever(profile):
    """(every link ever known: it only goes up, how many of the old ones were kept without a name)."""
    import backup_links
    import link_history
    folder = data_folder(profile)
    return link_history.total(folder), max(0, len(link_history.load(folder)) - backup_links.page(folder, count=0)[0])


def provider_names(profile):
    """{key: (the Providers page's section for it, its name)}."""
    import backup_providers
    import hosted_providers
    import stream_providers
    out = {r['key']: ('stream', r['name']) for r in stream_providers.rows(profile) + backup_providers.rows(profile)}
    out.update({key: ('hosted', hosted_providers.NAMES[key]) for key in hosted_providers.KEYS})
    return out


def check_links(profile, state, title='', link='', only=None):
    """Check links / Check this link in a background thread, one site at a time, as the Providers page does it. `state` is filled as it goes."""
    import threading
    import time
    import check_mark
    import hosted_providers
    import link_check
    import providers_board
    import stream_providers
    import torrent_gate
    from reimagined_words import t
    folder = data_folder(profile)
    if state['running']:
        return
    if providers_board.busy():
        state['note'] = t('A check is still running')
        return
    state.update(running='link' if title else 'links', stop=False, doing={}, note='', began=time.monotonic())
    home = providers_board._home()

    def stopped():
        return state['stop'] or check_mark.halted(home)

    def ask():
        off = set(stream_providers.off_keys(profile))
        if not hosted_providers.is_on('archive', folder):
            off.add('archive')
        if title:
            got = link_check.check_title(folder, title, off=off, stop=stopped)
            state['note'] = '' if link in got else t('Its sites did not answer. Nothing was changed.')
        else:
            result = link_check.run(folder, off=off, only=only, stop=stopped, progress=lambda n, of: state.update(doing={'n': n + 1, 'of': of}))
            state['links_left'] = result['left']

    def work():
        try:
            with torrent_gate.pressed():      # a check the person pressed: the sites are asked whatever debrid, P2P or the VPN say
                ask()
        finally:
            state['running'], state['doing'] = '', {}

    check_mark.hold(home, threading.Thread(target=work, daemon=True))
