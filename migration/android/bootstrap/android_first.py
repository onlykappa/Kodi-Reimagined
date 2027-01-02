"""Android only: the first line of the app's service. A Home row without a service makes TMDb Helper ask "TMDbHelper Sync Provider"; during the first set-up nobody can answer it,
and the set-up gave up after 30 s (emulator round 52436008984). "Ask me later" is said before anything else is loaded. provider_question.skin_loaded closes the question if it came first."""


def run():
    try:
        import xbmcgui
        import provider_question
        provider_question.later(xbmcgui.Window(10000))
    except Exception:      # noqa: BLE001  the service must start; its own guards follow
        pass
