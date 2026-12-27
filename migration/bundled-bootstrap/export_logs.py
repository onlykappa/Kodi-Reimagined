"""Save a build-labelled diagnostic log to Files without uploading it anywhere."""
import os,sys
from pathlib import Path
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'resources','lib'))
import diagnostics,updates
from reimagined_words import t

def run():
 import xbmc,xbmcgui,xbmcvfs
 root=Path(__file__).resolve().parent
 profile=Path(xbmcvfs.translatePath('special://profile/'))
 home=Path(xbmcvfs.translatePath('special://home/'))
 destination=updates.updates_folder(home).with_name(t('Kodi Logs'))
 if os.name=='nt':
  # PC #119 T018: the log went to a folder inside the install, the box talked about the iPhone's Files app and closed itself after 6 s. On Windows it goes to Documents\Kodi Logs
  # (easy to find, and not lost when the portable folder is replaced) and the box names the full path and stays until it is closed.
  documents=Path(os.path.expanduser('~'))/t('Documents')
  if documents.is_dir():destination=documents/t('Kodi Logs')
 try:
  dest=diagnostics.export(root,profile,xbmcvfs.translatePath('special://logpath/'),destination)
  if os.name=='nt':
   # Board popups-04 screen 1 (owner 2026-12-23): the text reader card, in its words.
   import text_reader
   text_reader.show(t('Diagnostic log saved'),t('Build ')+diagnostics.build_info(root)['build']+'\n\n[B]'+t('Saved in your Documents folder, Kodi Logs')+'[/B]\n'+dest.name+'\n\n'+t('Send this file when reporting a problem. Accounts, passwords and links are removed from it.'))
   return
  xbmcgui.Dialog().ok(t('Diagnostic log saved'),t('Build ')+diagnostics.build_info(root)['build']+' · '+dest.name+'\nFiles → On My iPhone → Kodi → Kodi Logs. Share this .log when reporting a problem.')
 except Exception as error:
  diagnostics.log_exception(xbmc,'log_export',error)
  __import__('win_dialogs').wrap(xbmcgui.Dialog()).ok(t('Could not save diagnostic log'),t('The original kodi.log is still available. ')+type(error).__name__)
if __name__=='__main__':run()
