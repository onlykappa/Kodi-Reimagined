"""One background catalogue sync; the service's existing ticker only starts work."""
import threading
import time

import catalogue_drive_sync as sync


def progress_state(profile, change):
    def update(value):
        if 'last_success' not in value and value.get('status') == 'synced':
            value['last_success'] = value.get('at', 0)
        change(value)
    return sync.update(profile, 'catalogue-sync-progress.json', update)


def account_client(account_id, get_accounts, save_account, refresh, send):
    """Pin credentials to this job's account, even if Settings changes mid-call."""
    import driveupload
    def selected():
        accounts = get_accounts()
        return {account_id: accounts[account_id]} if account_id in accounts else {}
    client = driveupload.Drive(driveupload.token_source(selected, save_account, refresh), send)
    client.scope = lambda: account_id
    return client


class Worker:
    def __init__(self, profile, drive, account, abort=lambda: False, clock=time.time):
        self.profile, self.drive, self.account, self.abort, self.clock = profile, drive, account, abort, clock
        self.thread, self.next, self.requested = None, 0, 0

    def step(self):
        if self.thread and self.thread.is_alive():
            return 3
        options = sync.settings(self.profile)
        now = self.clock()
        requested = options.get('requested', 0)
        manual = requested > options.get('handled', 0)
        if not manual and (not options.get('enabled') or now < self.next):
            return 3
        if not self.account():
            previous = sync.read(self.profile, 'catalogue-sync-progress.json')
            if previous.get('status') != 'sign-in-needed':
                progress_state(self.profile, lambda value:
                            value.update(running=False, status='sign-in-needed', at=now))
            return 3
        self.requested, self.next = requested, now + 300
        if manual:
            sync.settings(self.profile, handled=requested)
        stop = options.get('stop', 0)
        account = self.account()

        def running():
            current = sync.settings(self.profile)
            return not self.abort() and (manual or current.get('enabled')) and current.get('stop', 0) == stop

        def progress(stage, done, total):
            progress_state(self.profile, lambda value:
                        value.update(running=True, stage=stage, done=done, total=total, at=self.clock()))

        def work():
            status = 'synced'
            saved = False
            try:
                progress('Reading saved sources', 0, 1)
                client = self.drive(account) if callable(self.drive) else self.drive
                result = sync.synchronize(self.profile, client, account, running, self.account, progress)
                if not running():
                    raise sync.Stopped()
                saved = True
                if result['bad_files']:
                    status = 'partial'
            except sync.Stopped:
                status = 'stopped'
            except sync.DriveError as error:
                status = 'sign-in-needed' if error.status == 401 else 'drive-attention' if error.status == 403 else 'drive-unavailable'
            except Exception:
                status = 'sync-unavailable'
            finally:
                now = self.clock()
                progress_state(self.profile, lambda value:
                            value.update(running=False, status=status, at=now,
                                         last_success=now if saved else value.get('last_success', 0)))
        self.thread = threading.Thread(target=work, name='saved-sources-drive-sync', daemon=True)
        self.thread.start()
        return 3
