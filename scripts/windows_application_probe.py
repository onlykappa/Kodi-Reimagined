"""Actual Windows Kodi acceptance for the assembled application and workers.

Uses the real pinned payload, no fixture metadata/accounts/torrents. Staging stays
in RUNNER_TEMP. Only account-free diagnostic summaries/logs are artifacts.
"""
import json
import os
from pathlib import Path
import shutil
import subprocess
import time
import urllib.request
import xml.etree.ElementTree as ET
from windows_initialize import ROOT,ID,stage
from windows_runtime_probe import download,rpc,wait_for
from windows_payload import build


def main():
    if os.name!='nt':raise RuntimeError('Requires native Windows')
    work=Path(os.environ['RUNNER_TEMP'])/'windows-application-probe';work.mkdir()
    evidence=ROOT/'windows-application-evidence';evidence.mkdir(exist_ok=True)
    install=work/'Kodi';process=None
    result={'evidence':'native Windows Kodi; real pinned application payload', 'passed':False}
    try:
        spec=json.loads((ROOT/'migration/windows/foundation.json').read_text(encoding='utf-8'))
        installer=work/'kodi.exe';download(spec,installer)
        subprocess.run([str(installer),'/S','/D='+str(install)],check=True,timeout=180)
        print('Windows application: acquiring pinned sources',flush=True)
        source=build(work/'payload')
        print('Windows application: staging real payload',flush=True)
        manifest=stage(install,source)
        result['registered_addons']=sorted(manifest['addons'])
        result['payload_revision']=manifest['revision']
        profile=install/'portable_data/userdata'
        settings=profile/'guisettings.xml';tree=ET.parse(settings)
        for key,value in [('services.webserver','true'),('services.webserverport','18765'),
                          ('services.webserverauthentication','false'),('services.esallinterfaces','false'),
                          ('videoscreen.screenmode','WINDOW')]:
            ET.SubElement(tree.getroot(),'setting',id=key).text=value
        tree.write(settings,encoding='utf-8',xml_declaration=True)
        def workers_ready():
            status=json.loads((profile/'addon_data'/ID/'workers.json').read_text(encoding='utf-8'))
            workers=status['workers']
            if len(workers)!=7 or any(x['state']!='running' or x.get('retries') for x in workers.values()):
                raise RuntimeError('Application workers not healthy: '+json.dumps(workers))
            return workers
        for name in ('fresh','restart'):
            receipt=profile/'addon_data'/ID/'workers.json'
            if receipt.exists():receipt.unlink()
            print('Windows application: launching '+name,flush=True)
            process=subprocess.Popen([str(install/'kodi.exe'),'-p'],cwd=install)
            result[name+'_application']=wait_for(lambda:rpc('Application.GetProperties',{'properties':['version']}),process)
            result[name+'_workers']=wait_for(workers_ready,process,120)
            print('Windows application: workers ready for '+name,flush=True)
            # Keep services running long enough to expose deferred import/worker failures.
            time.sleep(35)
            result[name+'_settled_workers']=workers_ready()
            state=json.loads((profile/'addon_data'/ID/'startup.json').read_text(encoding='utf-8'))
            if state['initialization']!='completed':raise RuntimeError('Initialization failed')
            def engine_http():
                with urllib.request.urlopen('http://127.0.0.1:18220/torrents/list',timeout=5) as response:
                    json.load(response)  # Real engine API, not an optional web UI.
                    return response.status
            result[name+'_engine_http']=wait_for(engine_http,process,45)
            rpc('Application.Quit');process.wait(timeout=45)
            result[name+'_exit']=process.returncode
        result['passed']=True
    except Exception as error:
        result['error']=type(error).__name__+': '+str(error)
    finally:
        if process is not None and process.poll() is None:
            process.terminate();process.wait(timeout=30)
        # Never publish a payload or account configuration from this diagnostic job.
        for path in (install/'portable_data').glob('kodi*.log'):shutil.copy2(path,evidence/path.name)
        for path in (install/'portable_data').rglob('elementum.log'):
            shutil.copy2(path,evidence/'elementum.log')
        for name in ('startup.json','workers.json'):
            path=install/'portable_data/userdata/addon_data'/ID/name
            if path.exists():shutil.copy2(path,evidence/name)
        (evidence/'result.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
        print(json.dumps(result,indent=2))
        log=evidence/'kodi.log'
        if log.exists():
            # Actionable startup errors without dumping provider/config payloads.
            for line in log.read_text(encoding='utf-8',errors='replace').splitlines():
                if any(word in line for word in ('Windows worker','Kodi Windows','Error Type:','Error Contents:')):
                    print(line.encode('ascii','backslashreplace').decode('ascii'))
    return 0 if result['passed'] else 1


if __name__=='__main__':raise SystemExit(main())
