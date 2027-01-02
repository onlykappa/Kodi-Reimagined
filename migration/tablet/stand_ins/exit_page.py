"""Stands in for Windows' exit page: an app on a tablet is left by the system's own gesture. install_help.py only asks whether something is being copied."""


def transfers(window):
    """How many transfers run, from the same Home properties the bell reads (0 when none); as in the Windows add-on."""
    if not window.getProperty('Notices.Active'):
        return 0
    try:
        return max(1, int(window.getProperty('Notices.Count') or 1))
    except ValueError:
        return 1
