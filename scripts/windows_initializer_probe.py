"""Native Windows initializer smoke with an explicitly synthetic upstream skin.

This proves automatic service registration and the embedded Python 3.8 path.
It does not prove the complete application payload or its custom UI/dependencies.
"""
import json
import os
from pathlib import Path
import shutil
import subprocess
import time
import xml.etree.ElementTree as ET
from windows_initialize import stage, ROOT, ID, SKIN
from windows_runtime_probe import download, rpc, wait_for


def main():
    if os.name != 'nt':raise RuntimeError('Requires Windows')
    work = Path(os.environ['RUNNER_TEMP']) / 'windows-initializer-smoke'
    work.mkdir()
    evidence = ROOT / 'windows-initializer-evidence';evidence.mkdir(exist_ok=True)
    install, source = work / 'Kodi', work / 'input'
    result = {'evidence': 'native Windows Kodi; synthetic upstream skin payload', 'passed': False}
    process = None
    try:
        spec = json.loads((ROOT / 'migration/windows/foundation.json').read_text())
        installer = work / 'kodi.exe';download(spec, installer)
        subprocess.run([str(installer), '/S', '/D=' + str(install)], check=True, timeout=180)
        source.mkdir()
        shutil.copytree(install / 'addons/skin.estuary', source / SKIN)
        descriptor = source / SKIN / 'addon.xml'
        tree = ET.parse(descriptor);tree.getroot().set('id', SKIN)
        # Upstream Estuary calls its XML folder 'xml'; the application contract
        # uses 1080i. Adapt only this explicitly synthetic test payload.
        if (source / SKIN / 'xml').exists():
            (source / SKIN / 'xml').rename(source / SKIN / '1080i')
            for resolution in tree.getroot().iter('res'):
                if resolution.get('folder') == 'xml':resolution.set('folder', '1080i')
        tree.write(descriptor, encoding='utf-8', xml_declaration=True)
        stage(install, source)
        profile = install / 'portable_data/userdata'
        settings = profile / 'guisettings.xml';tree = ET.parse(settings)
        for key, value in [('services.webserver','true'),('services.webserverport','18765'),
                           ('services.webserverauthentication','false'),('services.esallinterfaces','false'),
                           ('videoscreen.screenmode','WINDOW')]:
            ET.SubElement(tree.getroot(), 'setting', id=key).text=value
        tree.write(settings, encoding='utf-8', xml_declaration=True)
        sentinel = profile / 'synthetic-library-sentinel';sentinel.write_text('preserve')
        receipt = profile / 'addon_data' / ID / 'startup.json'
        def ready():
            value=json.loads(receipt.read_text(encoding='utf-8'))
            if value['initialization'] != 'completed':raise RuntimeError('Not initialized')
            return value
        for launch in ('fresh', 'restart'):
            process=subprocess.Popen([str(install / 'kodi.exe'), '-p'], cwd=install)
            result[launch]=wait_for(ready, process)
            result[launch+'_application']=wait_for(lambda:rpc('Application.GetProperties', {'properties':['version']}),process)
            rpc('Application.Quit');process.wait(timeout=45)
            if launch=='fresh':
                state=json.loads(receipt.read_text(encoding='utf-8'))
                state['initialization']='in_progress'  # interruption recovery, no stale success
                receipt.write_text(json.dumps(state),encoding='utf-8')
        result['data_preserved']=sentinel.read_text()=='preserve'
        result['passed']=result['data_preserved'] and result['restart']['onboarding']=='pending'
    except Exception as error:
        result['error']=type(error).__name__ + ': ' + str(error)
    finally:
        if process is not None and process.poll() is None:
            process.terminate();process.wait(timeout=30)
        for path in (install / 'portable_data').glob('kodi*.log'):
            shutil.copy2(path,evidence / path.name)
        (evidence / 'result.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
        print(json.dumps(result,indent=2))
    return 0 if result['passed'] else 1


if __name__=='__main__':raise SystemExit(main())
