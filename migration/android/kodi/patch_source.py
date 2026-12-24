"""Kodi 21.3's source with the iPhone app's shared changes, for Android.

  patch_source.py KODI_SOURCE IPHONE_PATCH

IPHONE_PATCH is migration/ios-portrait/kodi-21.3-portrait.patch of the base commit (migration/android/foundation.json). There is no second
copy of it: the parts that are Apple's own (iOS app shell, window system, build recipes) are left out, everything in shared files is applied
unchanged. Two of the shared changes are switched on for Apple phones only; they are how the pages look and behave, so Android gets them too.
EDITS holds what Android needs differently.
"""
from pathlib import Path
import subprocess
import sys

APPLE = ('tools/depends/*', 'xbmc/platform/darwin/*', 'xbmc/windowing/ios/*')
ONLY, ALSO = '#if defined(TARGET_DARWIN_EMBEDDED)\n', '#if defined(TARGET_DARWIN_EMBEDDED) || defined(TARGET_ANDROID)\n'
# file, the iPhone change's own first comment line below the condition
SHARED = (
    ('xbmc/guilib/listproviders/DirectoryProvider.cpp', '    // Kodi-iOS (performance 1D.1/1D.2):'),       # rows keep their items when a video starts
    ('xbmc/settings/dialogs/GUIDialogSettingsBase.cpp', '    // Kodi-iOS: sub-settings sit in their group'),  # no "- " before sub-settings
)

# file, old, new
EDITS = (
    # The NDK's std::ofstream does not compile with Kodi's 64-bit file offsets below Android 7 (build 51480929213: 'fseeko' undeclared).
    ('xbmc/dialogs/GUIDialogKaiToast.cpp', '#include <ctime>\n#include <fstream>\n', '#include <cstdio>\n#include <ctime>\n'),
    ('xbmc/dialogs/GUIDialogKaiToast.cpp', '''  std::ofstream out(dir + "toasts.jsonl", std::ios::out | std::ios::app | std::ios::binary);
  if (!out)
    return false;
  out << line << '\\n';
  out.flush();
  return static_cast<bool>(out);
''', '''  line += '\\n';
  FILE* out = fopen((dir + "toasts.jsonl").c_str(), "ab");
  if (!out)
    return false;
  const bool written = fwrite(line.data(), 1, line.size(), out) == line.size();
  return fclose(out) == 0 && written;
'''),
    # The iPhone's own touch code tells a list how far the finger has moved when a drag starts, so it knows whether the drag runs along it or
    # across it. Android's drags start here, without that.
    ('xbmc/input/touch/generic/GenericTouchInputHandler.cpp', '#include "GenericTouchInputHandler.h"\n',
     '#include "GenericTouchInputHandler.h"\n\n#include "GenericTouchActionHandler.h"\n'),
    ('xbmc/input/touch/generic/GenericTouchInputHandler.cpp',
     '          result = OnTouchGestureStart(m_pointers[pointer].down.x, m_pointers[pointer].down.y);\n',
     '''          result = CGenericTouchActionHandler::GetInstance().OnTouchGestureStart(
              m_pointers[pointer].down.x, m_pointers[pointer].down.y,
              x - m_pointers[pointer].down.x, y - m_pointers[pointer].down.y);
'''),
    # Video turns the screen sideways and the pages stand upright again when it ends (owner, DEC-AND-005), as the iPhone's r11 change does in its
    # own Objective-C. Kodi asks Android for the direction; Android then gives Kodi's view its new size, and Kodi lays everything out again on
    # its own render thread. OnAVStart, not OnPlay: a "getting ready" clip must not turn the phone (iPhone r38, ISSUE-618).
    ('xbmc/platform/android/activity/JNIMainActivity.h', '  static void registerMediaButtonEventReceiver();\n',
     '  static void setRequestedOrientation(int orientation);\n  static void registerMediaButtonEventReceiver();\n'),
    ('xbmc/platform/android/activity/JNIMainActivity.cpp', 'void CJNIMainActivity::_onVolumeChanged(',
     '''void CJNIMainActivity::setRequestedOrientation(int orientation)
{
  call_method<void>(m_context, "setRequestedOrientation", "(I)V", static_cast<jint>(orientation));
}

void CJNIMainActivity::_onVolumeChanged('''),
    ('xbmc/platform/android/activity/XBMCApp.cpp', '''using namespace std::chrono_literals;

std::shared_ptr<CNativeWindow>''', '''using namespace std::chrono_literals;

namespace
{
std::atomic<bool> s_videoSideways{false};
std::atomic<int> s_viewWidth{0};
std::atomic<int> s_viewHeight{0};

void TurnForVideo(bool sideways)
{
  if (s_videoSideways.exchange(sideways) == sideways)
    return;
  CLog::Log(LOGINFO, "Video orientation: {}", sideways ? "landscape" : "portrait");
  // ActivityInfo.SCREEN_ORIENTATION_SENSOR_LANDSCAPE (either side up), SCREEN_ORIENTATION_SENSOR_PORTRAIT
  CXBMCApp::setRequestedOrientation(sideways ? 6 : 7);
}

// Kodi's application thread, which also renders.
void ApplyTurnedScreen(void*)
{
  auto* winSystem = dynamic_cast<CWinSystemAndroid*>(CServiceBroker::GetWinSystem());
  if (winSystem)
    winSystem->ScreenTurned(s_viewWidth, s_viewHeight);
}
} // namespace

std::shared_ptr<CNativeWindow>'''),
    ('xbmc/platform/android/activity/XBMCApp.cpp', '#include <memory>\n#include <mutex>\n#include <sstream>\n', '#include <atomic>\n#include <memory>\n#include <mutex>\n#include <sstream>\n'),
    ('xbmc/platform/android/activity/XBMCApp.cpp', '''    else if (message == "OnStop")
      OnPlayBackStopped();
''', '''    else if (message == "OnStop")
    {
      TurnForVideo(false);
      OnPlayBackStopped();
    }
'''),
    ('xbmc/platform/android/activity/XBMCApp.cpp', '''    else if (message == "OnAVStart")
    {
''', '''    else if (message == "OnAVStart")
    {
      const auto appPlayer = CServiceBroker::GetAppComponents().GetComponent<CApplicationPlayer>();
      TurnForVideo(appPlayer && appPlayer->IsPlayingVideo());
'''),
    ('xbmc/platform/android/activity/XBMCApp.cpp', '''void CXBMCApp::surfaceChanged(CJNISurfaceHolder holder, int format, int width, int height)
{
  android_printf("%s: ", __PRETTY_FUNCTION__);
''', '''void CXBMCApp::surfaceChanged(CJNISurfaceHolder holder, int format, int width, int height)
{
  android_printf("%s: %dx%d", __PRETTY_FUNCTION__, width, height);
  s_viewWidth = width;
  s_viewHeight = height;
  const auto messenger = CServiceBroker::GetAppMessenger();
  if (m_firstrun || !messenger)
    return; // Kodi reads the size itself when it starts
  static KODI::MESSAGING::ThreadMessageCallback callback = {ApplyTurnedScreen, nullptr};
  messenger->PostMsg(TMSG_CALLBACK, -1, -1, static_cast<void*>(&callback));
'''),
    # Kodi threw its window away on a resize, "because we are fixed in fullscreen landscape mode". The view keeps the same one when the phone turns.
    ('xbmc/platform/android/activity/XBMCApp.cpp', '''  m_window.reset();
  // no need to do anything because we are fixed in fullscreen landscape mode
''', ''),
    ('xbmc/windowing/android/WinSystemAndroid.h', '  void UpdateDisplayModes();\n',
     '  void UpdateDisplayModes();\n  /*! \\brief The view has a new size (the phone turned): lay Kodi out again. Kodi\'s application thread only. */\n  void ScreenTurned(int width, int height);\n'),
    ('xbmc/windowing/android/WinSystemAndroid.cpp', 'bool CWinSystemAndroid::Minimize()\n', '''void CWinSystemAndroid::ScreenTurned(int width, int height)
{
  if (!m_android || !m_bWindowCreated || width < 1 || height < 1 ||
      !m_android->SetWindowSize(width, height))
    return;

  UpdateResolutions(true);
  RESOLUTION_INFO res;
  if (!m_android->GetNativeResolution(&res))
    return;
  GetGfxContext().ResetOverscan(res);
  CDisplaySettings::GetInstance().GetResolutionInfo(RES_DESKTOP) = res;
  GetGfxContext().SetVideoResolution(RES_DESKTOP, true);
  CLog::Log(LOGINFO, "Screen turned: {} x {}", GetGfxContext().GetWidth(), GetGfxContext().GetHeight());
}

bool CWinSystemAndroid::Minimize()
'''),
    ('xbmc/windowing/android/AndroidUtils.h', '  bool UpdateDisplayModes();\n',
     '  bool UpdateDisplayModes();\n  /*! \\brief Take the view\'s new size. Returns false when it is the size Kodi already uses. */\n  bool SetWindowSize(int width, int height);\n'),
    ('xbmc/windowing/android/AndroidUtils.cpp', 'bool CAndroidUtils::UpdateDisplayModes()\n', '''bool CAndroidUtils::SetWindowSize(int width, int height)
{
  // A screen that is wide by nature (a TV) has its own list of modes and never turns.
  if (s_hasModeApi || (width == m_width && height == m_height))
    return false;
  m_width = width;
  m_height = height;
  return true;
}

bool CAndroidUtils::UpdateDisplayModes()
'''),
)


def android(text, comment):
    if text.count(ONLY + comment) != 1:
        raise ValueError('The iPhone change moved: ' + comment.strip())
    return text.replace(ONLY + comment, ALSO + comment)


def apply(source, patch):
    source, patch = Path(source), Path(patch).resolve()
    command = ['git', '-C', str(source), 'apply', *('--exclude=' + name for name in APPLE)]
    subprocess.run([*command, '--check', str(patch)], check=True)
    subprocess.run([*command, str(patch)], check=True)
    for name, comment in SHARED:
        path = source / name
        path.write_text(android(path.read_text(encoding='utf-8'), comment), encoding='utf-8')
    for name, old, new in EDITS:
        text = (source / name).read_text(encoding='utf-8')
        if text.count(old) != 1:
            raise ValueError('%s changed: %s' % (name, old.strip().splitlines()[0]))
        (source / name).write_text(text.replace(old, new), encoding='utf-8')
    changed = subprocess.run(['git', '-C', str(source), 'status', '--porcelain'], check=True, capture_output=True, text=True).stdout
    if any(line[3:].startswith(tuple(name.rstrip('*') for name in APPLE)) for line in changed.splitlines()):
        raise ValueError('An Apple-only file was changed')
    return changed


if __name__ == '__main__':
    print(apply(*sys.argv[1:3]))
