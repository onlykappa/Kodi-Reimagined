"""Board-independent saved-link actions and one state snapshot. No new storage location."""
import os
import sqlite3
import time

import browser_catalog
import catalogue_drive_sync as sync
import shared_link_catalog as catalogue
from reimagined_words import t

WORDS = {'not-saved-yet': 'Not saved yet', 'saving': 'Saving', 'up-to-date': 'Up to date',
         'stopped': 'Stopped', 'sign-in-needed': 'Sign in to Google Drive',
         'drive-unavailable': 'Google Drive did not answer',
         'drive-attention': 'Check your Google Drive account or permissions',
         'partial': 'Some files need attention', 'sync-unavailable': 'Sync needs attention'}


def configure(profile, save_to_drive=None, save_automatically=None):
    changes = {}
    if save_to_drive is not None:
        changes['save_to_drive'] = bool(save_to_drive)
    if save_automatically is not None:
        changes['save_automatically'] = bool(save_automatically)
    return sync.settings(profile, **changes)


def save_now(profile):
    return sync.request_now(profile)


def stop_save(profile):
    return sync.stop(profile)


def get_state(profile, account_exists=None, now=None):
    now = time.time() if now is None else now
    options = sync.settings(profile)
    current = sync.read(profile, 'catalogue-sync-progress.json')
    imported = sync.read(profile, 'catalogue-import-history.json')
    if account_exists is None:
        try:
            import setup_state, xbmcaddon, xbmcvfs      # `accounts` is the app's own Accounts page here, not Drive's list: the page said "No Google Drive account" to everyone
            account_exists = bool(setup_state.drive_accounts(xbmcaddon, xbmcvfs))
        except Exception:
            account_exists = False
    elif callable(account_exists):
        account_exists = bool(account_exists())
    raw = current.get('status', '')
    status = {'synced': 'up-to-date'}.get(raw, raw)
    progress = None
    if current.get('running'):
        status = 'saving' if 0 <= now - current.get('at', 0) < 120 else 'sync-unavailable'
        if status == 'saving' and current.get('stage'):
            progress = {'stage': t(current['stage']), 'done': current.get('done'), 'total': current.get('total')}
    if status not in WORDS:
        status = 'not-saved-yet'
    available = True
    try:
        count = browser_catalog.stats(profile)['total_unique_hashes']
    except (sqlite3.Error, OSError, ValueError):
        count, available, status = 0, False, 'sync-unavailable'
    last = current.get('last_success', current.get('at', 0) if raw == 'synced' else 0)
    return {'unique_links': count, 'catalogue_available': available, 'last_successful_save': last,
            'state': status, 'status_text': t(WORDS[status]), 'progress': progress,
            'has_google_drive_account': bool(account_exists),
            'last_import_at': imported.get('at', 0), 'last_import_added': imported.get('added', 0),
            'save_to_drive': options['save_to_drive'], 'save_automatically': options['save_automatically'],
            'automatic_active': options['enabled']}


def import_links(profile, filename, cancel=None, now=None):
    result = catalogue.import_file(profile, filename, now=now, cancel=cancel)
    if not result.get('canceled'):
        sync.update(profile, 'catalogue-import-history.json', lambda value:
                    value.update(at=time.time() if now is None else now, added=result['added']))
    return dict(result, new_links=result.get('added', 0))


def export_links(profile, filename, cancel=None):
    result = catalogue.export_file(profile, filename, cancel=cancel)
    return dict(result, path=os.path.abspath(filename))
