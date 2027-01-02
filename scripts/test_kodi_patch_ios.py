"""Roadmap 2.4/2.5: the Kodi patch drops the "- " sub-setting prefix and sends number/PIN prompts to the iPhone's
keyboard on iOS only (other platforms keep Kodi's behaviour)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import unittest
from pathlib import Path

PATCH = (Path(__file__).resolve().parents[1] / 'migration/ios-portrait/kodi-21.3-portrait.patch').read_text()


class KodiPatch(unittest.TestCase):
    def section(self, path):
        start = PATCH.index('diff --git a/%s ' % path)
        end = PATCH.find('\ndiff --git ', start + 1)
        return PATCH[start:end if end > 0 else None]

    def test_sub_settings_have_no_dash_on_ios(self):
        s = self.section('xbmc/settings/dialogs/GUIDialogSettingsBase.cpp')
        self.assertIn('+#if defined(TARGET_DARWIN_EMBEDDED)', s)
        self.assertIn('+    label = indentation + label;', s)

    def test_a_dialog_that_left_is_drawn_away(self):
        """Android emulator, 2027-01-01: the welcome page stayed on the screen for 29 s after Back. A Python dialog is a CGUIMediaWindow or CGUIWindow, never a CGUIDialog, so the
        mark of CGUIDialog::DoProcess does not exist for it. It leaves the list in RemoveDialog(), before Remove(): both must note it, and only Process() may ask."""
        s = self.section('xbmc/guilib/GUIWindowManager.cpp')
        self.assertEqual(s.count('+      m_dialogTaken = true;') + s.count('+    m_dialogTaken = true;'), 2)
        self.assertEqual(s.count('+    MarkDirty();'), 1)
        self.assertLess(s.index('+    m_dialogTaken = false;'), s.index('+    MarkDirty();'))
        self.assertIn('CGUIWindowManager::Process(', s[:s.index('+    MarkDirty();')].rsplit('@@', 1)[1])
        self.assertIn('+  bool m_dialogTaken{false};', self.section('xbmc/guilib/GUIWindowManager.h'))

    def test_a_jump_does_not_wait_without_end_for_a_slow_server(self):
        """Android emulator, 2026-12-31: a server at 50 bytes a second, a jump a little ahead, then Stop: no answer for more than 60 s. CReadState::Seek waited for 32 KB without a limit."""
        s = self.section('xbmc/filesystem/CurlFile.cpp')
        self.assertIn('-    if (FillBuffer(m_bufferSize) != FILLBUFFER_OK)\n', s)
        self.assertIn('+    if (FillBuffer(m_bufferSize, 2000ms) != FILLBUFFER_OK)\n', s)
        loop = s[s.index('+int8_t CCurlFile::CReadState::FillBuffer('):]
        self.assertLess(loop.index('+  const XbmcThreads::EndTime<> endFill{limit};'), loop.index('+    if (limit > 0ms && endFill.IsTimePast())'))
        self.assertIn('+      return FILLBUFFER_NO_DATA;', loop)      # the caller, CCurlFile::Seek, connects anew then
        head = self.section('xbmc/filesystem/CurlFile.h')
        self.assertIn('limit = std::chrono::milliseconds::zero());', head)      # Kodi's other calls name no limit and stay as they were
        self.assertIn('+#include <chrono>', head)

    def test_number_and_pin_prompts_use_the_iphone_keyboard(self):
        s = self.section('xbmc/dialogs/GUIDialogNumeric.cpp')
        self.assertIn('+#include "guilib/GUIKeyboardFactory.h"', s)
        self.assertEqual(s.count('CGUIKeyboardFactory::ShowAndGetInput('), 2)
        self.assertIn('if (c >= \'0\' && c <= \'9\')', s)

    def test_kodis_ffmpeg_skips_mkv_attachment_data(self):
        """Roadmap 1B.1: the depends build patches its FFmpeg so an MKV's fonts/covers are not read before playing."""
        make = self.section('tools/depends/target/ffmpeg/Makefile')
        self.assertIn('+\tcd $(PLATFORM); patch -p1 -i ../kodi-ios-mkv-skip-attachments.patch', make)
        self.assertIn('kodi-ios-mkv-skip-attachments.patch\n', make.split('+DEPS = ')[1])
        ff = self.section('tools/depends/target/ffmpeg/kodi-ios-mkv-skip-attachments.patch')
        self.assertIn('++    { MATROSKA_ID_FILEDATA,     EBML_NONE },', ff)
        self.assertIn('+--- a/libavformat/matroskadec.c', ff)
        # the embedded patch is the same change the AirPlay FFmpeg uses
        airplay = (Path(__file__).resolve().parents[1] / 'migration/airplay-ios/ffmpeg-mkv-skip-attachments.patch').read_text()
        embedded = ''.join(l[1:] + '\n' for l in ff.split('@@ -0,0 +1,', 1)[1].splitlines()[1:])
        self.assertEqual(embedded, airplay)

    def test_plugin_rows_do_not_reload_when_a_video_starts_or_stops(self):
        """Roadmap 1D.1/1D.2: CDirectoryProvider::Announce refreshed every sort-less plugin row on OnPlay/OnResume/
        OnStop and on library updates; on iOS only the watch add-on's rows refresh, and not at the start."""
        s = self.section('xbmc/guilib/listproviders/DirectoryProvider.cpp')
        self.assertIn('+#if defined(TARGET_DARWIN_EMBEDDED)', s)
        self.assertIn('StartsWithNoCase(m_currentUrl, "plugin://")', s)
        self.assertIn('"plugin://plugin.video.kodi.ios.watch/"', s)
        self.assertIn('message != "OnStop"', s)
        self.assertIn('"action=cached"', s)
        self.assertIn('+#endif', s)

    def test_probe_limits_follow_the_connection_with_a_safe_retry(self):
        """Roadmap 1B.2: 3 MB / 3 s for http(s) sources, 20 MB / 10 s for files on the phone; one retry with FFmpeg's
        defaults if the short probe left a video stream without a picture size."""
        s = self.section('xbmc/cores/VideoPlayer/DVDDemuxers/DVDDemuxFFmpeg.cpp')
        self.assertIn('+      const int64_t probeBytes = probeRemote ? 3 * 1024 * 1024 : 20 * 1024 * 1024;', s)
        self.assertIn('+      const int64_t probeMicros = probeRemote ? 3000000 : 10000000;', s)
        self.assertIn('probeUrl.IsProtocol("http") || probeUrl.IsProtocol("https")', s)
        self.assertIn('+        av_opt_set_int(m_pFormatContext, "probesize", 5000000, 0);', s)
        self.assertIn('par->width == 0 || par->height == 0', s)
        self.assertIn('use_mfra_for', s)   # the earlier hunk of the same file is intact

    def test_build_script_rebuilds_a_cached_ffmpeg_once(self):
        script = (Path(__file__).resolve().parents[1] / 'migration/ios-portrait/build-kodi-ios.sh').read_text()
        self.assertIn('.ffmpeg-mkv-skip-', script)
        self.assertIn('rm -f "$DEPS/.depends-built"', script)


    def test_only_an_open_video_turns_the_phone_landscape(self):
        # ISSUE-618 (r38): OnPlay / OnResume come first for a resolver's placeholder item and turned the phone for a second.
        s = self.section('xbmc/platform/darwin/ios-common/AnnounceReceiver.mm')
        self.assertIn('+  if (msg == "OnAVStart")', s)
        self.assertNotIn('msg == "OnPlay" || msg == "OnResume")\n+  {', s)
        self.assertNotIn('OnAVStart" || msg == "OnPlay"', s)
        self.assertIn('else if (msg == "OnStop")', s)


if __name__ == '__main__':
    unittest.main()
