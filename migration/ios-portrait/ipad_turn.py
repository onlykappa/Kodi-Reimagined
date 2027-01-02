"""iPads turn as they are held (Sir, 2026-12-31: tablets come with 1.5). Applied to Kodi 21.3 after kodi-21.3-portrait.patch, for the iPhone app only.

    python3 ipad_turn.py <Kodi's source, already patched>

A file of its own, because Android's library is built from that patch too and brings its own turning (migration/android/kodi/patch_source.py). The rules for a page's
folder are Android's word for word (fbe1f06f), so that both tablets behave alike.

A film on an iPad (r44) stays as the iPad is held, with or without sideways pages: full width, black above and below, and the controls lie on the picture. Before, Kodi
asked for sideways; iPadOS 26 does not turn for that, it made the app a floating window (simulator run 53110045292).

An iPhone never gets past `userInterfaceIdiom` (OnTablet): s_tabletTurns and s_tabletFilm stay false there, and with them every question below gives the answer it gave before.
Each piece of text must be there exactly once, or the build stops."""
from pathlib import Path
import sys

CONTROLLER = 'xbmc/platform/darwin/ios/XBMCController.mm'
BUILTINS = 'xbmc/interfaces/builtins/PlayerBuiltins.cpp'

# Which folder a page comes from. The same as Android's.
PAGES = (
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
    ('xbmc/addons/Skin.cpp', '#include "Skin.h"\n', '#include "Skin.h"\n\n#include <algorithm>\n#include <atomic>\n#include <iterator>\n#include <utility>\n#include <vector>\n'),
    ('xbmc/application/ApplicationSkinHandling.cpp', '''    return; // Don't allow reload before skin is loaded by system
''', '''    return; // Don't allow reload before skin is loaded by system

  if (ADDON::CSkinInfo::ReloadWhenUpright())
  {
    CLog::Log(LOGINFO, "The skin's reload waits until the phone is upright");
    return;
  }
'''),
    ('xbmc/guilib/GUIWindow.cpp', '#include "ServiceBroker.h"\n#include "addons/Skin.h"\n', '#include "ServiceBroker.h"\n#include "WindowIDs.h"\n#include "addons/Skin.h"\n'),
    ('xbmc/guilib/GUIWindow.cpp', '''    strLowerPath =  g_SkinInfo->GetSkinPath(strFileNameLower, &m_coordsRes);
    strPath = g_SkinInfo->GetSkinPath(strFileName, &m_coordsRes);
''', '''    const int id = GetID();
    const bool page = !IsDialog() && id != WINDOW_FULLSCREEN_VIDEO && id != WINDOW_VISUALISATION &&
                      id != WINDOW_SLIDESHOW && id != WINDOW_FULLSCREEN_GAME && id != WINDOW_SCREENSAVER;
    strLowerPath =  g_SkinInfo->GetSkinPath(strFileNameLower, &m_coordsRes, "", page);
    strPath = g_SkinInfo->GetSkinPath(strFileName, &m_coordsRes, "", page);
'''),
)

# The built-in ReimaginedTurn(free|sideways|upright), as Android's. It stands beside our SetVideoSaturation.
COMMAND = (
    (BUILTINS, '#include <atomic>\n#include <cstdlib>\n#include <math.h>\n', '''#include <atomic>
#include <cstdlib>
#include <math.h>

#if defined(TARGET_DARWIN_IOS)
#include "ServiceBroker.h"
#include "addons/Skin.h"
#include "messaging/ApplicationMessenger.h"
#include "settings/DisplaySettings.h"
#endif
'''),
    (BUILTINS, 'CBuiltins::CommandMap CPlayerBuiltins::GetOperations() const\n{\n', '''#if defined(TARGET_DARWIN_IOS)
namespace KODI_IOS
{
void LetTabletTurn(); // XBMCController.mm: nothing on an iPhone
bool TabletTurns();

// Kodi's application thread, before the windows are laid out for the turned screen. Called on an iPad only.
void TabletScreenTurned()
{
  const RESOLUTION_INFO& screen = CDisplaySettings::GetInstance().GetResolutionInfo(RES_DESKTOP);
  const bool sideways = screen.iWidth > screen.iHeight;
  ADDON::CSkinInfo::SetPhoneSideways(sideways);
  if (!sideways && ADDON::CSkinInfo::TakeWaitingReload())
    CServiceBroker::GetAppMessenger()->PostMsg(TMSG_EXECUTE_BUILT_IN, -1, -1, nullptr, "ReloadSkin");
}
}

/*! \\brief An iPad turns as it is held, and its pages come from the folder for that direction (tablet_turn.py asks for it).
 *  \\param params The parameters.
 *  \\details params[0] = free, sideways or upright. On an iPhone it does nothing.
 */
static int ReimaginedTurn(const std::vector<std::string>& params)
{
  if (params[0] == "free")
    KODI_IOS::LetTabletTurn();
  else if ((params[0] == "sideways" || params[0] == "upright") && KODI_IOS::TabletTurns())
    ADDON::CSkinInfo::SetPagesSideways(params[0] == "sideways");
  return 0;
}
#endif

CBuiltins::CommandMap CPlayerBuiltins::GetOperations() const
{
'''),
    (BUILTINS, '           {"setvideosaturation",  {"Kodi iOS: set the video saturation (-50..50)", 1, SetVideoSaturation}},\n',
     '''           {"setvideosaturation",  {"Kodi iOS: set the video saturation (-50..50)", 1, SetVideoSaturation}},
#if defined(TARGET_DARWIN_IOS)
           {"reimaginedturn",      {"An iPad turns freely, or its pages come from the folder for this direction.", 1, ReimaginedTurn}},
#endif
'''),
)

# The screen itself.
SCREEN = (
    (CONTROLLER, '@interface KodiTouchRootView : UIView\n@end\n', '''@interface KodiTouchRootView : UIView
@end

// Kodi-iOS r42: an iPad turns as it is held, once the app has pages for it held sideways (the built-in ReimaginedTurn).
// On an iPhone this stays false, and everything that asks for it does what it did before.
static std::atomic<bool> s_tabletTurns{false};
// Kodi-iOS r44: a film has the screen of an iPad. Set in turnTablet only, which no iPhone enters.
static std::atomic<bool> s_tabletFilm{false};

static bool OnTablet()
{
  static const bool tablet = UIDevice.currentDevice.userInterfaceIdiom == UIUserInterfaceIdiomPad;
  return tablet;
}

namespace KODI_IOS
{
void TabletScreenTurned(); // PlayerBuiltins.cpp

bool TabletTurns()
{
  return s_tabletTurns;
}

bool TabletFilm()
{
  return s_tabletFilm;
}

void LetTabletTurn()
{
  // Any thread.
  dispatch_async(dispatch_get_main_queue(), ^{
    if (!OnTablet() || s_tabletTurns.exchange(true))
      return;
    CLog::Log(LOGINFO, "Tablet: turns as it is held");
    [UIDevice.currentDevice beginGeneratingDeviceOrientationNotifications]; // or it does not say how it is held
    [g_xbmcController applyVideoOrientation];
  });
}
} // namespace KODI_IOS
'''),
    (CONTROLLER, '''  // Info.plist lists landscape too, or iOS could never turn the picture for playback.
''', '''  // Info.plist lists landscape too, or iOS could never turn the picture for playback.
  if (OnTablet() && ![[IOSScreenManager sharedInstance] isExternalScreen] && (s_tabletTurns || s_videoLandscape))
    return UIInterfaceOrientationMaskAll; // r44: a film too, the person turns the iPad
'''),
    (CONTROLLER, '- (void)applyVideoOrientation\n{\n', '''- (BOOL)turnTablet:(UIWindowScene*)scene forVideo:(BOOL)video
{
  // Main thread, an iPad only. YES: nothing more to do. NO: upright pages only and no film, the phone's way below sees to it.
  static BOOL wasVideo = NO; // a video had the screen at the last look
  static BOOL before = NO; // the screen was sideways before that video
  static BOOL told = NO; // iOS knows that every direction is free
  static int back = 0; // so many more tries to stand upright again
  static int wait = 0; // so many more looks until iOS has to be asked
  const BOOL sideways = UIInterfaceOrientationIsLandscape(scene.interfaceOrientation);
  if (video != wasVideo)
  {
    // r44: no turn comes with a film, so the pages are laid out here for the picture, or for the whole screen again.
    CLog::Log(LOGINFO, "Tablet: {}", video ? "a film, as the iPad is held" : "the film is over");
    s_tabletFilm = video;
    [self coverTablet];
    [self applyRotatedScreen];
  }
  if (video)
  {
    if (!wasVideo)
    {
      before = sideways;
      if (@available(iOS 16.0, *))
        [self setNeedsUpdateOfSupportedInterfaceOrientations];
      else
        [UIViewController attemptRotationToDeviceOrientation];
    }
    wasVideo = YES;
    told = NO;
    return YES;
  }
  if (!s_tabletTurns)
  {
    if (wasVideo)
    {
      // Upright pages only: iOS turns back by itself once it hears that. It is asked only when it has not after two seconds.
      wasVideo = NO;
      wait = 4;
      if (@available(iOS 16.0, *))
        [self setNeedsUpdateOfSupportedInterfaceOrientations];
      else
        [UIViewController attemptRotationToDeviceOrientation];
    }
    if (wait > 0 && sideways)
    {
      --wait;
      return YES;
    }
    wait = 0;
    return NO;
  }
  if (!told)
  {
    told = YES;
    if (@available(iOS 16.0, *))
      [self setNeedsUpdateOfSupportedInterfaceOrientations];
    else
      [UIViewController attemptRotationToDeviceOrientation];
    if (wasVideo && sideways)
    {
      // iOS turns only when the iPad is moved. After a video it stands as it is held, or, lying flat, as before the video.
      const UIDeviceOrientation held = UIDevice.currentDevice.orientation;
      if (!(UIDeviceOrientationIsValidInterfaceOrientation(held) ? UIDeviceOrientationIsLandscape(held) : before))
        back = 6;
    }
    wasVideo = NO;
  }
  if (back > 0 && sideways)
  {
    --back; // a request can be refused while the screen turns
    if (@available(iOS 16.0, *))
    {
      auto prefs = [[UIWindowSceneGeometryPreferencesIOS alloc] initWithInterfaceOrientations:UIInterfaceOrientationMaskPortrait];
      [scene requestGeometryUpdateWithPreferences:prefs errorHandler:nil];
    }
    else
    {
      [[UIDevice currentDevice] setValue:@(UIInterfaceOrientationPortrait) forKey:@"orientation"];
      [UIViewController attemptRotationToDeviceOrientation];
    }
  }
  else
    back = 0;
  return YES;
}

- (void)applyVideoOrientation
{
'''),
    (CONTROLLER, '''  if (!scene || [[IOSScreenManager sharedInstance] isExternalScreen])
    return;
  if (static_cast<bool>(UIInterfaceOrientationIsLandscape(scene.interfaceOrientation)) == want)
''', '''  if (!scene || [[IOSScreenManager sharedInstance] isExternalScreen])
    return;
  if (OnTablet() && [self turnTablet:scene forVideo:want])
    return;
  if (static_cast<bool>(UIInterfaceOrientationIsLandscape(scene.interfaceOrientation)) == want)
'''),
    (CONTROLLER, '''  [g_xbmcController setGUIInsetsFromMainThread:NO];
  winSystem->GetGfxContext().SetVideoResolution(RES_DESKTOP, true);
''', '''  [g_xbmcController setGUIInsetsFromMainThread:NO];
  if (s_tabletTurns)
    KODI_IOS::TabletScreenTurned();
  winSystem->GetGfxContext().SetVideoResolution(RES_DESKTOP, true);
'''),
)

# A film on an iPad (r44).
SKIN, WINDOW, SUBTITLES = 'xbmc/addons/Skin.cpp', 'xbmc/guilib/GUIWindow.cpp', 'xbmc/cores/VideoPlayer/VideoRenderers/OverlayRenderer.cpp'
ASK = '''
namespace KODI_IOS
{
bool TabletFilm(); // XBMCController.mm: false on an iPhone
}
'''
FILM = (
    (CONTROLLER, '''- (void)viewWillTransitionToSize:(CGSize)size
''', '''- (void)coverTablet
{
  // Main thread, an iPad: the same black cover while the pages change their place without a turn.
  if (!s_rotationCover)
  {
    s_rotationCover = [[UIView alloc] initWithFrame:CGRectZero];
    s_rotationCover.backgroundColor = UIColor.blackColor;
    s_rotationCover.userInteractionEnabled = NO;
  }
  const CGFloat side = MAX(m_window.bounds.size.width, m_window.bounds.size.height);
  s_rotationCover.frame = CGRectMake(0, 0, side, side);
  [s_rotationCover.layer removeAllAnimations];
  s_rotationCover.alpha = 1.0;
  [m_window addSubview:s_rotationCover];
  [m_window bringSubviewToFront:s_rotationCover];
  HideRotationCover(++s_rotationTurn, 0.6);
}

- (void)viewWillTransitionToSize:(CGSize)size
'''),
    (CONTROLLER, '''  if (s_videoLandscape || UIEdgeInsetsEqualToEdgeInsets(insets, UIEdgeInsetsZero))
''', '''  if (s_tabletFilm)
  {
    // r44: the controls are a 16:9 page. What the iPad has more stays free above and below, so they keep their shape and lie on the picture.
    const RESOLUTION_INFO& screen = CDisplaySettings::GetInstance().GetCurrentResolutionInfo();
    const float bar = MAX(0.0f, (screen.iHeight - screen.iWidth * 9.0f / 16.0f) / 2.0f);
    guiInsets = EdgeInsets(0.0f, bar, 0.0f, bar);
    return;
  }
  if (s_videoLandscape || UIEdgeInsetsEqualToEdgeInsets(insets, UIEdgeInsetsZero))
'''),
    # Everything over the film (controls, menus, a question) comes from the folder for a wide screen, as on a phone that has turned. An upright page would be pressed flat.
    (SKIN, '''  // The folder `tablet` holds the pages''', '''  const bool film = !page && KODI_IOS::TabletFilm();
  if (film && target.iWidth < target.iHeight)
    std::swap(target.iWidth, target.iHeight);
  // The folder `tablet` holds the pages'''),
    (SKIN, 'const bool tablet = s_pagesSideways && target.iWidth > target.iHeight;', 'const bool tablet = s_pagesSideways && !film && target.iWidth > target.iHeight;'),
    (SKIN, '#include <utility>\n#include <vector>\n', '#include <utility>\n#include <vector>\n' + ASK),
    # A tap on the black above or below is a tap on the picture's edge: it shows or hides the controls.
    (WINDOW, '#include "WindowIDs.h"\n#include "addons/Skin.h"\n', '#include "WindowIDs.h"\n#include "addons/Skin.h"\n' + ASK + '\n'),
    (WINDOW, '''  // create the mouse event
''', '''  if (KODI_IOS::TabletFilm())
  {
    const float last = m_coordsRes.iHeight - 1.0f;
    mousePoint.y = mousePoint.y < 1.0f ? 1.0f : mousePoint.y > last ? last : mousePoint.y;
  }

  // create the mouse event
'''),
    # Subtitles take their size and place from the screen's height: on an upright iPad they would be half as large again, and far below the picture.
    (SUBTITLES, '#include "windowing/GraphicContext.h"\n', '#include "windowing/GraphicContext.h"\n' + ASK),
    (SUBTITLES, '''void CRenderer::SetVideoRect(CRect &source, CRect &dest, CRect &view)
{
''', '''void CRenderer::SetVideoRect(CRect &source, CRect &dest, CRect &view)
{
  if (KODI_IOS::TabletFilm())
  {
    // A 16:9 screen around the picture, or the picture itself when it is higher.
    const float height = std::min(view.Height(), std::max(view.Width() * 9.0f / 16.0f, dest.Height()));
    const float middle = (view.y1 + view.y2) / 2.0f;
    view.y1 = middle - height / 2.0f;
    view.y2 = middle + height / 2.0f;
  }
'''),
    (SUBTITLES, '''  m_saveSubtitlePosition = false;
  RESOLUTION_INFO resInfo = CServiceBroker::GetWinSystem()->GetGfxContext().GetResInfo();
''', '''  m_saveSubtitlePosition = false;
  RESOLUTION_INFO resInfo = CServiceBroker::GetWinSystem()->GetGfxContext().GetResInfo();
  if (KODI_IOS::TabletFilm())
    resInfo.iHeight = resInfo.iSubtitles = static_cast<int>(m_rv.Height());
'''),
    (SUBTITLES, '''  // Set position of subtitles based on video calibration settings
  RESOLUTION_INFO resInfo = CServiceBroker::GetWinSystem()->GetGfxContext().GetResInfo();
''', '''  // Set position of subtitles based on video calibration settings
  RESOLUTION_INFO resInfo = CServiceBroker::GetWinSystem()->GetGfxContext().GetResInfo();
  if (KODI_IOS::TabletFilm())
    resInfo.iHeight = resInfo.iSubtitles = static_cast<int>(m_rv.Height());
'''),
)
EDITS = PAGES + COMMAND + SCREEN + FILM


def turned(name, text):
    """This file's text with its changes."""
    for where, old, new in EDITS:
        if where == name:
            if text.count(old) != 1:
                raise ValueError('%s changed: %s' % (name, old.strip().splitlines()[0]))
            text = text.replace(old, new)
    return text


def apply(source):
    """Everything is looked at before anything is written."""
    source = Path(source)
    made = {name: turned(name, (source / name).read_text(encoding='utf-8')) for name in dict.fromkeys(name for name, _, _ in EDITS)}
    for name, text in made.items():
        (source / name).write_text(text, encoding='utf-8')
    return sorted(made)


if __name__ == '__main__':
    print('iPads turn: ' + ', '.join(apply(sys.argv[1])))
