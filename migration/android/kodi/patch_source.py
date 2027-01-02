"""Kodi 21.3's source with the iPhone app's shared changes, for Android.

  patch_source.py KODI_SOURCE IPHONE_PATCH

IPHONE_PATCH is migration/ios-portrait/kodi-21.3-portrait.patch of the same checkout. There is no second
copy of it: the parts that are Apple's own (iOS app shell, window system, build recipes) are left out, everything in shared files is applied
unchanged. Two of the shared changes are switched on for Apple phones only; they are how the pages look and behave, so Android gets them too.
EDITS holds what Android needs differently.
"""
from pathlib import Path
import re
import subprocess
import sys

import android_ask
import android_install
import android_keyboard

APPLE = ('tools/depends/*', 'xbmc/platform/darwin/*', 'xbmc/windowing/ios/*')
ONLY, ALSO = '#if defined(TARGET_DARWIN_EMBEDDED)\n', '#if defined(TARGET_DARWIN_EMBEDDED) || defined(TARGET_ANDROID)\n'
# file, the iPhone change's own first comment line below the condition
SHARED = (
    ('xbmc/guilib/listproviders/DirectoryProvider.cpp', '    // Kodi-iOS (performance 1D.1/1D.2):'),       # rows keep their items when a video starts
    ('xbmc/settings/dialogs/GUIDialogSettingsBase.cpp', '    // Kodi-iOS: sub-settings sit in their group'),  # no "- " before sub-settings
    ('xbmc/dialogs/GUIDialogNumeric.cpp', "  // Kodi-iOS: numbers and PINs are typed on the iPhone's own keyboard"),       # and on Android's (AND-16)
    ('xbmc/dialogs/GUIDialogNumeric.cpp', "  // Kodi-iOS: PINs on the iPhone's own keyboard"),
)

# Android's own keyboard, as the iPhone app shows the iPhone's (AND-16): Kodi's is made for a TV and tiny on a phone.
KEYBOARD_PLACE = 'xbmc/platform/android/activity'     # the files: android_keyboard.py

# file, old, new
EDITS = (
    ('xbmc/platform/android/activity/CMakeLists.txt', '            AndroidKey.cpp\n', '            AndroidKey.cpp\n            AndroidKeyboard.cpp\n'),
    ('xbmc/platform/android/activity/CMakeLists.txt', '            AndroidKey.h\n', '            AndroidKey.h\n            AndroidKeyboard.h\n'),
    ('xbmc/dialogs/GUIDialogKeyboardTouch.cpp', '#include "platform/darwin/ios-common/DarwinEmbedKeyboard.h"\n#endif\n',
     '#include "platform/darwin/ios-common/DarwinEmbedKeyboard.h"\n#elif defined(TARGET_ANDROID)\n#include "platform/android/activity/AndroidKeyboard.h"\n#endif\n'),
    ('xbmc/dialogs/GUIDialogKeyboardTouch.cpp', '  m_keyboard.reset(new CDarwinEmbedKeyboard());\n#endif\n',
     '  m_keyboard.reset(new CDarwinEmbedKeyboard());\n#elif defined(TARGET_ANDROID)\n  m_keyboard.reset(new CAndroidKeyboard());\n#endif\n'),
    ('xbmc/guilib/GUIKeyboardFactory.cpp', '#if defined(TARGET_DARWIN_EMBEDDED)\n#include "dialogs/GUIDialogKeyboardTouch.h"\n',
     '#if defined(TARGET_ANDROID)\n#include "dialogs/GUIDialogKeyboardTouch.h"\n#endif\n#if defined(TARGET_DARWIN_EMBEDDED)\n#include "dialogs/GUIDialogKeyboardTouch.h"\n'),
    ('xbmc/guilib/GUIKeyboardFactory.cpp', '  bool useKodiKeyboard = true;\n',
     '  bool useKodiKeyboard = true;\n#if defined(TARGET_ANDROID)\n  useKodiKeyboard = false;\n#endif\n'),
    ('xbmc/guilib/GUIKeyboardFactory.cpp', '#if defined(TARGET_DARWIN_EMBEDDED)\n  else\n', '#if defined(TARGET_DARWIN_EMBEDDED) || defined(TARGET_ANDROID)\n  else\n'),
    # Spread two fingers over a video and it fills the screen, pinch and it is whole again, with or without the controls on top (DEC-AND-011). The
    # choice goes into Kodi's own picture settings for every video, and is on disk at once: Android ends the app without asking.
    ('xbmc/input/InputManager.cpp', '#include "application/ApplicationComponents.h"\n', '#include "application/ApplicationComponents.h"\n#include "application/ApplicationPlayer.h"\n'),
    ('xbmc/input/InputManager.cpp', '#include "settings/Settings.h"\n', '#include "settings/MediaSettings.h"\n#include "settings/Settings.h"\n'),
    ('xbmc/input/InputManager.cpp', '#include "utils/log.h"\n', """#include "utils/log.h"
#if defined(TARGET_ANDROID)
#include "cores/VideoSettings.h"

namespace
{
bool pinched = false; // this touch became a pinch

// True when the touch belongs to a pinch over a video and is dealt with.
bool PinchVideo(const XBMC_TouchEvent& touch)
{
  if (touch.action == ACTION_GESTURE_BEGIN || touch.action == ACTION_TOUCH_TAP)
    pinched = false;
  if (touch.action >= ACTION_GESTURE_SWIPE_LEFT && touch.action <= ACTION_GESTURE_SWIPE_DOWN_TEN)
    return pinched; // one finger may stay where it is, and two fingers wiping sideways mean Back
  if (touch.action != ACTION_GESTURE_ZOOM)
    return false;
  const auto gui = CServiceBroker::GetGUI();
  if (!gui)
    return false;
  const int window = gui->GetWindowManager().GetActiveWindowOrDialog();
  if (window != WINDOW_FULLSCREEN_VIDEO && window != WINDOW_DIALOG_VIDEO_OSD)
    return false;
  const auto player = CServiceBroker::GetAppComponents().GetComponent<CApplicationPlayer>();
  if (!player || !player->IsPlayingVideo())
    return false;
  if (touch.x2 < 1.2f && touch.x2 > 0.83f) // how far apart the fingers are now, against the start
    return true;
  pinched = true;
  const int mode = touch.x2 > 1.0f ? ViewModeZoom : ViewModeNormal;
  if (player->GetVideoSettings().m_ViewMode == mode)
    return true;
  player->SetRenderViewMode(mode, 1.0f, 1.0f, 0.0f, false);
  CVideoSettings& all = CMediaSettings::GetInstance().GetDefaultVideoSettings();
  all.m_ViewMode = mode;
  all.m_CustomZoomAmount = all.m_CustomPixelRatio = 1.0f;
  all.m_CustomVerticalShift = 0.0f;
  all.m_CustomNonLinStretch = false;
  CServiceBroker::GetSettingsComponent()->GetSettings()->Save();
  CLog::Log(LOGINFO, "Pinch: the video {}", mode == ViewModeZoom ? "fills the screen" : "is whole");
  return true;
}
} // namespace
#endif
"""),
    ('xbmc/input/InputManager.cpp', '    case XBMC_TOUCH:\n    {\n', """    case XBMC_TOUCH:
    {
#if defined(TARGET_ANDROID)
      if (PinchVideo(newEvent.touch))
        break;
#endif
"""),
    # Android names the first finger in every movement, whichever one moved. Kodi's pinch therefore never saw the second finger, and with the first one at
    # rest the touch ended as a two-finger tap, which opens the playlist over the video (run 51679774348). Now the pinch measures both.
    ('xbmc/input/touch/generic/GenericTouchPinchDetector.h', '  bool OnTouchMove(unsigned int index, const Pointer& pointer) override;\n', """  bool OnTouchMove(unsigned int index, const Pointer& pointer) override;
  bool OnTouchUpdate(unsigned int index, const Pointer& pointer) override
  {
    if (index >= MAX_POINTERS || m_done || !pointer.valid())
      return false;
    m_pointers[index] = pointer;
    return true;
  }
"""),
    ('xbmc/input/touch/generic/GenericTouchInputHandler.cpp', '    case TouchInputMove:\n    {\n      // unexpected event => abort\n', """    case TouchInputMove:
    {
      if (pointer == 0 && m_gestureState == TouchGestureMultiTouchStart &&
          !m_pointers[0].moving && m_pointers[1].valid() && m_pointers[1].moving)
      {
        pointer = 1; // the first finger rests, the second one moves
        x = m_pointers[1].current.x;
        y = m_pointers[1].current.y;
      }
      // unexpected event => abort
"""),
    # Kodi keeps the picture settings of a video that had its own; on the phone the last pinch counts for every video.
    ('xbmc/application/ApplicationPlayerCallback.cpp', '      vs = CMediaSettings::GetInstance().GetDefaultVideoSettings();\n\n    auto& components', """      vs = CMediaSettings::GetInstance().GetDefaultVideoSettings();
#if defined(TARGET_ANDROID)
    const CVideoSettings& all = CMediaSettings::GetInstance().GetDefaultVideoSettings();
    vs.m_ViewMode = all.m_ViewMode;
    vs.m_CustomZoomAmount = all.m_CustomZoomAmount;
    vs.m_CustomPixelRatio = all.m_CustomPixelRatio;
    vs.m_CustomVerticalShift = all.m_CustomVerticalShift;
    vs.m_CustomNonLinStretch = all.m_CustomNonLinStretch;
#endif

    auto& components"""),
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
std::atomic<bool> s_tabletTurns{false};
std::atomic<int> s_viewWidth{0};
std::atomic<int> s_viewHeight{0};

void TurnForVideo(bool sideways)
{
  if (s_videoSideways.exchange(sideways) == sideways)
    return;
  CLog::Log(LOGINFO, "Video orientation: {}", sideways ? "landscape" : "portrait");
  // ActivityInfo.SCREEN_ORIENTATION_SENSOR_LANDSCAPE (either side up), SCREEN_ORIENTATION_FULL_USER, SCREEN_ORIENTATION_SENSOR_PORTRAIT
  CXBMCApp::setRequestedOrientation(sideways ? 6 : s_tabletTurns ? 13 : 7);
}

// Kodi's application thread, which also renders.
void ApplyTurnedScreen(void*)
{
  auto* winSystem = dynamic_cast<CWinSystemAndroid*>(CServiceBroker::GetWinSystem());
  if (winSystem)
    winSystem->ScreenTurned(s_viewWidth, s_viewHeight);
}

void ApplyDisplayModes(void*)
{
  auto* winSystem = dynamic_cast<CWinSystemAndroid*>(CServiceBroker::GetWinSystem());
  if (winSystem)
    winSystem->UpdateDisplayModes();
}
} // namespace

// A tablet turns as it is held, unless the person has locked that in Android (ReimaginedTurn). A film that plays keeps the screen sideways until it ends.
void CXBMCApp::LetTabletTurn()
{
  if (s_tabletTurns.exchange(true))
    return;
  CLog::Log(LOGINFO, "Tablet: turns as it is held");
  if (!s_videoSideways)
    setRequestedOrientation(13);
}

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
    # A turn also reaches Kodi as "the display changed", on Android's main thread, which then rebuilt the list of screen sizes while the application
    # thread did the same for the turn: Android 12 crashed on a double free as a video opened (run 51523374699). On a phone both now run on the
    # application thread. A TV keeps Kodi's own way: there that thread waits for this one while the picture mode changes.
    ('xbmc/platform/android/activity/XBMCApp.cpp', '''  if (winSystemAndroid)
    winSystemAndroid->UpdateDisplayModes();
''', '''  const auto messenger = CServiceBroker::GetAppMessenger();
  if (winSystemAndroid && (CAndroidUtils::HasModes() || !messenger))
    winSystemAndroid->UpdateDisplayModes();
  else if (winSystemAndroid)
  {
    static KODI::MESSAGING::ThreadMessageCallback callback = {ApplyDisplayModes, nullptr};
    messenger->PostMsg(TMSG_CALLBACK, -1, -1, static_cast<void*>(&callback));
  }
'''),
    ('xbmc/platform/android/activity/XBMCApp.cpp', '#include "windowing/android/WinSystemAndroid.h"\n', '#include "windowing/android/AndroidUtils.h"\n#include "windowing/android/WinSystemAndroid.h"\n'),
    ('xbmc/windowing/android/WinSystemAndroid.cpp', '  // re-fetch display modes\n', '  if (!m_android)\n    return;\n\n  // re-fetch display modes\n'),
    ('xbmc/windowing/android/AndroidUtils.h', '  bool SetNativeResolution(const RESOLUTION_INFO& res);\n', '  bool SetNativeResolution(const RESOLUTION_INFO& res);\n  /*! \\brief Does the screen have its own list of picture modes (a TV)? A phone does not. */\n  static bool HasModes();\n'),
    ('xbmc/windowing/android/AndroidUtils.cpp', 'bool CAndroidUtils::SetNativeResolution(const RESOLUTION_INFO& res)\n', 'bool CAndroidUtils::HasModes()\n{\n  return s_hasModeApi;\n}\n\nbool CAndroidUtils::SetNativeResolution(const RESOLUTION_INFO& res)\n'),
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
  if (width < height && ADDON::CSkinInfo::TakeWaitingReload())
    CServiceBroker::GetAppMessenger()->PostMsg(TMSG_EXECUTE_BUILT_IN, -1, -1, nullptr, "ReloadSkin");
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
    ('xbmc/windowing/android/WinSystemAndroid.cpp', '#include "guilib/DispResource.h"\n', '#include "guilib/DispResource.h"\n#include "messaging/ApplicationMessenger.h"\n'),
    ('xbmc/addons/Skin.h', '''                          RESOLUTION_INFO* res = nullptr,
                          const std::string& baseDir = "") const;
''', '''                          RESOLUTION_INFO* res = nullptr,
                          const std::string& baseDir = "",
                          bool page = false) const;

  /*! \\brief The phone was turned sideways for a video, or stands upright again: pages keep their upright layout. */
  static void SetPhoneSideways(bool sideways);

  /*! \\brief A tablet's pages come from the sideways folder (true) or the upright one. The skin has to be loaded again for it. */
  static void SetPagesSideways(bool sideways);

  /*! \\brief Whether the phone is sideways now. If it is, the skin's reload is kept until it stands upright. */
  static bool ReloadWhenUpright();

  /*! \\brief Whether a reload was kept. Answers true once. */
  static bool TakeWaitingReload();
'''),
    ('xbmc/addons/Skin.cpp', '''std::string CSkinInfo::GetSkinPath(const std::string& strFile, RESOLUTION_INFO *res, const std::string& strBaseDir /* = "" */) const
{
''', '''namespace
{
std::atomic<bool> s_phoneSideways{false};
std::atomic<bool> s_reloadWaits{false};
std::atomic<bool> s_pagesSideways{false};
}

void CSkinInfo::SetPhoneSideways(bool sideways)
{
  s_phoneSideways = sideways;
}

void CSkinInfo::SetPagesSideways(bool sideways)
{
  s_pagesSideways = sideways;
  s_reloadWaits = false;
}

bool CSkinInfo::ReloadWhenUpright()
{
  if (!s_phoneSideways || s_pagesSideways)
    return false;
  s_reloadWaits = true;
  return true;
}

bool CSkinInfo::TakeWaitingReload()
{
  return s_reloadWaits.exchange(false);
}

std::string CSkinInfo::GetSkinPath(const std::string& strFile, RESOLUTION_INFO *res, const std::string& strBaseDir /* = "" */, bool page /* = false */) const
{
'''),
    ('xbmc/addons/Skin.cpp', '''  // find the closest resolution
  const RESOLUTION_INFO &target = CServiceBroker::GetWinSystem()->GetGfxContext().GetResInfo();
  *res = *std::min_element(m_resolutions.begin(), m_resolutions.end(), closestRes(target));

  std::string strPath''', '''  // find the closest resolution
  RESOLUTION_INFO target = CServiceBroker::GetWinSystem()->GetGfxContext().GetResInfo();
  if (page && (s_pagesSideways ? target.iWidth < target.iHeight : s_phoneSideways && target.iWidth > target.iHeight))
    std::swap(target.iWidth, target.iHeight);
  // The folder `tablet` holds the pages of a tablet held sideways. Kodi goes by the screen's shape alone: an upright tablet's film would have taken its files from there,
  // and a 16:9 tablet might never have. It is used for sideways pages only, and then before every other folder.
  const bool tablet = s_pagesSideways && target.iWidth > target.iHeight;
  std::vector<RESOLUTION_INFO> fitting;
  std::copy_if(m_resolutions.begin(), m_resolutions.end(), std::back_inserter(fitting),
               [tablet](const RESOLUTION_INFO& one) { return (one.strMode == "tablet") == tablet; });
  const std::vector<RESOLUTION_INFO>& from = fitting.empty() ? m_resolutions : fitting;
  *res = *std::min_element(from.begin(), from.end(), closestRes(target));

  std::string strPath'''),
    ('xbmc/addons/Skin.cpp', 'CSpecialProtocol::TranslatePathConvertCase(GetSkinPath("Includes.xml"));',
     'CSpecialProtocol::TranslatePathConvertCase(GetSkinPath("Includes.xml", nullptr, "", true));'),
    # A skin loaded while a video plays sideways took the sideways fonts and top menu, and kept them: every page then had small text, and a second
    # menu lay over Home (5 of 15 rig runs, AND-5). The app reloads the skin itself when its menus are built. That now waits for the upright phone.
    ('xbmc/application/ApplicationSkinHandling.cpp', '''    return; // Don't allow reload before skin is loaded by system
''', '''    return; // Don't allow reload before skin is loaded by system

  if (ADDON::CSkinInfo::ReloadWhenUpright())
  {
    CLog::Log(LOGINFO, "The skin's reload waits until the phone is upright");
    return;
  }
'''),
    # Kodi's own fault: its remote-control server deletes a closed connection while the announcement thread may still be sending to it. That thread
    # then stops for good, and with it everything that follows a video's start and stop, the turn included (AND-6), or Kodi crashes.
    ('xbmc/network/TCPServer.h', '    std::vector<CTCPClient*> m_connections;\n', '''    // Only the server's own thread changes the list, so it reads it without the lock. Announce() runs on another thread.
    CCriticalSection m_connectionsSection;
    std::vector<CTCPClient*> m_connections;
'''),
    ('xbmc/network/TCPServer.cpp', '''                delete m_connections[i];
                m_connections.erase(m_connections.begin() + i);
                m_connections.insert(''', '''                std::unique_lock<CCriticalSection> lock(m_connectionsSection);
                delete m_connections[i];
                m_connections.erase(m_connections.begin() + i);
                m_connections.insert('''),
    ('xbmc/network/TCPServer.cpp', '''            m_connections[i]->Disconnect();
            delete m_connections[i];
''', '''            std::unique_lock<CCriticalSection> lock(m_connectionsSection);
            m_connections[i]->Disconnect();
            delete m_connections[i];
'''),
    ('xbmc/network/TCPServer.cpp', '''            m_connections.push_back(newconnection);
''', '''            std::unique_lock<CCriticalSection> lock(m_connectionsSection);
            m_connections.push_back(newconnection);
'''),
    ('xbmc/network/TCPServer.cpp', '''  if (m_connections.empty())
    return;
''', '''  std::unique_lock<CCriticalSection> connections(m_connectionsSection);
  if (m_connections.empty())
    return;
'''),
    ('xbmc/network/TCPServer.cpp', '''  for (unsigned int i = 0; i < m_connections.size(); i++)
  {
    m_connections[i]->Disconnect();
    delete m_connections[i];
  }

  m_connections.clear();
''', '''  {
    std::unique_lock<CCriticalSection> lock(m_connectionsSection);
    for (unsigned int i = 0; i < m_connections.size(); i++)
    {
      m_connections[i]->Disconnect();
      delete m_connections[i];
    }

    m_connections.clear();
  }
'''),
    ('xbmc/addons/Skin.cpp', '#include "Skin.h"\n', '#include "Skin.h"\n\n#include <algorithm>\n#include <atomic>\n#include <iterator>\n#include <utility>\n#include <vector>\n'),
    # Kodi's own fault: one timer saves the skin's settings, and two threads restart it without a lock: Skin.SetBool on the main thread, and a script's question for a
    # setting that does not exist yet. Both then wait for the same thread; the second wait throws, nobody catches it on the main thread, and the app closes (the iPhone's first
    # starts, 2027-01-01). The timer's own thread never comes here (SaveSettings restarts nothing), so waiting for it under this lock is safe.
    ('xbmc/addons/Skin.cpp', '#include "threads/Timer.h"\n', '#include "threads/CriticalSection.h"\n#include "threads/Timer.h"\n'),
    ('xbmc/addons/Skin.cpp', '#include <charconv>\n#include <memory>\n', '#include <charconv>\n#include <memory>\n#include <mutex>\n'),
    ('xbmc/addons/Skin.cpp', '  CAddon &m_addon;\n  CTimer m_timer;\n', '  CAddon &m_addon;\n  CCriticalSection m_triggerSection;\n  CTimer m_timer;\n'),
    ('xbmc/addons/Skin.cpp', 'void CSkinSettingUpdateHandler::TriggerSave()\n{\n', 'void CSkinSettingUpdateHandler::TriggerSave()\n{\n  std::unique_lock<CCriticalSection> lock(m_triggerSection);\n'),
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
    # A live channel's ad break can come as new tracks (other PIDs). Kodi then opened its old tracks again, which get nothing any more: the channel
    # froze until the ads were over (rig run 51519026460; shown in stock desktop Kodi with a self-made channel). A new track of the same kind now
    # goes on as the track that is playing, as it does when the ads keep the same PIDs. Ads can bring their sound twice (in the picture's playlist
    # too, or as a second track): only one may play on, or the sound falls behind (AWSN, run 51530226562: 3 s after 20 s).
    # Others bring only a new picture and a track of notes (timed ID3), seen on AWSN on 2026-12-24.
    # When the sound runs dry while pictures wait, Kodi seeks to the present moment. After an ad with its own clock that moment is nowhere in the
    # stream: everything was read and thrown away until the end, and the channel closed (AND-19, run 51693111141). Told that it cannot seek there, Kodi
    # fills up again and plays on.
    ('xbmc/cores/VideoPlayer/DVDDemuxers/DVDDemuxFFmpeg.cpp', """bool CDVDDemuxFFmpeg::SeekTime(double time, bool backwards, double* startpts)
{
  bool hitEnd = false;

  if (!m_pInput)
    return false;
""", """bool CDVDDemuxFFmpeg::SeekTime(double time, bool backwards, double* startpts)
{
  bool hitEnd = false;

  if (!m_pInput)
    return false;

  if (m_clockJumped)
  {
    CLog::Log(LOGINFO, "Live: a seek after an ad is not done, playing on");
    return false;
  }
  m_lastDts.clear();
"""),
    # That was not enough on a slow phone (run 52616318600): with the picture 8 s late its queue is full, nothing is read, and the sound runs dry before
    # the ad has been read at all. Kodi's own seek then waits in FFmpeg for a key picture of the old track, and the ad has other tracks: all was thrown
    # away to the end. The seek is not needed: the sound has played everything that was read, so the present moment is where reading stands. In a
    # playlist Kodi now only empties its queues (the line before) and reads on. A skip by hand still seeks.
    ('xbmc/cores/VideoPlayer/VideoPlayer.cpp', """            FlushBuffers(DVD_NOPTS_VALUE, true, true);
            CDVDMsgPlayerSeek::CMode mode;
            mode.time = (int)GetUpdatedTime();
            mode.backward = false;
            mode.accurate = true;
            mode.sync = true;
            m_messenger.Put(std::make_shared<CDVDMsgPlayerSeek>(mode));
""", """            FlushBuffers(DVD_NOPTS_VALUE, true, true);
            const auto* reader = dynamic_cast<const CDVDDemuxFFmpeg*>(m_pDemuxer.get());
            if (reader && reader->IsPlaylist())
            {
              CLog::Log(LOGINFO, "Live: the sound ran dry, reading on without a seek");
            }
            else
            {
              CDVDMsgPlayerSeek::CMode mode;
              mode.time = (int)GetUpdatedTime();
              mode.backward = false;
              mode.accurate = true;
              mode.sync = true;
              m_messenger.Put(std::make_shared<CDVDMsgPlayerSeek>(mode));
            }
"""),
    ('xbmc/cores/VideoPlayer/DVDDemuxers/DVDDemuxFFmpeg.h', '  bool SeekTime(double time, bool backwards = false, double* startpts = NULL) override;\n', '  bool SeekTime(double time, bool backwards = false, double* startpts = NULL) override;\n  bool IsPlaylist() const;\n'),
    ('xbmc/cores/VideoPlayer/DVDDemuxers/DVDDemuxFFmpeg.h', '  bool m_streaminfo;', """  std::map<int, int64_t> m_lastDts; // of every playing live track
  bool m_clockJumped = false; // an ad brought its own clock
  bool m_streaminfo;"""),
    ('xbmc/cores/VideoPlayer/DVDDemuxers/DVDDemuxFFmpeg.h', '  void CreateStreams(unsigned int program = UINT_MAX);\n', '  void CreateStreams(unsigned int program = UINT_MAX);\n  bool ContinueTracks(AVPacket* pkt);\n  unsigned int TracksInProgram(unsigned int program) const;\n'),
    ('xbmc/cores/VideoPlayer/DVDDemuxers/DVDDemuxFFmpeg.h', '  std::map<int, std::unique_ptr<CDemuxParserFFmpeg>> m_parsers;\n', '  std::map<int, std::unique_ptr<CDemuxParserFFmpeg>> m_parsers;\n  std::map<int, int> m_continues; // a live track that came later -> the playing track it goes on with, -1: not used\n  std::map<int, int> m_sameSound; // tracks that came together for one playing track -> the first of them\n  std::map<int, int> m_feeds; // the first of them -> the one that is used\n  unsigned int m_knownTracks = 0;\n  int m_playingVideo = -1;\n  int m_playingAudio = -1;\n'),
    ('xbmc/cores/VideoPlayer/DVDDemuxers/DVDDemuxFFmpeg.cpp', '      else\n      {\n        ParsePacket(&m_pkt.pkt);\n', '      else if (!ContinueTracks(&m_pkt.pkt))\n      {\n        bReturnEmpty = true;\n        m_pkt.result = -1;\n        av_packet_unref(&m_pkt.pkt);\n      }\n      else\n      {\n        ParsePacket(&m_pkt.pkt);\n'),
    ('xbmc/cores/VideoPlayer/DVDDemuxers/DVDDemuxFFmpeg.cpp', '      m_streamsInProgram = m_pFormatContext->programs[program]->nb_stream_indexes;\n', '      m_streamsInProgram = TracksInProgram(program);\n'),
    ('xbmc/cores/VideoPlayer/DVDDemuxers/DVDDemuxFFmpeg.cpp', '  if (m_pFormatContext->programs[m_program]->nb_stream_indexes != m_streamsInProgram)\n', '  if (TracksInProgram(m_program) != m_streamsInProgram)\n'),
    ('xbmc/cores/VideoPlayer/DVDDemuxers/DVDDemuxFFmpeg.cpp', '        m_pFormatContext->streams[streamIdx]->discard = AVDISCARD_NONE;\n        AddStream(streamIdx);\n', '        m_pFormatContext->streams[streamIdx]->discard = AVDISCARD_NONE;\n        if (m_continues.count(streamIdx) == 0)\n          AddStream(streamIdx);\n'),
    ('xbmc/cores/VideoPlayer/DVDDemuxers/DVDDemuxFFmpeg.cpp', '        if (GetStream(i) == nullptr)\n          m_pFormatContext->streams[i]->discard = AVDISCARD_ALL;\n', '        if (GetStream(i) == nullptr && m_continues.count(i) == 0)\n          m_pFormatContext->streams[i]->discard = AVDISCARD_ALL;\n'),
    ('xbmc/cores/VideoPlayer/DVDDemuxers/DVDDemuxFFmpeg.cpp', '    int idx = m_pFormatContext->programs[m_program]->stream_index[i];\n    if (m_pFormatContext->streams[idx]->discard >= AVDISCARD_ALL)\n', '    int idx = m_pFormatContext->programs[m_program]->stream_index[i];\n    if (m_continues.count(idx) != 0 || m_pFormatContext->streams[idx]->discard >= AVDISCARD_ALL)\n'),
    ('xbmc/cores/VideoPlayer/DVDDemuxers/DVDDemuxFFmpeg.cpp', '  m_speed = DVD_PLAYSPEED_NORMAL;\n\n  DisposeStreams();\n', '  m_speed = DVD_PLAYSPEED_NORMAL;\n  m_continues.clear();\n  m_lastDts.clear();\n  m_clockJumped = false;\n  m_sameSound.clear();\n  m_feeds.clear();\n  m_knownTracks = 0;\n  m_playingVideo = m_playingAudio = -1;\n\n  DisposeStreams();\n'),
    ('xbmc/cores/VideoPlayer/DVDDemuxers/DVDDemuxFFmpeg.cpp', 'void CDVDDemuxFFmpeg::ParsePacket(AVPacket* pkt)\n', '''unsigned int CDVDDemuxFFmpeg::TracksInProgram(unsigned int program) const
{
  const AVProgram* chosen = m_pFormatContext->programs[program];
  unsigned int tracks = 0;
  for (unsigned int i = 0; i < chosen->nb_stream_indexes; i++)
  {
    if (m_continues.count(chosen->stream_index[i]) == 0)
      ++tracks;
  }
  return tracks;
}

bool CDVDDemuxFFmpeg::IsPlaylist() const
{
  return m_pFormatContext && m_pFormatContext->iformat &&
         strcmp(m_pFormatContext->iformat->name, "hls") == 0;
}

bool CDVDDemuxFFmpeg::ContinueTracks(AVPacket* pkt)
{
  if (!IsPlaylist())
    return true;

  if (m_knownTracks == 0)
    m_knownTracks = m_pFormatContext->nb_streams;

  std::map<int, int> together;
  for (; m_knownTracks < m_pFormatContext->nb_streams; ++m_knownTracks)
  {
    const int track = static_cast<int>(m_knownTracks);
    const AVStream* added = m_pFormatContext->streams[track];
    const AVMediaType type = added->codecpar->codec_type;
    if (type == AVMEDIA_TYPE_DATA && m_playingVideo >= 0)
    {
      m_continues[track] = -1; // an ad's notes for the broadcaster's own player: no reason to open the channel anew
      continue;
    }
    const int playing = type == AVMEDIA_TYPE_VIDEO   ? m_playingVideo
                        : type == AVMEDIA_TYPE_AUDIO ? m_playingAudio
                                                     : -1;
    if (playing < 0)
      continue;

    // FFmpeg gives every track the number of its playlist
    const AVStream* before = m_pFormatContext->streams[playing];
    if (before->id != added->id)
    {
      m_continues[track] = -1;
      CLog::Log(LOGINFO, "Live: new track {} is not used (track {} has its own playlist)", track, playing);
      continue;
    }
    if (before->codecpar->codec_id != added->codecpar->codec_id ||
        av_cmp_q(before->time_base, added->time_base) != 0)
      continue;

    m_continues[track] = playing;
    m_sameSound[track] = together.emplace(playing, track).first->second;
    CLog::Log(LOGINFO, "Live: new track {} goes on as track {}", track, playing);
  }

  const auto same = m_continues.find(pkt->stream_index);
  if (same != m_continues.end())
  {
    // of several that came together, the first one that brings something
    if (same->second < 0 ||
        m_feeds.emplace(m_sameSound[same->first], same->first).first->second != same->first)
      return false;
    pkt->stream_index = same->second;
  }

  if (pkt->dts != AV_NOPTS_VALUE &&
      m_pFormatContext->streams[pkt->stream_index]->codecpar->codec_type != AVMEDIA_TYPE_DATA)
  {
    const AVRational base = m_pFormatContext->streams[pkt->stream_index]->time_base;
    const auto last = m_lastDts.find(pkt->stream_index);
    if (!m_clockJumped && last != m_lastDts.end() &&
        std::abs((pkt->dts - last->second) * av_q2d(base)) > 10.0)
    {
      m_clockJumped = true;
      CLog::Log(LOGINFO, "Live: track {} jumps {:.1f} s, no seeking from here on", pkt->stream_index,
                (pkt->dts - last->second) * av_q2d(base));
    }
    m_lastDts[pkt->stream_index] = pkt->dts;
  }

  const AVMediaType type = m_pFormatContext->streams[pkt->stream_index]->codecpar->codec_type;
  if (type == AVMEDIA_TYPE_VIDEO)
    m_playingVideo = pkt->stream_index;
  else if (type == AVMEDIA_TYPE_AUDIO)
    m_playingAudio = pkt->stream_index;
  return true;
}

void CDVDDemuxFFmpeg::ParsePacket(AVPacket* pkt)
'''),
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
    # The same for a button, a label or a bar that a script holds (AND-10, rig run 51637444793); see controls() below.
    ('xbmc/interfaces/legacy/Control.h', '      CGUIControl* pGUIControl = nullptr;\n', '''      CGUIControl* pGUIControl = nullptr;
      int skinType = -1; // the control's type when it came from the skin; -1 for one the script made itself
      CGUIControl* Current() const;
'''),
    ('xbmc/interfaces/legacy/Window.cpp', '      pControl->pGUIControl = pGUIControl;\n',
     '      pControl->pGUIControl = pGUIControl;\n      pControl->skinType = pGUIControl->GetControlType();\n'),
    ('xbmc/interfaces/legacy/Control.cpp', '#include "guilib/GUITextBox.h"\n', '#include "guilib/GUITextBox.h"\n#include "guilib/GUIWindow.h"\n'),
    ('xbmc/interfaces/legacy/Control.cpp', '#include "utils/XBMCTinyXML.h"\n',
     '#include "utils/XBMCTinyXML.h"\n#include "windowing/GraphicContext.h"\n#include "windowing/WinSystem.h"\n\n#include <mutex>\n'),
    ('xbmc/interfaces/legacy/Control.cpp', '    void Control::setEnabled(bool enabled)\n', '''    // Hold the lock of Kodi's screen (GuiLock, or the graphics context) for as long as the answer is used.
    CGUIControl* Control::Current() const
    {
      if (!pGUIControl || skinType < 0)
        return pGUIControl;
      CGUIWindow* window = CServiceBroker::GetGUI()->GetWindowManager().GetWindow(iParentId);
      CGUIControl* control = window ? window->GetControl(iControlId) : nullptr;
      return control && control->GetControlType() == skinType ? control : nullptr;
    }

    void Control::setEnabled(bool enabled)
'''),
    # When Android's video decoder stops working, Kodi notes it as the video closes. This message asks for a value it was not given, and that ended the
    # app (AND-8, rig run 51620462900). It is the only such message in Kodi's code for Android.
    ('xbmc/cores/VideoPlayer/DVDCodecs/Video/DVDVideoCodecAndroidMediaCodec.cpp', '"CDVDVideoCodecAndroidMediaCodec::{}: queueInputBuffer failed");',
     '"CDVDVideoCodecAndroidMediaCodec::{}: queueInputBuffer failed",\n                  __func__);'),
    # The video has a window of its own, and Android lays it out anew when the phone turns: for a moment with height 0. Kodi gave it its size only with a
    # new picture, and remembered what it had asked for, not what the window got. A decoder that cannot hand on its pictures brings no new one: black for
    # good (AND-9, rig run 51626327344). Now each drawing of the screen compares the two, and a window wrong for a quarter of a second is put right.
    ('xbmc/platform/android/activity/JNIXBMCVideoView.h', '  void setSurfaceRect(const CRect& rect);\n',
     '''  void setSurfaceRect(const CRect& rect);
  bool hasSize(const CRect& rect) const
  {
    return m_width == int(rect.x2) - int(rect.x1) && m_height == int(rect.y2) - int(rect.y1);
  }
  int width() const { return m_width; }
  int height() const { return m_height; }
'''),
    ('xbmc/platform/android/activity/JNIXBMCVideoView.h', '  CRect m_surfaceRect;\n', '  CRect m_surfaceRect;\n  std::atomic<int> m_width{0};\n  std::atomic<int> m_height{0};\n'),
    ('xbmc/platform/android/activity/JNIXBMCVideoView.h', 'namespace jni\n{\n\nclass CJNIXBMCVideoView', '#include <atomic>\n\nnamespace jni\n{\n\nclass CJNIXBMCVideoView'),
    ('xbmc/platform/android/activity/JNIXBMCVideoView.cpp', '''int width, int height)
{
  if (m_callback)
''', '''int width, int height)
{
  m_width = width;
  m_height = height;
  if (m_callback)
'''),
    ('xbmc/cores/VideoPlayer/DVDCodecs/Video/DVDVideoCodecAndroidMediaCodec.h', '  void RenderUpdate(const CRect& DestRect, int64_t displayTime);\n',
     '  void RenderUpdate(const CRect& DestRect, int64_t displayTime);\n  std::shared_ptr<jni::CJNIXBMCVideoView> GetVideoView() const { return m_videoview; }\n'),
    ('xbmc/cores/VideoPlayer/VideoRenderers/HwDecRender/RendererMediaCodecSurface.h', '  void ReleaseVideoBuffer(int idx, bool render);\n',
     '  void ReleaseVideoBuffer(int idx, bool render);\n  void PutWindowRight();\n'),
    ('xbmc/cores/VideoPlayer/VideoRenderers/HwDecRender/RendererMediaCodecSurface.h', '  int m_lastIndex = -1;\n',
     '''  int m_lastIndex = -1;
  std::shared_ptr<jni::CJNIXBMCVideoView> m_videoView;
  std::chrono::steady_clock::time_point m_windowWrongSince{};
  int m_windowTries = 0;
'''),
    ('xbmc/cores/VideoPlayer/VideoRenderers/HwDecRender/RendererMediaCodecSurface.h', 'class CRendererMediaCodecSurface : public CBaseRenderer\n',
     '#include <chrono>\n#include <memory>\n\nnamespace jni\n{\nclass CJNIXBMCVideoView;\n}\n\nclass CRendererMediaCodecSurface : public CBaseRenderer\n'),
    ('xbmc/cores/VideoPlayer/VideoRenderers/HwDecRender/RendererMediaCodecSurface.cpp', '#include "platform/android/activity/XBMCApp.h"\n',
     '#include "platform/android/activity/JNIXBMCVideoView.h"\n#include "platform/android/activity/XBMCApp.h"\n'),
    ('xbmc/cores/VideoPlayer/VideoRenderers/HwDecRender/RendererMediaCodecSurface.cpp', '''      if (render && m_bConfigured)
        mcvb->RenderUpdate(m_surfDestRect, CXBMCApp::Get().GetNextFrameTime());
''', '''      if (render && m_bConfigured)
      {
        m_videoView = mcvb->GetVideoView();
        mcvb->RenderUpdate(m_surfDestRect, CXBMCApp::Get().GetNextFrameTime());
      }
'''),
    ('xbmc/cores/VideoPlayer/VideoRenderers/HwDecRender/RendererMediaCodecSurface.cpp', '''    ReleaseVideoBuffer(index, true);
    m_lastIndex = index;
  }
}
''', '''    ReleaseVideoBuffer(index, true);
    m_lastIndex = index;
  }
  PutWindowRight();
}

void CRendererMediaCodecSurface::PutWindowRight()
{
  if (!m_videoView || m_surfDestRect.IsEmpty())
    return;

  const CRect rect = CXBMCApp::Get().MapRenderToDroid(m_surfDestRect);
  const auto now = std::chrono::steady_clock::now();
  if (rect == m_videoView->getSurfaceRect() && m_videoView->hasSize(rect))
  {
    m_windowWrongSince = {};
    m_windowTries = 0;
  }
  else if (m_windowWrongSince == std::chrono::steady_clock::time_point{})
    m_windowWrongSince = now; // Android changes the window a moment after it is asked
  else if (now - m_windowWrongSince > std::chrono::milliseconds(250) && m_windowTries < 20)
  {
    m_windowWrongSince = now;
    ++m_windowTries;
    CLog::Log(LOGINFO, "Video window put right: {} x {}, was {} x {}", int(rect.Width()),
              int(rect.Height()), m_videoView->width(), m_videoView->height());
    m_videoView->setSurfaceRect(rect);
  }
}
'''),
    # ReimaginedInstall(path): the app installs its own update (android_install.py).
    ('xbmc/platform/android/activity/CMakeLists.txt', '            AndroidKeyboard.cpp\n', '            AndroidKeyboard.cpp\n            AndroidInstall.cpp\n'),
    ('xbmc/platform/android/activity/CMakeLists.txt', '            AndroidKeyboard.h\n', '            AndroidKeyboard.h\n            AndroidInstall.h\n'),
    ('xbmc/platform/android/activity/XBMCApp.cpp', '#include "XBMCApp.h"\n', '#include "XBMCApp.h"\n\n#include "AndroidInstall.h"\n'),
    ('xbmc/platform/android/activity/XBMCApp.cpp', '  std::string action = intent.getAction();\n  CLog::Log(LOGDEBUG, "CXBMCApp::onNewIntent',
     '  if (REIMAGINED::InstallStatus(static_cast<jobject>(intent.get_raw())))\n    return;\n\n  std::string action = intent.getAction();\n  CLog::Log(LOGDEBUG, "CXBMCApp::onNewIntent'),
    ('xbmc/interfaces/builtins/AndroidBuiltins.cpp', '#include "messaging/ApplicationMessenger.h"\n', '#include "messaging/ApplicationMessenger.h"\n#include "platform/android/activity/AndroidInstall.h"\n'),
    ('xbmc/interfaces/builtins/AndroidBuiltins.cpp', '// Note: For new Texts with comma add',
     'static int ReimaginedInstall(const std::vector<std::string>& params)\n{\n  REIMAGINED::Install(params[0]);\n  return 0;\n}\n\n// Note: For new Texts with comma add'),
    ('xbmc/interfaces/builtins/AndroidBuiltins.cpp', '  return {{"startandroidactivity",\n',
     '  return {{"reimaginedinstall", {"Install an update of this app from Download/Kodi Updates.", 1, ReimaginedInstall}},\n          {"startandroidactivity",\n'),
    # ReimaginedNotices: Android asks "Allow notifications?" (android_ask.py). Each line here goes beside what the installer's lines above have put there.
    ('xbmc/platform/android/activity/CMakeLists.txt', '            AndroidInstall.cpp\n', '            AndroidInstall.cpp\n            AndroidAsk.cpp\n'),
    ('xbmc/platform/android/activity/CMakeLists.txt', '            AndroidInstall.h\n', '            AndroidInstall.h\n            AndroidAsk.h\n'),
    ('xbmc/interfaces/builtins/AndroidBuiltins.cpp', '#include "platform/android/activity/AndroidInstall.h"\n',
     '#include "platform/android/activity/AndroidAsk.h"\n#include "platform/android/activity/AndroidInstall.h"\n'),
    ('xbmc/interfaces/builtins/AndroidBuiltins.cpp', '// Note: For new Texts with comma add',
     'static int ReimaginedNotices(const std::vector<std::string>& params)\n{\n  REIMAGINED::AskForNotices();\n  return 0;\n}\n\n// Note: For new Texts with comma add'),
    ('xbmc/interfaces/builtins/AndroidBuiltins.cpp', '          {"startandroidactivity",\n',
     '          {"reimaginednotices", {"Have Android ask whether this app may show notifications.", 0, ReimaginedNotices}},\n          {"startandroidactivity",\n'),
    # ReimaginedTurn(free|sideways|upright): a tablet turns as it is held, and its pages come from the folder for that direction (android_turn.py asks for it).
    # On a phone nobody calls it, and everything stays as it was.
    ('xbmc/platform/android/activity/XBMCApp.h', '  static int android_printf(const char *format, ...);\n', '  static int android_printf(const char *format, ...);\n  static void LetTabletTurn();\n'),
    ('xbmc/interfaces/builtins/AndroidBuiltins.cpp', '#include "platform/android/activity/AndroidAsk.h"\n',
     '#include "addons/Skin.h"\n#include "platform/android/activity/AndroidAsk.h"\n#include "platform/android/activity/XBMCApp.h"\n'),
    ('xbmc/interfaces/builtins/AndroidBuiltins.cpp', '// Note: For new Texts with comma add',
     'static int ReimaginedTurn(const std::vector<std::string>& params)\n{\n  if (params[0] == "free")\n    CXBMCApp::LetTabletTurn();\n'
     '  else if (params[0] == "sideways" || params[0] == "upright")\n    ADDON::CSkinInfo::SetPagesSideways(params[0] == "sideways");\n  return 0;\n}\n\n// Note: For new Texts with comma add'),
    ('xbmc/interfaces/builtins/AndroidBuiltins.cpp', '          {"startandroidactivity",\n',
     '          {"reimaginedturn", {"A tablet turns freely, or its pages come from the folder for this direction.", 1, ReimaginedTurn}},\n          {"startandroidactivity",\n'),
)


# A script's button, label or bar points at the one Kodi has on its page. A page that is loaded again (each time the phone turns, so twice for every video)
# gets new ones, and the script went on using the old, freed ones: some calls looked first and waited for the screen's lock after that, some took no lock.
# Reading a label during a reload ends stock Kodi 20.5 within a tenth of a second as well. Now each of these calls takes the lock first and then asks the
# page which control it has under that number; with none there, it answers as for a control that is on no page.
WITH_LOCK = ('ControlTextBox::getText', 'ControlButton::setLabel', 'ControlButton::setDisabledColor', 'ControlButton::getLabel', 'ControlButton::getLabel2',
             'ControlImage::setImage', 'ControlImage::setColorDiffuse', 'ControlRadioButton::setSelected', 'ControlRadioButton::isSelected',
             'ControlRadioButton::setLabel', 'ControlRadioButton::setRadioDimension', 'Control::setEnabled', 'Control::setVisible', 'Control::isVisible',
             'Control::setVisibleCondition', 'Control::setEnableCondition', 'Control::setAnimations', 'Control::setPosition', 'Control::setWidth',
             'Control::setHeight', 'Control::setNavigation', 'Control::controlUp', 'Control::controlDown', 'Control::controlLeft', 'Control::controlRight',
             'ControlEdit::setType', 'ControlList::getSelectedPosition', 'ControlList::getSelectedItem')
# These never waited for the next picture of the screen, and a page with many bars would become slow if they did: the graphics lock is enough.
WITHOUT = ('ControlTextBox::scroll', 'ControlTextBox::autoScroll', 'ControlProgress::setPercent', 'ControlProgress::getPercent', 'ControlSlider::getPercent',
           'ControlSlider::setPercent', 'ControlSlider::getInt', 'ControlSlider::setInt', 'ControlSlider::getFloat', 'ControlSlider::setFloat')
CONTROLS = 'xbmc/interfaces/legacy/Control.cpp'


def controls(text):
    now = '      CGUIControl* const pGUIControl = Current(); // not the one of before a reload\n'
    screen = '      XBMCAddonUtils::GuiLock screen(languageHook, false);\n' + now
    graphics = '''      DelayedCallGuard waiting(languageHook);
      std::unique_lock<CCriticalSection> screen(CServiceBroker::GetWinSystem()->GetGfxContext());
''' + now
    for names, lines in ((WITH_LOCK, screen), (WITHOUT, graphics)):
        for name in names:
            text, count = re.subn(r'(?m)^(    [^\n]*[ *]%s\([^{;]*\)\n    \{\n)(?=(?:(?!^    \}).*\n)*?.*pGUIControl)' % name, lambda found: found[1] + lines, text)
            if count != 1:
                raise ValueError('%s changed' % name)
    return text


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
    for name, text in {**android_keyboard.FILES, **android_install.FILES, **android_ask.FILES}.items():
        (source / KEYBOARD_PLACE / name).write_text(text, encoding='utf-8')
    (source / CONTROLS).write_text(controls((source / CONTROLS).read_text(encoding='utf-8')), encoding='utf-8')
    changed = subprocess.run(['git', '-C', str(source), 'status', '--porcelain'], check=True, capture_output=True, text=True).stdout
    if any(line[3:].startswith(tuple(name.rstrip('*') for name in APPLE)) for line in changed.splitlines()):
        raise ValueError('An Apple-only file was changed')
    return changed


if __name__ == '__main__':
    print(apply(*sys.argv[1:3]))
