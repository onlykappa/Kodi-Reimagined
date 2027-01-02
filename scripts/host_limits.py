"""What a Windows PC cannot do, for the tests that need it: they are skipped there with the reason, and run on GitHub (vault: Tests all green, rule 3)."""
import os
import tempfile

PC = os.name == 'nt'


def _can_link():
    with tempfile.TemporaryDirectory() as folder:
        try:
            os.symlink('target', os.path.join(folder, 'link'))
            return True
        except (OSError, NotImplementedError):
            return False


NO_SYMLINKS = PC and not _can_link()
LINKS_REASON = 'this PC may not make symbolic links; runs on GitHub'
MODE_REASON = 'Windows keeps no executable bit; runs on GitHub'
