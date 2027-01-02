// Turns the app's screen in Apple's simulator, which has no command for it. Only ever in the simulator's copy (scripts/ios_simulator.py): loaded beside the app, never packed.
// It asks iOS the way the app does for a film (requestGeometryUpdate), so iOS answers by the app's own rules: an app that may not turn stays as it is.
#import <UIKit/UIKit.h>
#import <notify.h>

static void turn(UIInterfaceOrientationMask to)
{
  for (UIScene* scene in UIApplication.sharedApplication.connectedScenes)
  {
    if (![scene isKindOfClass:[UIWindowScene class]])
      continue;
    UIWindowSceneGeometryPreferencesIOS* wish = [[UIWindowSceneGeometryPreferencesIOS alloc] initWithInterfaceOrientations:to];
    [(UIWindowScene*)scene requestGeometryUpdateWithPreferences:wish
                                                   errorHandler:^(NSError* error) {
                                                     fprintf(stderr, "look: not turned: %s\n", error.localizedDescription.UTF8String);
                                                   }];
  }
}

__attribute__((constructor)) static void listen(void)
{
  static int sideways, upright;
  notify_register_dispatch("kodi.look.sideways", &sideways, dispatch_get_main_queue(), ^(int token) {
    turn(UIInterfaceOrientationMaskLandscapeRight);
  });
  notify_register_dispatch("kodi.look.upright", &upright, dispatch_get_main_queue(), ^(int token) {
    turn(UIInterfaceOrientationMaskPortrait);
  });
}
