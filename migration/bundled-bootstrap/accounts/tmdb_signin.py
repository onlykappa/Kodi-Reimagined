"""TMDb Helper's Trakt progress interface, presented with the existing branded sheet.

Only presentation changes; TMDb Helper still owns its device-code polling and token.
"""
import os,threading
from reimagined_words import t

def progress(code,expires):
    import xbmc,xbmcgui,xbmcaddon,signin_dialogs
    class Progress:
        def __init__(self):
            self.cancelled=False;self.window=None;self.closed=False
            owner=self
            class Sheet(xbmcgui.WindowXMLDialog):
                def onInit(self):
                    self.getControl(204).setLabel(signin_dialogs.spaced(code))
                    owner.window=self
                    if owner.closed:self.close()
                def onClick(self,ident):
                    if ident==207:
                        import native_open
                        if not native_open.open_url('https://trakt.tv/activate'):
                            __import__('win_dialogs').wrap(xbmcgui.Dialog()).ok(t('Sign in to Trakt'),t('Open trakt.tv/activate on another device and enter the code shown here.'))
                    elif ident in (201,206,208):owner.cancelled=True;self.close()
                def onAction(self,action):
                    if action.getId() in (9,10,92,110):owner.cancelled=True;self.close()
            self.sheet=Sheet
            threading.Thread(target=self.show,daemon=True).start()
        def show(self):
            try:
                import tool_windows
                if not self.closed:tool_windows.show(self.sheet,'IOSSignInTMDb.xml')
            except Exception as error:
                xbmc.log('Kodi iOS TMDb sign-in sheet: '+type(error).__name__,xbmc.LOGWARNING)
            finally:
                if not self.closed:self.cancelled=True
        def iscanceled(self):return self.cancelled
        def update(self,percent):pass  # TMDb Helper controls expiry and closes on success.
        def close(self):
            self.closed=True
            if self.window:self.window.close()
    return Progress()
