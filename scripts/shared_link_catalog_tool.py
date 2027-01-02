"""Explicit-profile import/export/compare for the shared Windows/mobile catalogue.

No networking. This does not install a browser connector or synchronize a cloud.
"""
import argparse
import json
from pathlib import Path
import sys
import shared_files

sys.path.insert(0, str(shared_files.LIB))
import shared_link_catalog as catalog


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('import', 'export', 'compare'))
    parser.add_argument('--profile', required=True)
    parser.add_argument('--file', required=True, help='Portable catalogue, or current search rows for compare')
    parser.add_argument('--title')
    parser.add_argument('--year', type=int)
    parser.add_argument('--season', type=int)
    parser.add_argument('--episode', type=int)
    args = parser.parse_args()
    if args.action == 'import':
        result = catalog.import_file(args.profile, args.file)
    elif args.action == 'export':
        result = catalog.export_file(args.profile, args.file)
    else:
        if not args.title or (args.year is None and (args.season is None or args.episode is None)):
            parser.error('compare requires --title and --year, or --season and --episode')
        with open(args.file, 'rb') as handle:
            raw = handle.read(catalog.MAX_BYTES + 1)
        if len(raw) > catalog.MAX_BYTES:
            parser.error('Current results file is too large')
        rows = json.loads(raw.decode('utf-8'))
        if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
            parser.error('Current results must be an array of metadata records')
        request = {'media_type': 'episode' if args.episode is not None else 'movie',
                   'title': args.title, 'year': args.year, 'season': args.season, 'episode': args.episode}
        found = catalog.discover_missing(args.profile, request, current=rows)
        result = {'new_unique_hashes': len(found), 'needs_availability_check': True, 'rows': found}
    print(json.dumps(result, ensure_ascii=True, allow_nan=False))


if __name__ == '__main__':
    main()
