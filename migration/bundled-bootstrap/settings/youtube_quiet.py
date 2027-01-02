"""The packed YouTube add-on asks its set-up questions on its first video, and on a phone that is a trailer. They are marked as asked, as on Windows
(kept_addons.quiet_youtube), only while they never ran: someone who already uses YouTube keeps their settings. No Google sign-in is needed or asked for."""
YOUTUBE = 'plugin.video.youtube'
ASKED = 1767970800      # YouTube's own "done" number (abstract_settings.setup_wizard_enabled)


def quiet(addon, log):
    """addon: xbmcaddon.Addon. -> True when it was marked now."""
    try:
        youtube = addon(YOUTUBE)
        if youtube.getSettingInt('kodion.setup_wizard.forced_runs'):
            return False
        youtube.setSettingBool('kodion.setup_wizard', False)
        youtube.setSettingInt('kodion.setup_wizard.forced_runs', ASKED)
        log('YouTube will not ask its set-up questions on the first trailer')
        return True
    except Exception as error:      # noqa: BLE001  a trailer is never worth a failed start
        log('YouTube set-up not marked (%s)' % type(error).__name__)
        return False
