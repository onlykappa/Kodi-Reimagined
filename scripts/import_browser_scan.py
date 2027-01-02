"""Explicit browser JSON importer for the matching experimental Kodi code only."""
import argparse
import json
from pathlib import Path
import sys
import shared_files
sys.path.insert(0, str(shared_files.LIB))
import browser_page_results

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--profile', required=True, help='Explicit Kodi profile directory; no automatic discovery')
    parser.add_argument('--file', required=True, type=Path)
    args = parser.parse_args()
    if args.file.stat().st_size > browser_page_results.MAX_JSON:
        raise SystemExit('Browser JSON is too large')
    payload = json.loads(args.file.read_text(encoding='utf-8'))
    imported = browser_page_results.import_scan(args.profile, payload)
    print(json.dumps({'imported': imported, 'checker_cache_seconds': 120,
                      'note': 'Use Check on UIndex in the matching experimental app code. No browser job is dispatched.'}))
