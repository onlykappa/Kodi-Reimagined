"""Use the app's existing source picker without invoking Umbrella."""
import os,sys
from reimagined_words import t
sys.path.insert(0,os.path.join(os.path.dirname(__file__),'resources','lib'))

def failed(xbmcgui,no_sources,values=None):
    """What to do after a failed stream: 'another', 'again' or '' (closed). Windows: the approved card with the board popups-06 choices; a phone: the same words on its quality
    card (board mobile-02, screens 11 and 12). When no card can open, Kodi's box as before (and nothing more)."""
    if os.name=='nt':
        try:
            import win_dialogs
            return win_dialogs.stream_failed(no_sources)
        except Exception:pass
    else:
        try:return phone_failed(no_sources,values or {})
        except Exception:pass
    if no_sources:xbmcgui.Dialog().ok(t('Stream'),t('No matching sources were found. Try again later.'))
    else:xbmcgui.Dialog().ok(t('Stream'),t('This source could not be opened. Try another version.'))
    return ''

def phone_failed(no_sources,values,ops=None):
    import p2p_cards
    sheet=(ops or p2p_cards.Last()).sheet(values)
    try:
        import why_not
        if ops is None and why_not.offline():
            heading,body=why_not.words('offline',{})[:2]
            return {1:'again'}.get(sheet.message(heading,body,[t('Try again'),t('Close')]),'')
        if no_sources:
            return {1:'again'}.get(sheet.message(t('No sources found'),t('Nothing matched this title right now. Try again later.'),[t('Try again'),t('Close')]),'')
        return {1:'another',2:'again'}.get(sheet.message(t('Stream failed'),t('This version could not be opened. Try another one.'),
                                                         [t('Try another version'),t('Try again'),t('Close')]),'')
    finally:sheet.close()

def run():
    import base64,json,xbmc,xbmcgui,source_match,umbrella_picker,provider_fallback_hooks as hooks
    selected=None;same=False;value={}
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
            if failed(xbmcgui,True,value)=='again':continue
            return
        except hooks.broker().Canceled:return
        except Exception as error:
            xbmc.log('Kodi iOS integrated stream: '+type(error).__name__,xbmc.LOGWARNING)
            answer=failed(xbmcgui,False,value)
            if answer=='again' and selected:same=True;continue
            if answer in ('again','another'):
                # Try another version: the search again, which opens the versions to choose from.
                selected=None;continue
            return
if __name__=='__main__':run()
