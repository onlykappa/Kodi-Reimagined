"""AndroidAsk.h and .cpp for our Kodi library, written into its source by patch_source.py: the built-in ReimaginedNotices, with which the app has Android ask
"Allow notifications?" (Sir, 2026-12-31: once, at the first download; android_notices.py knows when, and never asks twice).

Android 13 and newer asks for this only from the app's window and on Android's own thread, where Python cannot get. It asks for this one permission and nothing else.
What the person answers is not told: android_notices.Phone.allowed() sees it."""
FILES = {
    'AndroidAsk.h': r'''// Has Android ask "Allow notifications?" (ReimaginedNotices). Added by migration/android/kodi/patch_source.py of Kodi Reimagined.
// SPDX-License-Identifier: GPL-2.0-or-later
#pragma once

namespace REIMAGINED
{
// The answer goes to the Home window's property Reimagined.Notices: asked, allowed (it was before), older (before Android 13), failed.
void AskForNotices();
} // namespace REIMAGINED
''',
    'AndroidAsk.cpp': r'''// Has Android ask "Allow notifications?" (ReimaginedNotices). Added by migration/android/kodi/patch_source.py of Kodi Reimagined.
// SPDX-License-Identifier: GPL-2.0-or-later
#include "AndroidAsk.h"

#include "ServiceBroker.h"
#include "guilib/GUIComponent.h"
#include "guilib/GUIWindow.h"
#include "guilib/GUIWindowManager.h"
#include "guilib/WindowIDs.h"
#include "platform/android/activity/JNIMainActivity.h"
#include "utils/Variant.h"
#include "utils/log.h"

#include <string>
#include <thread>

#include <androidjni/JNIThreading.h>
#include <jni.h>

namespace
{
constexpr const char* PERMISSION = "android.permission.POST_NOTIFICATIONS";
constexpr int ANDROID_13 = 33;
constexpr int REQUEST = 1313; // ours; nobody waits for the result

void Say(const char* answer)
{
  CGUIComponent* gui = CServiceBroker::GetGUI();
  CGUIWindow* home = gui ? gui->GetWindowManager().GetWindow(WINDOW_HOME) : nullptr;
  if (home)
    home->SetProperty("Reimagined.Notices", CVariant(std::string(answer)));
  CLog::Log(LOGINFO, "Reimagined notices: {}", answer);
}

// On Android's own thread. Nothing of Java is called once something has failed.
const char* Ask(JNIEnv* env)
{
  jclass version = env->FindClass("android/os/Build$VERSION");
  jfieldID release = version ? env->GetStaticFieldID(version, "SDK_INT", "I") : nullptr;
  if (!release)
    return "failed";
  if (env->GetStaticIntField(version, release) < ANDROID_13)
    return "older";

  const jni::CJNIMainActivity* app = jni::CJNIMainActivity::GetAppInstance();
  jobject window = app ? static_cast<jobject>(app->CJNIContext::get_raw()) : nullptr;
  jclass kind = window ? env->GetObjectClass(window) : nullptr;
  jmethodID check = kind ? env->GetMethodID(kind, "checkSelfPermission", "(Ljava/lang/String;)I") : nullptr;
  jmethodID ask = check ? env->GetMethodID(kind, "requestPermissions", "([Ljava/lang/String;I)V") : nullptr;
  jstring name = ask ? env->NewStringUTF(PERMISSION) : nullptr;
  if (!name)
    return "failed";
  const jint now = env->CallIntMethod(window, check, name);
  if (env->ExceptionCheck())
    return "failed";
  if (now == 0) // PERMISSION_GRANTED
    return "allowed";

  jclass text = env->FindClass("java/lang/String");
  jobjectArray names = text ? env->NewObjectArray(1, text, name) : nullptr;
  if (!names)
    return "failed";
  env->CallVoidMethod(window, ask, names, static_cast<jint>(REQUEST));
  return env->ExceptionCheck() ? "failed" : "asked";
}

void OnAndroidsThread(void*)
{
  JNIEnv* env = xbmc_jnienv();
  const char* answer = "failed";
  const bool room = env->PushLocalFrame(16) == 0;
  if (room)
    answer = Ask(env);
  if (env->ExceptionCheck())
  {
    env->ExceptionDescribe();
    env->ExceptionClear();
  }
  if (room)
    env->PopLocalFrame(nullptr);
  // Not from here: it waits for Kodi's screen, and Kodi's screen may be waiting for this thread.
  std::thread([answer] { Say(answer); }).detach();
}
} // namespace

namespace REIMAGINED
{
void AskForNotices()
{
  jni::CJNIMainActivity::runNativeOnUiThread(OnAndroidsThread, nullptr);
}
} // namespace REIMAGINED
''',
}
