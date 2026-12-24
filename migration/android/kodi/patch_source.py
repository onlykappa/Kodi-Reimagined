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
    # Android 11: the first touch brought the phone's own buttons out, over the tab bar, and was lost to the app (runs 51497732150 and 51502330512).
    # Kodi asks for "only by a swipe" in the way that came with Android 11, and there the older flag for the same thing decides (Android 12 dropped
    # "by a touch"). Both are said, each time the app has come to the front; this runs after Kodi's own Java.
    ('xbmc/platform/android/activity/XBMCApp.cpp', 'void CXBMCApp::onGainFocus()\n{\n', '''void CXBMCApp::HideButtonsCallback(void*)
{
  JNIEnv* env = xbmc_jnienv();
  if (env->PushLocalFrame(16) != 0)
  {
    env->ExceptionClear();
    return;
  }
  const auto method = [env](const char* type, const char* name, const char* signature) -> jmethodID {
    jclass found = env->ExceptionCheck() ? nullptr : env->FindClass(type);
    return found ? env->GetMethodID(found, name, signature) : nullptr;
  };
  jmethodID getWindow = method("android/app/Activity", "getWindow", "()Landroid/view/Window;");
  jmethodID getDecorView = method("android/view/Window", "getDecorView", "()Landroid/view/View;");
  jmethodID setVisibility = method("android/view/View", "setSystemUiVisibility", "(I)V");
  if (getWindow && getDecorView && setVisibility)
  {
    jobject window = env->CallObjectMethod(Get().m_activity->clazz, getWindow);
    jobject decor = window && !env->ExceptionCheck() ? env->CallObjectMethod(window, getDecorView) : nullptr;
    // the flags of Kodi's Java before Android 11: LAYOUT_STABLE, LAYOUT_HIDE_NAVIGATION, LAYOUT_FULLSCREEN, HIDE_NAVIGATION, FULLSCREEN, IMMERSIVE_STICKY
    if (decor && !env->ExceptionCheck())
      env->CallVoidMethod(decor, setVisibility, 0x100 | 0x200 | 0x400 | 0x2 | 0x4 | 0x1000);
  }
  if (env->ExceptionCheck())
    env->ExceptionClear();
  env->PopLocalFrame(nullptr);
  android_printf("Buttons: only by a swipe");
}

void CXBMCApp::onGainFocus()
{
  if (CJNIBase::GetSDKVersion() == 30)
    runNativeOnUiThread(HideButtonsCallback, nullptr);
'''),
    ('xbmc/platform/android/activity/XBMCApp.h', '  static void KeepScreenOnCallback(void* onVariant);\n', '  static void KeepScreenOnCallback(void* onVariant);\n  static void HideButtonsCallback(void*);\n'),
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
  ADDON::CSkinInfo::SetPhoneSideways(width > height);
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
    # Kodi picks a page's layout when it loads the page, and Home is loaded again as a video closes, while the phone is still sideways: Home then
    # stood upright in the sideways layout (run 51493682735). Pages, and the includes they are built from, always come from the upright folder;
    # what belongs to a video (the player's own windows and every dialog) follows the screen as before.
    ('xbmc/windowing/android/WinSystemAndroid.cpp', '#include "ServiceBroker.h"\n#include "WinEventsAndroid.h"\n',
     '#include "ServiceBroker.h"\n#include "WinEventsAndroid.h"\n#include "addons/Skin.h"\n'),
    ('xbmc/addons/Skin.h', '''                          RESOLUTION_INFO* res = nullptr,
                          const std::string& baseDir = "") const;
''', '''                          RESOLUTION_INFO* res = nullptr,
                          const std::string& baseDir = "",
                          bool page = false) const;

  /*! \\brief The phone was turned sideways for a video, or stands upright again: pages keep their upright layout. */
  static void SetPhoneSideways(bool sideways);
'''),
    ('xbmc/addons/Skin.cpp', '''std::string CSkinInfo::GetSkinPath(const std::string& strFile, RESOLUTION_INFO *res, const std::string& strBaseDir /* = "" */) const
{
''', '''namespace
{
std::atomic<bool> s_phoneSideways{false};
}

void CSkinInfo::SetPhoneSideways(bool sideways)
{
  s_phoneSideways = sideways;
}

std::string CSkinInfo::GetSkinPath(const std::string& strFile, RESOLUTION_INFO *res, const std::string& strBaseDir /* = "" */, bool page /* = false */) const
{
'''),
    ('xbmc/addons/Skin.cpp', '''  // find the closest resolution
  const RESOLUTION_INFO &target = CServiceBroker::GetWinSystem()->GetGfxContext().GetResInfo();
  *res = ''', '''  // find the closest resolution
  RESOLUTION_INFO target = CServiceBroker::GetWinSystem()->GetGfxContext().GetResInfo();
  if (page && s_phoneSideways && target.iWidth > target.iHeight)
    std::swap(target.iWidth, target.iHeight);
  *res = '''),
    ('xbmc/addons/Skin.cpp', 'CSpecialProtocol::TranslatePathConvertCase(GetSkinPath("Includes.xml"));',
     'CSpecialProtocol::TranslatePathConvertCase(GetSkinPath("Includes.xml", nullptr, "", true));'),
    ('xbmc/addons/Skin.cpp', '#include "Skin.h"\n', '#include "Skin.h"\n\n#include <atomic>\n#include <utility>\n'),
    ('xbmc/guilib/GUIWindow.cpp', '#include "ServiceBroker.h"\n#include "addons/Skin.h"\n', '#include "ServiceBroker.h"\n#include "WindowIDs.h"\n#include "addons/Skin.h"\n'),
    ('xbmc/guilib/GUIWindow.cpp', '''    strLowerPath =  g_SkinInfo->GetSkinPath(strFileNameLower, &m_coordsRes);
    strPath = g_SkinInfo->GetSkinPath(strFileName, &m_coordsRes);
''', '''    const int id = GetID();
    const bool page = !IsDialog() && id != WINDOW_FULLSCREEN_VIDEO && id != WINDOW_VISUALISATION &&
                      id != WINDOW_SLIDESHOW && id != WINDOW_FULLSCREEN_GAME && id != WINDOW_SCREENSAVER;
    strLowerPath =  g_SkinInfo->GetSkinPath(strFileNameLower, &m_coordsRes, "", page);
    strPath = g_SkinInfo->GetSkinPath(strFileName, &m_coordsRes, "", page);
'''),
    # The iPhone change checks a network stream with short limits, then a second time when that found no picture size. FFmpeg has thrown away by
    # then what the check needs (it reads a null pointer): ABC News Live and AWSN closed the app in run 51493682735. Checking only once, as the
    # official Kodi does, left ABC News Live black with its sound playing (Android 11, run 51502330512). So the check looks further (that channel's
    # sound starts 5 s after its picture, and FFmpeg stops looking after 5 s), and when the size is still missing the stream is closed and opened
    # again from the start, up to two times. Films and shows (plain files) keep FFmpeg's own limits and are checked once.
    ('xbmc/cores/VideoPlayer/DVDDemuxers/DVDDemuxFFmpeg.cpp',
     '    const bool probeShortened = probeRemote && !isBluray && !m_pInput->IsStreamType(DVDSTREAM_TYPE_DVD);\n',
     '    const bool probeShortened = probeRemote && m_pInput->IsStreamType(DVDSTREAM_TYPE_FFMPEG);\n'),
    ('xbmc/cores/VideoPlayer/DVDDemuxers/DVDDemuxFFmpeg.cpp', 'probeRemote ? 3 * 1024 * 1024 : 20 * 1024 * 1024;', 'probeShortened ? 10000000 : probeRemote ? 5000000 : 20 * 1024 * 1024;'),
    ('xbmc/cores/VideoPlayer/DVDDemuxers/DVDDemuxFFmpeg.cpp', 'probeRemote ? 3000000 : 10000000;', 'probeShortened ? 12000000 : probeRemote ? 5000000 : 10000000;'),
    ('xbmc/cores/VideoPlayer/DVDDemuxers/DVDDemuxFFmpeg.cpp', '''      if (incomplete)
      {
        CLog::Log(LOGINFO, "{} - short probe was not enough, probing again with FFmpeg's limits", __FUNCTION__);
        av_opt_set_int(m_pFormatContext, "probesize", 5000000, 0);
        av_opt_set_int(m_pFormatContext, "analyzeduration", 5000000, 0);
        iErr = avformat_find_stream_info(m_pFormatContext, NULL);
      }
''', '''      if (incomplete && m_sizeTries < 2 && !m_timeout.IsTimePast())
      {
        ++m_sizeTries;
        CLog::Log(LOGINFO, "{} - no picture size, opening the stream again ({})", __FUNCTION__, m_sizeTries);
        const std::shared_ptr<CDVDInputStream> again = pInput;
        Dispose();
        const bool opened = Open(again, fileinfo);
        m_sizeTries = 0;
        return opened;
      }
'''),
    ('xbmc/cores/VideoPlayer/DVDDemuxers/DVDDemuxFFmpeg.h', '  bool m_streaminfo;', '  int m_sizeTries = 0;\n  bool m_streaminfo;'),
    # Android can restart Kodi's unpacking screen (Splash) half way through the first start. The new one sees the unfinished folder, takes it for
    # done and opens Kodi, which then dies without its settings files (Android 11, run 51502330512). Splash gives the folder the app file's own
    # date as its last step, so Kodi waits for that. The screen opens Kodi a second time when it is done: that call came before Kodi had a log.
    ('xbmc/platform/android/activity/XBMCApp.cpp', '#include <dlfcn.h>\n#include <jni.h>\n', '#include <chrono>\n#include <dlfcn.h>\n#include <jni.h>\n#include <sys/stat.h>\n#include <thread>\n'),
    ('xbmc/platform/android/activity/XBMCApp.cpp', '''  SetupEnv();

  // Wait for main window
''', '''  SetupEnv();

  const std::string unpacked = getCacheDir().getAbsolutePath() + "/apk";
  const std::string package = getPackageResourcePath();
  for (int i = 0; i < 600 && !m_exiting && CJNISystem::getProperty("xbmc.home", "").empty(); ++i)
  {
    struct stat folder = {};
    struct stat file = {};
    if (stat(package.c_str(), &file) != 0 ||
        (stat(unpacked.c_str(), &folder) == 0 && folder.st_mtime == file.st_mtime))
      break;
    if (i == 0)
      android_printf(" => waiting for the app's files to be unpacked");
    std::this_thread::sleep_for(200ms);
  }

  // Wait for main window
'''),
    # Leaving the app and coming back during that wait must not start Kodi's thread a second time.
    ('xbmc/platform/android/activity/XBMCApp.cpp', '''  if (m_firstrun)
  {
''', '''  if (m_firstrun && !m_thread.joinable())
  {
'''),
    ('xbmc/platform/android/activity/XBMCApp.cpp', '''void CXBMCApp::onNewIntent(CJNIIntent intent)
{
''', '''void CXBMCApp::onNewIntent(CJNIIntent intent)
{
  if (m_firstrun || !CServiceBroker::IsLoggingUp() || !CServiceBroker::GetAppMessenger())
    return; // Kodi is still starting
'''),
    # Live's channels stand in grids inside the page. A grid that shows all it has took the drag and nothing moved (runs 51486743403 to 51493682735):
    # it leaves the drag to the page around it.
    ('xbmc/guilib/GUIBaseContainer.cpp', '''      return EVENT_RESULT_UNHANDLED;
    m_gestureActive = true;
''', '''      return EVENT_RESULT_UNHANDLED;
    if (!PortraitScroller() && static_cast<int>(GetRows()) <= m_itemsPerPage)
    {
      for (CGUIControl* parent = GetParentControl(); parent; parent = parent->GetParentControl())
      {
        if (parent->GetControlType() == GUICONTROL_GROUPLIST &&
            static_cast<CGUIControlGroupList*>(parent)->GetOrientation() == m_orientation)
          return EVENT_RESULT_UNHANDLED;
      }
    }
    m_gestureActive = true;
'''),
    # A script that holds a window which has closed since read freed memory: Android 16 stopped the app for it (run 51493682735, the leagues page
    # had just closed). The script now gets Kodi's ordinary "does not exist" error. Kodi takes a window out of its list before it frees it, and
    # both happen under the lock these calls hold.
    ('xbmc/interfaces/legacy/Window.cpp', '''      CGUIWindow* cguiwindow;

    public:
      inline ProxyExistingWindowInterceptor(CGUIWindow* window) :
        cguiwindow(window) { XBMC_TRACE; }
''', '''      CGUIWindow* cguiwindow;
      int id;

    public:
      inline ProxyExistingWindowInterceptor(CGUIWindow* window, int windowId) :
        cguiwindow(window), id(windowId) { XBMC_TRACE; }
'''),
    ('xbmc/interfaces/legacy/Window.cpp', 'CGUIWindow* ProxyExistingWindowInterceptor::get() { XBMC_TRACE; return cguiwindow; }\n',
     '''CGUIWindow* ProxyExistingWindowInterceptor::get()
    {
      XBMC_TRACE;
      if (CServiceBroker::GetGUI()->GetWindowManager().GetWindow(id) != cguiwindow)
        throw WindowException("Window id does not exist");
      return cguiwindow;
    }
'''),
    ('xbmc/interfaces/legacy/Window.cpp', 'new ProxyExistingWindowInterceptor(pWindow)', 'new ProxyExistingWindowInterceptor(pWindow, existingWindowId)'),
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
