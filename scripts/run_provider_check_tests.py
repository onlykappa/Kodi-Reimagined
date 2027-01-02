"""Run provider regressions OFFLINE in separate interpreters (standard library).

Old suites install module-global gate fakes. Isolation is required, otherwise
one suite changes the meaning of another suite's VPN tests. Network methods are
blocked before importing each suite; a test may replace them with its own fake.
"""
import argparse
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
SUITES = ('test_uindex', 'test_stream_providers',
          'test_check_verdict', 'test_provider_checks', 'test_provider_address_search',
          'test_provider_native14', 'test_provider_pack14', 'test_repair_results',
          'test_provider_starter', 'test_torrent_gate', 'test_providers_page', 'test_providers_board',
          'test_browser_catalog', 'test_browser_page_results', 'test_shared_link_catalog',
          'test_browser_native_bridge', 'test_browser_catalogue_scan', 'test_catalogue_drive_sync',
          'test_saved_sources', 'test_reimagined_settings', 'test_own_pipeline',
          'test_chrome_connector_setup', 'test_chrome_worker', 'test_check_project_browser',
          'test_page_guard', 'test_hosted_sources', 'test_hosted_providers', 'test_hosted_transport',
          'test_hosted_vpn', 'test_hosted_profile', 'test_stremio_source', 'test_stremio_111477',
          'test_stremio_hosted_pipeline', 'test_stremio_source_app_path', 'test_stremio_filters',
          'test_hosted_windows_repair', 'test_sootio_http', 'test_repair_self',
          'test_free_http_gate', 'test_fallback_gate', 'test_fallback_imdb',
          'test_fallback_limits', 'test_repair_follow', 'test_repair_history',
          'test_saved_links_backend', 'test_hosted_backend', 'test_catalogue_refresh', 'test_provider_discovery',
          'test_catalogue_service')
BOOT = r'''
import runpy, socket, sys, urllib.request
def offline(*args, **kwargs):
    raise AssertionError('Unexpected network operation in offline provider tests')
socket.create_connection = offline
socket.socket.connect = offline
socket.socket.connect_ex = offline
socket.socket.sendto = offline
socket.socket.sendall = offline
urllib.request.urlopen = offline
sys.argv = [sys.argv[1]]
runpy.run_path(sys.argv[0], run_name='__main__')
'''


def run(report=None):
    results = []
    for name in SUITES:
        path = ROOT / 'scripts' / (name + '.py')
        process = subprocess.run([sys.executable, '-B', '-c', BOOT, str(path)],
                                 cwd=str(ROOT), capture_output=True, text=True, timeout=120)
        output = process.stdout + process.stderr
        count = re.search(r'Ran (\d+) tests?', output)
        result = {'suite': name, 'passed': process.returncode == 0,
                  'tests': int(count.group(1)) if count else 0}
        results.append(result)
        print('%s: %s (%d tests)' % (name, 'PASS' if result['passed'] else 'FAIL', result['tests']), flush=True)
        if not result['passed']:
            print(output, flush=True)
    data = {'python': sys.version.split()[0], 'offline': True, 'isolated_suites': True,
            'passed': all(row['passed'] for row in results), 'tests': sum(row['tests'] for row in results), 'suites': results}
    if report:
        Path(report).write_text(json.dumps(data, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(data), flush=True)
    return 0 if data['passed'] else 1


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report')
    raise SystemExit(run(parser.parse_args().report))
