"""Prebuilt site/address search for the beta Settings router. No page replacement.

Uses Kodi's existing searchable selection and scrollable text dialogs. No network
probe, unknown-domain discovery or credential display is performed here.
"""
import time
import provider_upstreams


def detail(row):
    lines = [row['name'], '', 'Approved addresses:']
    lines.extend(row['origins'] or ('Not documented',))
    readiness = {'registry-only': 'Registry only', 'ready': 'Ready for beta testing', 'existing': 'Existing provider', 'configuration-required': 'Configuration needed', 'supported-access-required': 'Supported access needed', 'recent-feed-only': 'Recent feed only'}
    lines += ['', 'Status: ' + readiness.get(row['readiness'], 'Needs review')]
    if 'documented' in row:
        lines.append('Documented for this service: ' + ('Yes' if row['documented'] else 'Not established'))
    if row.get('advisor_reported'):
        lines.append('Advisor-reported relationship; verify against the beta.')
    if row.get('observed_at'):
        lines.append('Last observed: ' + time.strftime('%Y-%m-%d %H:%M', time.localtime(row['observed_at'])))
    lines += ['', 'Coverage may be partial. Reported names do not authorize new addresses.',
              'Discovery status does not prove playback.']
    return '\n'.join(lines)


def run(profile, service=None, query=None):
    import xbmcgui
    from reimagined_words import t
    dialog = xbmcgui.Dialog()
    query = dialog.input(t('Find provider sites')) if query is None else query
    while True:
        rows = provider_upstreams.settings_rows(profile, query, service)
        config = service == 'mediafusion'
        actions = [t('Search sites and addresses')] + ([t('Configure MediaFusion')] if config else [])
        choice = dialog.select(t('Provider sites'), actions + [r['name'] for r in rows])
        if choice < 0:
            return
        if choice == 0:
            query = dialog.input(t('Find provider sites'))
        elif config and choice == 1:
            import provider_addresses
            value = dialog.input(t('MediaFusion configuration'), option=xbmcgui.ALPHANUM_HIDE_INPUT)
            if value:
                try:
                    if not provider_addresses.configure(profile, value):
                        dialog.ok(t('MediaFusion'), t('The configuration could not be saved.'))
                except ValueError:
                    dialog.ok(t('MediaFusion'), t('Use the configuration value from your own MediaFusion setup.'))
        else:
            row = rows[choice - len(actions)]
            import provider_addresses
            current = provider_addresses.origins(row['id'], profile, row['origins'])
            row = dict(row, origins=current)
            dialog.textviewer(t('Provider site'), detail(row))
