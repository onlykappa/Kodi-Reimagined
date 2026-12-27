"""Use the app's existing source picker without invoking Umbrella."""
import os,sys
from reimagined_words import t
sys.path.insert(0,os.path.join(os.path.dirname(__file__),'resources','lib'))

def failed(xbmcgui,no_sources):
    """What to do after a failed stream: 'another', 'again' or '' (closed). Windows: the approved card with the board popups-06 choices;
    elsewhere, or when the card cannot open, Kodi's box as before (and nothing more)."""
    if os.name=='nt':
        try:
            import win_dialogs
            return win_dialogs.stream_failed(no_sources)
        except Exception:pass
    if no_sources:xbmcgui.Dialog().ok(t('Stream'),t('No matching sources were found. Try again later.'))
    else:xbmcgui.Dialog().ok(t('Stream'),t('This source could not be opened. Try another version.'))
    return ''

def run():
    import base64,json,xbmc,xbmcgui,source_match,umbrella_picker,provider_fallback_hooks as hooks
    selected=None;same=False
    while True:
        try:
            if same and selected:
                # Try again: the same version once more.
                same=False;hooks.dispatch(selected);return
            value=json.loads(base64.urlsafe_b64decode(sys.argv[1]).decode())
            exp=source_match.expected(value['kind'],[value['title']],tmdb=value['tmdb'],year=value.get('year'),
                                      season=value.get('season'),episode=value.get('episode'))
            if not value['tmdb'] or not value['title']:raise ValueError('Missing title details')
            deck=umbrella_picker.load()
            selected=hooks._resolved(deck,exp,value['title'],'stream')
            if selected:
                hooks.dispatch(selected);return
            if failed(xbmcgui,True)=='again':continue
            return
        except hooks.broker().Canceled:return
        except Exception as error:
            xbmc.log('Kodi iOS integrated stream: '+type(error).__name__,xbmc.LOGWARNING)
            answer=failed(xbmcgui,False)
            if answer=='again' and selected:same=True;continue
            if answer in ('again','another'):
                # Try another version: the search again, which opens the versions to choose from.
                selected=None;continue
            return
if __name__=='__main__':run()
