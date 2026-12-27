"""The P2P card's Details sheet: every fact the "Finding peers" card knows, one row each, read from Home's IOSTorrent.DetailRows.
RunScript(service.kodi.ios.bootstrap,peer_details). Logic is resources/lib/peer_card.py (details)."""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'resources', 'lib'))
import choice_sheet
from reimagined_words import t


def rows_from(raw):
    """Sheet rows from the JSON the card published: read-only, nothing to tap."""
    try:
        data = json.loads(raw or '[]')
    except ValueError:
        data = []
    return [{'label': str(a), 'detail': str(b), 'inert': True, 'plain': True} for a, b in (r for r in data if isinstance(r, (list, tuple)) and len(r) == 2)]


def main():
    import xbmcgui
    raw = xbmcgui.Window(10000).getProperty('IOSTorrent.DetailRows')
    rows = rows_from(raw)
    if rows:
        choice_sheet.choose({'heading': t('Details'), 'sub': t('What the card knows right now'), 'rows': rows[:choice_sheet.MAX_ROWS], 'button': t('Close')})


if __name__ == '__main__':
    main()
