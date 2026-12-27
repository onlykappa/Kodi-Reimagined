"""Replace the pinned OAuth entry points with direct Google authentication only.

Whole-file hashes guard the upstream authentication files before any replacement. Preserve
upstream license headers and the account-save tail; never retain alternate auth code.
"""
import hashlib

PINNED = {
    'clouddrive/common/remote/signin.py': '1017395326ea6e577ce19c7c1b253f2b78e8d910e3fe97753e46f99aaaec45c2',
    'clouddrive/common/ui/utils.py': '5fdd21a2d69b0f531ed21c8d8ac25d11a2071842eaf36e9d02a1bec5cbf9aae0',
    '../plugin.googledrive/resources/settings.xml': '53333b88e44dc9819dfef25e1abdf549070cc49c9cabf4a25d0aa9caae1eaf69',
    'clouddrive/common/ui/signin.py': 'd9a2e6abf79f647e4748e0b29826c508aca0f1eb0ecfb3b317142bf6bef383c6',
}

REMOTE = '''from clouddrive.common.remote import google_direct


class Signin(object):
    def create_pin(self, provider_name, request_params=None):
        return google_direct.create_pin(provider_name)

    def register_networks(self, pin_info):
        # Loopback callback: no public-network registration is needed.
        return ['this phone']

    def fetch_tokens_info(self, pin_info, request_params=None):
        return google_direct.fetch(pin_info)

    def refresh_tokens(self, provider_name, refresh_token, request_params=None):
        return google_direct.refresh(refresh_token)
'''

UI = '''import time

from clouddrive.common.exception import UIException
from clouddrive.common.remote import google_direct
from clouddrive.common.ui.dialog import QRDialogProgress
from clouddrive.common.ui.logger import Logger


class AccountSignin(object):
    """Direct Google consent, then the unchanged account and drive save flow."""
    TIMEOUT = 300

    def __init__(self, provider, account_manager, common_addon, addon_name, progress_dialog, progress_dialog_bg, monitor):
        self._provider = provider
        self._account_manager = account_manager
        self._common_addon = common_addon
        self._addon_name = addon_name
        self._progress_dialog = progress_dialog
        self._progress_dialog_bg = progress_dialog_bg
        self._monitor = monitor
        self.pin_dialog = None

    def cancelled(self):
        return self._monitor.abortRequested() or self._progress_dialog.iscanceled() or (
            self.pin_dialog is not None and self.pin_dialog.iscanceled())

    def _sheet_gone(self):
        """The code sheet must not stay up after the sign-in finished (PC 2026-12-12: it stayed over the checklist with the green check behind it). close() is asked first; if that sheet
        is still the top dialog half a second later, it alone is closed by its window id (never Dialog.Close(all), which closes the pages under it)."""
        try:
            import xbmc
            import xbmcgui
            sheet = getattr(self, '_sheet_id', 0)
            if sheet and self._monitor.waitForAbort(0.5) is False and xbmcgui.getCurrentWindowDialogId() == sheet:
                xbmc.executebuiltin('Dialog.Close(%d,true)' % sheet)
        except Exception:
            pass

    def _text(self, string_id):
        return self._common_addon.getLocalizedString(string_id)

    def run(self):
        try:
            return self._run()
        except google_direct.ConfigError as error:
            import xbmcgui
            xbmcgui.Dialog().ok('Google Drive', str(error))
            return None
        finally:
            if self.pin_dialog:
                self.pin_dialog.close()
            self._progress_dialog.close()
            self._progress_dialog_bg.close()

    def _run(self):
        request_params = {
            'waiting_retry': lambda request, remaining: self._progress_dialog_bg.update(
                int((request.current_delay - remaining)/request.current_delay*100),
                heading=self._text(32043) % ('' if request.current_tries == 1 else ' again'),
                message=self._text(32044) % str(int(remaining)) + ' ' +
                        self._text(32045) % (str(request.current_tries + 1), str(request.tries))),
            'on_complete': lambda request: (self._progress_dialog.close(), self._progress_dialog_bg.close()),
            'cancel_operation': self.cancelled,
            'wait': self._monitor.waitForAbort
        }
        provider = self._provider
        self._progress_dialog.update(0, self._text(32008))
        pin_info = provider.create_pin(request_params)
        self._progress_dialog.close()
        if self.cancelled():
            return None
        if not pin_info or not pin_info.get('url'):
            raise RuntimeError('Google Drive sign-in could not start.')
        provider.register_networks(pin_info)
        tokens_info = {}
        request_params['on_complete'] = lambda request: self._progress_dialog_bg.close()
        self.pin_dialog = QRDialogProgress.create(
            self._addon_name, pin_info['url'], self._text(32009),
            self._text(32010) % ('[B]Google[/B]', '[B][COLOR lime]Google[/COLOR][/B]'))
        self.pin_dialog.open_link = pin_info['url']
        self.TIMEOUT = pin_info.get('expires_in') or 300
        self.pin_dialog.show()
        try:
            import xbmcgui
            self._sheet_id = xbmcgui.getCurrentWindowDialogId()
        except Exception:
            self._sheet_id = 0
        max_waiting_time = time.time() + self.TIMEOUT
        while not self.cancelled() and max_waiting_time > time.time():
            remaining = round(max_waiting_time-time.time())
            percent = int(remaining/self.TIMEOUT*100)
            self.pin_dialog.setProperty('KodiIOS.expires', 'Expires in %d:%02d' % divmod(int(remaining), 60))
            self.pin_dialog.setProperty('KodiIOS.secs', str(int(remaining)))
            self.pin_dialog.update(percent, line3='[CR]'+self._text(32011) % str(int(remaining)))
            if int(remaining) % 3 == 0 or remaining == 1:
                tokens_info = provider.fetch_tokens_info(pin_info, request_params=request_params)
                if self.cancelled() or tokens_info:
                    break
            if self._monitor.waitForAbort(1):
                break
        self.pin_dialog.close()
        self._sheet_gone()
        if self.cancelled() or time.time() >= max_waiting_time:
            return None
        if not tokens_info:
            raise RuntimeError('Google Drive sign-in did not finish.')

'''


def replacements(folder):
    """Validate original files, then return byte replacements for the build."""
    result = []
    for name, expected in PINNED.items():
        original = (folder / name).read_bytes()
        assert hashlib.sha256(original).hexdigest() == expected, 'Unexpected Drive source: ' + name
        text = original.decode()
        if name.endswith('/settings.xml'):
            # The obsolete endpoint row has this fixed localization label in the hash-pinned file.
            label = 'label="32033"'
            lines = text.splitlines(keepends=True)
            assert sum(label in line for line in lines) == 1
            replacement = ''.join(line for line in lines if label not in line)
        elif name.endswith('/ui/utils.py'):
            start = text.index('    # Default sign-in')
            end = text.index('    @staticmethod\n    def get_cache_expiration_time', start)
            replacement = text[:start] + text[end:]
        else:
            header = text[:text.index('import ')]
            if '/remote/' in name:
                replacement = header + REMOTE
            else:
                tail = text[text.index('        self._progress_dialog.update(25,'):]
                replacement = header + UI + tail
        result.append((name, original, replacement.encode()))
    return result
