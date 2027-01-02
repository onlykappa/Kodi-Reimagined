"""Give Google Drive direct Google authentication only; other cloud add-ons that use the same library keep their maker's.

Whole-file hashes guard the upstream authentication files before any replacement. Preserve
upstream license headers and the account-save tail; never retain alternate auth code.
"""
import hashlib

PINNED = {
    'clouddrive/common/remote/signin.py': '2d7b8243f7b33194e484d82c8ec313628eb04e1f8fecbe3c0db1019c28d5c578',
    '../plugin.googledrive/resources/settings.xml': 'b53e1ff9ac6b85199d9f3c93deea5aa0279516b49f20b2933698553a32c12b29',
    'clouddrive/common/ui/signin.py': 'd9a2e6abf79f647e4748e0b29826c508aca0f1eb0ecfb3b317142bf6bef383c6',
}

# Single lines of the other files: (file, how the line starts, what is replaced in it, by what).
LINES = (
    ('clouddrive/common/remote/provider.py', '        url = self.own_client_token_url if own_client else ', 'self.own_client_token_url if own_client else ',
     "self._signin.TOKEN if self.name == 'googledrive' else "),
    ('clouddrive/common/remote/provider.py', "            Logger.notice('Not refreshing: the token was refused", '            Logger',
     "            self._signin.still_refused(self.name, tokens['refresh_token'], refused['status'])\n            Logger"),
    ('clouddrive/common/remote/provider.py', '        return bool(self.own_client_token_url and ', '        return bool(', "        return bool(self.name != 'googledrive' and "),
    # Google Drive has no such setting: an empty name is "in" every request, and each error would have asked to sign in again.
    ('clouddrive/common/ui/addon.py', '        signin' '_server = ', '()\n', "() or 'https://oauth2.googleapis.com/token'\n"),
)

REMOTE = '''

from urllib.error import HTTPError

from clouddrive.common.exception import RequestException
from clouddrive.common.remote import google_direct

GOOGLE = 'googledrive'


class Signin(MakersSignin):
    """Google Drive signs in with Google itself; every other cloud add-on (OneDrive, Dropbox) as its maker made it."""
    TOKEN = google_direct.TOKEN

    def create_pin(self, provider_name, request_params=None, own_client=False):
        if provider_name != GOOGLE:
            return MakersSignin.create_pin(self, provider_name, request_params, own_client)
        return google_direct.create_pin(provider_name)

    def register_networks(self, pin_info):
        if pin_info.get('provider') != GOOGLE:
            return MakersSignin.register_networks(self, pin_info)
        # Loopback callback: no public-network registration is needed.
        return ['this phone']

    def fetch_tokens_info(self, pin_info, request_params=None):
        if pin_info.get('provider') != GOOGLE:
            return MakersSignin.fetch_tokens_info(self, pin_info, request_params)
        return google_direct.fetch(pin_info)

    def refresh_tokens(self, provider_name, refresh_token, request_params=None):
        if provider_name != GOOGLE:
            return MakersSignin.refresh_tokens(self, provider_name, refresh_token, request_params)
        # In the add-on's own kind of error: its page then asks to sign in again, and Google's final "no" (invalid_grant) is
        # kept with the account, so Google is not asked again with every request.
        try:
            return google_direct.refresh(refresh_token)
        except HTTPError as error:
            raise RequestException(str(error), error, 'Request URL: ' + self.TOKEN, '{"error": "%s"}' % str(error.reason).replace('"', ''))

    def still_refused(self, provider_name, refresh_token, status):
        """Nothing is asked, but the app still says that Drive needs a sign-in, also after a restart."""
        if provider_name == GOOGLE:
            google_direct.signin_status(status, refresh_token)
'''

UI = '''

from clouddrive.common.exception import UIException
from clouddrive.common.remote import google_direct
from clouddrive.common.ui.dialog import QRDialogProgress
from clouddrive.common.ui.logger import Logger


class GoogleAccountSignin(object):
    """Direct Google consent, then the unchanged account and drive save flow."""
    TIMEOUT = 300
    ip_before_pin = None      # the add-on's error handler (ui/addon.py) reads it from every sign-in; without it each refused sign-in ended in silence (build 1406)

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
        except (google_direct.Refused, google_direct.Stopped) as error:
            import xbmcgui
            google_direct.log(str(error))
            self.pin_dialog.close()      # first: the sentence must not stand behind the sheet
            self._sheet_gone()
            xbmcgui.Dialog().ok('Google Drive', google_direct.plain_words(error))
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
        if self.cancelled() or (not tokens_info and time.time() >= max_waiting_time):      # tokens of the last second count
            return None
        if not tokens_info:
            raise RuntimeError('Google Drive sign-in did not finish.')

'''


CHOICE = '''

def AccountSignin(provider, *args):
    return (GoogleAccountSignin if provider.name == 'googledrive' else MakersAccountSignin)(provider, *args)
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
        else:
            theirs = 'class Signin(object):\n' if '/remote/' in name else 'class AccountSignin(object):\n'
            assert text.count(theirs) == 1
            makers = text.replace(theirs, theirs.replace('class ', 'class Makers')).rstrip('\n') + '\n'
            if '/remote/' in name:
                replacement = makers + REMOTE
            else:
                tail = text[text.index('        self._progress_dialog.update(25,'):].rstrip('\n') + '\n'
                replacement = makers + UI + tail + CHOICE
        result.append((name, original, replacement.encode()))
    for name, start, old, new in LINES:
        found = [line for line in (folder / name).read_bytes().decode().splitlines(keepends=True) if line.startswith(start)]
        assert len(found) == 1, 'Unexpected Drive source: %s (%s)' % (name, start.strip())
        result.append((name, found[0].encode(), found[0].replace(old, new, 1).encode()))
    return result
