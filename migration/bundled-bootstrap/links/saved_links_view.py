"""What the Saved links page (board v1.2/settings-34-saved-links-mockups.html) says in each state. Plain words, no Kodi: the page (saved_links_page.py) paints what
view() answers. `state` is saved_links_backend.get_state()'s dictionary."""
import time

import device_words
from reimagined_words import day_month, t, thousands

# The board's table of words for what went wrong (state -> the line).
TROUBLE = {'sign-in-needed': 'Sign in to Google Drive', 'drive-unavailable': 'Google Drive did not answer.',
           'drive-attention': 'Check your Google Drive account or permissions.', 'partial': 'Some files need attention.',
           'sync-unavailable': 'Saving needs attention.'}
KEYS = ('sl.count', 'sl.tone', 'sl.status', 'sl.button', 'sl.button.k', 'sl.main', 'sl.bar', 'sl.where', 'sl.account', 'sl.drive.sub', 'sl.auto', 'sl.auto.on',
        'sl.auto.sub', 'sl.error', 'sl.import')
BAR_STEP = 5


def _clock(when):
    import ends_at
    return ends_at.device_clock(when)


def _days_between(then, now):
    """Whole calendar days from `then` to `now` on this PC's clock."""
    noon = lambda at: time.mktime(time.localtime(at)[:3] + (12, 0, 0, 0, 0, -1))
    return int(round((noon(now) - noon(then)) / 86400.0))


def when(then, now):
    """'today, 2:05 PM', 'yesterday, 8:40 PM', else '14 Dec, 8:40 PM'."""
    local = time.localtime(then)
    days = _days_between(then, now)
    if days == 0:
        return t('today, %s') % _clock(local)
    if days == 1:
        return t('yesterday, %s') % _clock(local)
    return '%s, %s' % (day_month(local), _clock(local))


def days_ago(then, now):
    days = _days_between(then, now)
    if days <= 0:
        return t('today')
    if days == 1:
        return t('yesterday')
    return t('%d days ago') % days


def percent(progress):
    """0..100 from the backend's progress, or None while it has no total."""
    try:
        done, total = float(progress['done']), float(progress['total'])
        return max(0, min(100, int(100 * done / total))) if total > 0 else None
    except (KeyError, TypeError, ValueError):
        return None


def view(state, now=None, asked=False):
    """-> the window properties. `asked`: Save now was pressed and the background service has not answered yet, so the page already says it is saving."""
    now = time.time() if now is None else now
    out = dict.fromkeys(KEYS, '')
    count = int(state.get('unique_links') or 0)
    available = state.get('catalogue_available', True)
    account = bool(state.get('has_google_drive_account'))
    drive = account and bool(state.get('save_to_drive'))
    automatic = bool(state.get('save_automatically'))
    status = state.get('state') or 'not-saved-yet'
    last = state.get('last_successful_save') or 0
    saving = drive and (status == 'saving' or asked)
    part = percent(state.get('progress')) if status == 'saving' else None
    out['sl.count'] = thousands(count)
    out['sl.where'] = 'drive' if drive else 'device'
    out['sl.account'] = 'yes' if account else 'no'
    out['sl.drive.sub'] = t('Keeps a copy you can share with your other devices.') if account else t('No Google Drive account yet.')

    # the left card
    if not available:
        out['sl.tone'], out['sl.status'] = 'amber', t(TROUBLE['sync-unavailable'])
    elif saving:
        out['sl.tone'], out['sl.status'] = 'blue', t('Saving to Google Drive\u2026')
        out['sl.button'], out['sl.button.k'] = t('Stop'), 'stop'
        out['sl.bar'] = str((part or 0) // BAR_STEP * BAR_STEP)
    elif not count:
        out['sl.tone'], out['sl.status'] = 'blue', '%s[CR]%s' % (t('Nothing saved yet.'), t('Links are added as you search and check.'))
        out['sl.button'], out['sl.button.k'] = t('Save now'), 'off'
    elif not drive:
        out['sl.tone'], out['sl.status'] = 'green', t('Saved on this device only.')
    elif status in TROUBLE:
        out['sl.tone'] = 'amber'
        out['sl.status'] = '%s[CR][B]%s[/B]' % (t('Not saved to Google Drive'), t(TROUBLE[status]))
        out['sl.button'], out['sl.button.k'] = t('Try again'), 'white'
        reason = t(TROUBLE[status]).rstrip('.') + '.'
        then = (t(device_words.here('Your saved links are still on this PC. Kodi tries again in about 5 minutes, or press Try again.')) if automatic else
                t(device_words.here('Your saved links are still on this PC. Press Try again.')))      # nothing tries again by itself with automatic saving off
        out['sl.error'] = '%s %s' % (reason, then)
    else:
        out['sl.tone'] = 'green'
        out['sl.button'], out['sl.button.k'] = t('Save now'), 'white'
        if status == 'stopped':
            out['sl.status'] = t('Stopped. Links already saved stay saved.')
        elif last:
            out['sl.status'] = '%s[CR][B]%s[/B]' % (t('Last saved to Google Drive'), when(last, now))
        else:
            out['sl.status'] = t('Not saved to Google Drive yet')
    out['sl.main'] = '1' if out['sl.button.k'] in ('white', 'stop') else ''

    # Save automatically
    if not account:
        out['sl.auto'], out['sl.auto.sub'] = 'off', t('Off. Needs a Google Drive account.')
    elif not drive:
        out['sl.auto'] = 'off'
        out['sl.auto.sub'] = (t('Off. Turn on \u201cThis device and Google Drive\u201d first.') if not count else
                              t('Only for Google Drive. This device keeps the list as you search.'))
    else:
        out['sl.auto'], out['sl.auto.on'] = 'on' if automatic else 'off', '1'
        if saving and automatic:
            out['sl.auto.sub'] = t('Saving now') if part is None else t('Saving now \u00b7 %d%%') % part
        elif automatic:
            every = t('About every 5 minutes while Kodi is open')
            out['sl.auto.sub'] = '%s \u00b7 %s' % (every, t('last saved %s') % when(last, now)) if last else every
        else:
            out['sl.auto.sub'] = t('Off. Saved to Google Drive only when you press Save now.')

    # Add to the list
    at = state.get('last_import_at') or 0
    out['sl.import'] = ('[B]%s[/B] %s' % (t('Last import:'), '%s \u00b7 %s' % (t('%s links') % thousands(int(state.get('last_import_added') or 0)), days_ago(at, now)))
                        if at else t('No import yet.'))
    return out
