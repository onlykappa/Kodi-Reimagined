"""Saved-source tools using the existing Kodi select/progress/file dialogs."""
import os
import sys
import threading
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'resources', 'lib'))
import browser_catalog
import browser_native_bridge
import catalogue_drive_sync as sync
import shared_link_catalog as catalogue
from reimagined_words import t
from saved_links_backend import get_state, configure, save_now, stop_save, import_links, export_links


def menu(profile, windows=None, include_browser=False):
    options = sync.settings(profile)
    items = [('status', 'Connection and sync status'),
             ('automatic', 'Automatic Google Drive sync: ' + ('On' if options['enabled'] else 'Off')),
             ('sync', 'Sync now'), ('stop', 'Stop sync'),
             ('import', 'Import shared catalogue…'), ('export', 'Export shared catalogue…')]
    is_windows = os.name == 'nt' if windows is None else windows
    if is_windows and include_browser:
        items.insert(0, ('setup', 'Connect Chrome…'))
        items.insert(0, ('scan', 'Scan UIndex in Chrome…'))
    return items


def _job(title, work, gui, monitor):
    stop, done, state = threading.Event(), threading.Event(), {'percent': 0, 'line': t('Starting')}
    output = {}

    def progress(value):
        state.update(percent=int(100 * value.get('pages', 0) / max(1, value.get('page_cap', 1))),
                     line=t('%d pages · %d unique links') % (value.get('pages', 0), value.get('unique_hashes', 0)))

    def run():
        try:
            output['result'] = work(stop.is_set, progress)
        except (InterruptedError, sync.Stopped):
            output['stopped'] = True
        except Exception:
            output['error'] = True
        finally:
            done.set()
    dialog = gui.DialogProgress()
    dialog.create(t(title), t('Starting'))
    threading.Thread(target=run, daemon=True, name='saved-sources-tool').start()
    try:
        while not done.wait(.1):
            dialog.update(state['percent'], state['line'])
            if dialog.iscanceled() or monitor.abortRequested():
                stop.set()
    finally:
        dialog.close()
    if output.get('error'):
        gui.Dialog().ok(t(title), t('This operation could not finish. Check the connection or file and try again.'))
    return output


def run(include_browser=False):
    import xbmc
    import xbmcgui as gui
    import xbmcvfs
    import torrent_gate
    profile = xbmcvfs.translatePath('special://profile/')
    monitor = xbmc.Monitor()
    while not monitor.abortRequested():
        count = browser_catalog.stats(profile)['total_unique_hashes']
        items = menu(profile, include_browser=include_browser)
        selected = gui.Dialog().select(t('Saved sources') + ' · ' + format(count, ','), [t(label) for _, label in items])
        if selected < 0:
            break
        action = items[selected][0]
        if action == 'setup':
            import chrome_connector_setup
            ident = gui.Dialog().input(t('Chrome extension ID'))
            if not ident:
                continue
            try:
                chrome_connector_setup.extension_id(ident)
            except ValueError:
                gui.Dialog().ok(t('Connect Chrome'), t('Copy the 32-letter ID for the UIndex extension from chrome://extensions.'))
                continue
            import xbmcaddon
            resources = os.path.join(xbmcaddon.Addon('service.kodi.windows.bootstrap').getAddonInfo('path'), 'resources')
            result = _job('Connect Chrome', lambda cancel, progress: chrome_connector_setup.install(profile, ident, resources, cancel), gui, monitor)
            value = result.get('result') or {}
            if value.get('needs_python'):
                gui.Dialog().ok(t('Connect Chrome'), t('An existing Python 3.8 or newer installation is needed for this connector.'))
            elif value.get('registered'):
                gui.Dialog().ok(t('Connect Chrome'), t('Open UIndex in Chrome, choose Connect to Kodi in the extension, and approve Chrome’s requested access.'))
        elif action == 'status':
            connected = browser_native_bridge.existing(profile) is not None
            progress = sync.read(profile, 'catalogue-sync-progress.json')
            status = progress.get('stage', 'Syncing') if progress.get('running') and time.time() - progress.get('at', 0) < 120 else progress.get('status', 'Not synced yet')
            status = {'synced': 'Up to date', 'partial': 'Some files need attention', 'stopped': 'Stopped',
                      'sign-in-needed': 'Sign in to Google Drive', 'drive-unavailable': 'Google Drive did not answer',
                      'drive-attention': 'Check your Google Drive account or permissions',
                      'sync-unavailable': 'Sync needs attention'}.get(status, status)
            gui.Dialog().ok(t('Saved sources'),
                t('Chrome: %s') % t('Connected' if connected else 'Not connected') + '\n' +
                t('Google Drive: %s') % t(status) + '\n' +
                t('%d saved links. Saved links still need an availability check.') % count)
        elif action == 'automatic':
            options = sync.settings(profile)
            # Retain the legacy single-control action until the new board uses
            # configure(save_to_drive=..., save_automatically=...) separately.
            sync.settings(profile, enabled=not options['enabled'])
        elif action == 'sync':
            save_now(profile)
            gui.Dialog().notification(t('Saved sources'), t('Sync queued for your connected Google Drive account'))
        elif action == 'stop':
            stop_save(profile)
        elif action == 'scan':
            if browser_native_bridge.existing(profile) is None:
                gui.Dialog().ok(t('Connect Chrome'), t('Open UIndex in Chrome, then choose Connect to Kodi in the UIndex extension.'))
                continue
            counts = (1, 5, 10, 100)
            selected = gui.Dialog().select(t('Pages to scan'), [t('%d pages') % n for n in counts])
            if selected < 0:
                continue
            import browser_catalogue_scan
            result = _job('Scan UIndex', lambda cancel, progress: browser_catalogue_scan.run(profile, counts[selected],
                cancel=cancel, permitted=torrent_gate.may_search, progress=progress), gui, monitor)
            value = result.get('result')
            if value:
                gui.Dialog().ok(t('Scan UIndex'), t('%d pages · %d unique links') % (value['pages'], value['unique_hashes']) + '\n' +
                    t({'verification-needed': 'Open Chrome and complete verification, then try again.',
                       'stopped': 'Stopped. Completed pages remain saved.', 'page-cap': 'Chosen page count reached.',
                       'no-next-page': 'No further page link found.'}.get(value['reason'], 'Scan ended before the last page.')))
        elif action == 'import':
            filename = gui.Dialog().browse(1, t('Import shared catalogue'), 'files', '.json')
            if filename:
                filename = xbmcvfs.translatePath(filename)
                result = _job('Import saved sources', lambda cancel, progress: import_links(profile, filename, cancel=cancel), gui, monitor)
                value = result.get('result')
                if value and not value.get('canceled'):
                    gui.Dialog().ok(t('Saved sources'), t('%d new links added') % value['added'])
        elif action == 'export':
            directory = gui.Dialog().browse(0, t('Export shared catalogue'), 'files')
            if directory:
                directory = xbmcvfs.translatePath(directory)
                filename = os.path.join(directory, 'Kodi-shared-links-v1.json')
                if os.path.exists(filename) and not gui.Dialog().yesno(t('Replace exported file?'), t('The previous exported file will be replaced.')):
                    continue
                _job('Export saved sources', lambda cancel, progress: export_links(profile, filename, cancel=cancel), gui, monitor)


if __name__ == '__main__':
    run()
