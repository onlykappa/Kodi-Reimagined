"""AndroidInstall.h and .cpp for our Kodi library, written into its source by patch_source.py: the built-in ReimaginedInstall(path), with which the app
installs its own update (board v1.5/mobile-09, A to D). Android's PackageInstaller is asked from C++: the app's Java stays the official one.

Any add-on can call a built-in, so it is not a general installer: only a file in Download/Kodi Updates, only when that file's package is this app's own
(Android is told the same, so a file swapped afterwards is refused too), and Android itself refuses another signing key. Kodi's main activity is open to
other apps, so Android's answer about an install is only believed with the secret sent with that install: anything else could make Kodi open a page of
another app's choosing."""
FILES = {
    'AndroidInstall.h': r'''// Installs an update of this app (ReimaginedInstall). Added by migration/android/kodi/patch_source.py of Kodi Reimagined.
// SPDX-License-Identifier: GPL-2.0-or-later
#pragma once

#include <string>

#include <jni.h>

namespace REIMAGINED
{
// The answers go to the Home window's property Reimagined.Install: permission, updating, asked, cancelled, failed.
void Install(const std::string& path);
// True when the intent is Android's answer about our install; Kodi then does nothing else with it.
bool InstallStatus(jobject intent);
} // namespace REIMAGINED
''',
    'AndroidInstall.cpp': r'''// Installs an update of this app (ReimaginedInstall). Added by migration/android/kodi/patch_source.py of Kodi Reimagined.
// SPDX-License-Identifier: GPL-2.0-or-later
#include "AndroidInstall.h"

#include "ServiceBroker.h"
#include "guilib/GUIComponent.h"
#include "guilib/GUIWindow.h"
#include "guilib/GUIWindowManager.h"
#include "guilib/WindowIDs.h"
#include "platform/android/activity/JNIMainActivity.h"
#include "utils/Variant.h"
#include "utils/log.h"

#include <atomic>
#include <cstdio>
#include <cstdlib>
#include <mutex>
#include <random>
#include <thread>
#include <vector>

#include <androidjni/JNIThreading.h>
#include <climits>
#include <sys/stat.h>

namespace
{
constexpr const char* FOLDER = "/storage/emulated/0/Download/Kodi Updates";
constexpr const char* ACTION = "reimagined.intent.INSTALL_STATUS";
constexpr const char* SECRET = "reimagined.secret";

std::atomic_bool s_busy{false};
std::mutex s_lock; // for the two below
std::string s_secret;
int s_session{-1};

void Say(const char* answer)
{
  CGUIComponent* gui = CServiceBroker::GetGUI();
  CGUIWindow* home = gui ? gui->GetWindowManager().GetWindow(WINDOW_HOME) : nullptr;
  if (home)
    home->SetProperty("Reimagined.Install", CVariant(std::string(answer)));
  CLog::Log(LOGINFO, "Reimagined install: {}", answer);
}

// Every call does nothing once one has failed; the reason is then written to Android's log.
struct Java
{
  JNIEnv* env;

  bool Fine() const { return !env->ExceptionCheck(); }

  void Forget() const
  {
    if (env->ExceptionCheck())
    {
      env->ExceptionDescribe();
      env->ExceptionClear();
    }
  }

  // The class is let go at once: the copy loop asks again for every piece, and old Android holds only 512 references.
  jmethodID Method(jobject on, const char* name, const char* signature) const
  {
    jclass kind = on && Fine() ? env->GetObjectClass(on) : nullptr;
    jmethodID found = kind ? env->GetMethodID(kind, name, signature) : nullptr;
    if (kind)
      env->DeleteLocalRef(kind);
    return found;
  }

  template<typename... Values>
  jobject Ask(jobject on, const char* name, const char* signature, Values... values) const
  {
    jmethodID method = Method(on, name, signature);
    jobject answer = method ? env->CallObjectMethod(on, method, values...) : nullptr;
    return Fine() ? answer : nullptr;
  }

  template<typename... Values>
  jint Number(jobject on, const char* name, const char* signature, Values... values) const
  {
    jmethodID method = Method(on, name, signature);
    return method ? env->CallIntMethod(on, method, values...) : -1;
  }

  template<typename... Values>
  bool Do(jobject on, const char* name, const char* signature, Values... values) const
  {
    jmethodID method = Method(on, name, signature);
    if (method)
      env->CallVoidMethod(on, method, values...);
    return method && Fine();
  }

  jstring Text(const char* text) const { return Fine() ? env->NewStringUTF(text) : nullptr; }

  std::string Read(jobject text) const
  {
    if (!text || !Fine())
      return "";
    const char* found = env->GetStringUTFChars(static_cast<jstring>(text), nullptr);
    const std::string answer = found ? found : "";
    if (found)
      env->ReleaseStringUTFChars(static_cast<jstring>(text), found);
    return answer;
  }

  int Release() const
  {
    jclass version = Fine() ? env->FindClass("android/os/Build$VERSION") : nullptr;
    jfieldID field = version ? env->GetStaticFieldID(version, "SDK_INT", "I") : nullptr;
    return field ? env->GetStaticIntField(version, field) : 0;
  }
};

jobject App()
{
  const jni::CJNIMainActivity* app = jni::CJNIMainActivity::GetAppInstance();
  return app ? static_cast<jobject>(app->CJNIContext::get_raw()) : nullptr;
}

// The file as Android will be given it: a plain .apk lying in our own folder, not reached through a link.
bool Ours(const std::string& path, std::string& real, long long& size)
{
  char folder[PATH_MAX];
  char file[PATH_MAX];
  if (!realpath(FOLDER, folder) || !realpath(path.c_str(), file))
    return false;
  real = file;
  const std::string inside = std::string(folder) + "/";
  struct stat found = {};
  if (real.compare(0, inside.size(), inside) != 0 || real.find('/', inside.size()) != std::string::npos ||
      real.size() < inside.size() + 5 || real.compare(real.size() - 4, 4, ".apk") != 0 ||
      stat(real.c_str(), &found) != 0 || !S_ISREG(found.st_mode))
    return false;
  size = static_cast<long long>(found.st_size);
  return size > 0;
}

bool Write(const Java& java, jobject session, const std::string& file, long long size)
{
  jobject out = java.Ask(session, "openWrite", "(Ljava/lang/String;JJ)Ljava/io/OutputStream;", java.Text("base.apk"), static_cast<jlong>(0), static_cast<jlong>(size));
  FILE* in = out ? std::fopen(file.c_str(), "rb") : nullptr;
  if (!in)
    return false;
  std::vector<char> piece(1 << 20);
  jbyteArray bytes = java.env->NewByteArray(static_cast<jsize>(piece.size()));
  long long written = 0;
  while (bytes && java.Fine())
  {
    const size_t got = std::fread(piece.data(), 1, piece.size(), in);
    if (!got)
      break;
    java.env->SetByteArrayRegion(bytes, 0, static_cast<jsize>(got), reinterpret_cast<const jbyte*>(piece.data()));
    if (!java.Do(out, "write", "([BII)V", bytes, static_cast<jint>(0), static_cast<jint>(got)))
      break;
    written += static_cast<long long>(got);
  }
  std::fclose(in);
  const bool whole = written == size && java.Do(session, "fsync", "(Ljava/io/OutputStream;)V", out);
  return java.Do(out, "close", "()V") && whole;
}

// nullptr: the session is with Android, which answers through InstallStatus.
const char* Start(const Java& java, const std::string& path)
{
  JNIEnv* env = java.env;
  jobject app = App();
  std::string file;
  long long size = 0;
  if (!app || !Ours(path, file, size))
    return "failed";

  const int release = java.Release();
  jobject packages = java.Ask(app, "getPackageManager", "()Landroid/content/pm/PackageManager;");
  jobject own = java.Ask(app, "getPackageName", "()Ljava/lang/String;");
  jobject info = java.Ask(packages, "getPackageArchiveInfo", "(Ljava/lang/String;I)Landroid/content/pm/PackageInfo;", java.Text(file.c_str()), static_cast<jint>(0));
  jfieldID field = info ? env->GetFieldID(env->GetObjectClass(info), "packageName", "Ljava/lang/String;") : nullptr;
  if (!field || java.Read(env->GetObjectField(info, field)) != java.Read(own))
    return "failed";

  if (release >= 26)
  {
    jmethodID may = java.Method(packages, "canRequestPackageInstalls", "()Z");
    if (!may)
      return "failed";
    const bool allowed = env->CallBooleanMethod(packages, may);
    if (!java.Fine() || !allowed)
      return java.Fine() ? "permission" : "failed";
  }
  Say("updating");

  jobject installer = java.Ask(packages, "getPackageInstaller", "()Landroid/content/pm/PackageInstaller;");
  // Sessions left from an earlier try hold a whole copy of the app each.
  jobject left = java.Ask(installer, "getMySessions", "()Ljava/util/List;");
  const jint count = left ? java.Number(left, "size", "()I") : 0;
  for (jint n = 0; n < count && n < 8; ++n)
  {
    jobject one = java.Ask(left, "get", "(I)Ljava/lang/Object;", n);
    java.Do(installer, "abandonSession", "(I)V", java.Number(one, "getSessionId", "()I"));
    java.Forget();
  }

  jclass kind = java.Fine() ? env->FindClass("android/content/pm/PackageInstaller$SessionParams") : nullptr;
  jmethodID made = kind ? env->GetMethodID(kind, "<init>", "(I)V") : nullptr;
  jobject params = made ? env->NewObject(kind, made, static_cast<jint>(1)) : nullptr; // MODE_FULL_INSTALL
  java.Do(params, "setAppPackageName", "(Ljava/lang/String;)V", own);
  if (release >= 31)
    // USER_ACTION_NOT_REQUIRED. No effect yet: Android also wants the permission UPDATE_PACKAGES_WITHOUT_USER_ACTION, which the app does not have
    // (the owner's choice), so Android asks each time.
    java.Do(params, "setRequireUserAction", "(I)V", static_cast<jint>(2));
  const jint id = java.Number(installer, "createSession", "(Landroid/content/pm/PackageInstaller$SessionParams;)I", params);
  if (!params || !java.Fine() || id < 0)
    return "failed";
  jobject session = java.Ask(installer, "openSession", "(I)Landroid/content/pm/PackageInstaller$Session;", id);
  bool sent = session && Write(java, session, file, size);

  if (sent)
  {
    std::random_device random;
    const std::string secret = std::to_string(random()) + "-" + std::to_string(random()) + "-" + std::to_string(random());
    {
      std::lock_guard<std::mutex> guard(s_lock);
      s_secret = secret;
      s_session = id;
    }
    jclass intents = env->FindClass("android/content/Intent");
    jmethodID build = intents ? env->GetMethodID(intents, "<init>", "(Landroid/content/Context;Ljava/lang/Class;)V") : nullptr;
    jobject intent = build ? env->NewObject(intents, build, app, env->GetObjectClass(app)) : nullptr;
    java.Ask(intent, "setAction", "(Ljava/lang/String;)Landroid/content/Intent;", java.Text(ACTION));
    java.Ask(intent, "putExtra", "(Ljava/lang/String;Ljava/lang/String;)Landroid/content/Intent;", java.Text(SECRET), java.Text(secret.c_str()));
    java.Ask(intent, "addFlags", "(I)Landroid/content/Intent;", static_cast<jint>(0x20000000)); // FLAG_ACTIVITY_SINGLE_TOP
    const jint flags = 0x08000000 | (release >= 31 ? 0x02000000 : 0); // UPDATE_CURRENT; MUTABLE, as Android adds its answer
    jclass pendings = java.Fine() ? env->FindClass("android/app/PendingIntent") : nullptr;
    jmethodID get = pendings ? env->GetStaticMethodID(pendings, "getActivity", "(Landroid/content/Context;ILandroid/content/Intent;I)Landroid/app/PendingIntent;") : nullptr;
    jobject pending = get && intent ? env->CallStaticObjectMethod(pendings, get, app, id, intent, flags) : nullptr;
    jobject sender = java.Ask(pending, "getIntentSender", "()Landroid/content/IntentSender;");
    sent = sender && java.Do(session, "commit", "(Landroid/content/IntentSender;)V", sender);
  }
  if (!sent)
  {
    java.Forget();
    java.Do(installer, "abandonSession", "(I)V", id);
    return "failed";
  }
  return nullptr;
}
} // namespace

namespace REIMAGINED
{
void Install(const std::string& path)
{
  if (s_busy.exchange(true))
    return;
  std::thread([path] {
    JNIEnv* env = xbmc_jnienv();
    const Java java{env};
    const char* answer = "failed";
    if (env->PushLocalFrame(128) == 0)
    {
      answer = Start(java, path);
      java.Forget();
      env->PopLocalFrame(nullptr);
    }
    if (answer)
      Say(answer);
    s_busy = false;
  }).detach();
}

bool InstallStatus(jobject intent)
{
  const Java java{xbmc_jnienv()};
  JNIEnv* env = java.env;
  if (!intent || env->PushLocalFrame(32) != 0)
    return false;
  const bool ours = java.Read(java.Ask(intent, "getAction", "()Ljava/lang/String;")) == ACTION;
  if (ours)
  {
    const std::string secret = java.Read(java.Ask(intent, "getStringExtra", "(Ljava/lang/String;)Ljava/lang/String;", java.Text(SECRET)));
    const jint session = java.Number(intent, "getIntExtra", "(Ljava/lang/String;I)I", java.Text("android.content.pm.extra.SESSION_ID"), static_cast<jint>(-1));
    bool known = false;
    {
      std::lock_guard<std::mutex> guard(s_lock);
      known = !s_secret.empty() && secret == s_secret && session == s_session;
    }
    if (known)
    {
      const jint status = java.Number(intent, "getIntExtra", "(Ljava/lang/String;I)I", java.Text("android.content.pm.extra.STATUS"), static_cast<jint>(1));
      if (status == -1) // STATUS_PENDING_USER_ACTION: Android's own screen
      {
        jobject confirm = java.Ask(intent, "getParcelableExtra", "(Ljava/lang/String;)Landroid/os/Parcelable;", java.Text("android.intent.extra.INTENT"));
        Say(confirm && java.Do(App(), "startActivity", "(Landroid/content/Intent;)V", confirm) ? "asked" : "failed");
      }
      else if (status == 3) // STATUS_FAILURE_ABORTED: the person said no
        Say("cancelled");
      else if (status != 0)
      {
        CLog::Log(LOGWARNING, "Reimagined install: Android answered {}", static_cast<int>(status));
        Say("failed");
      }
    }
    else
      CLog::Log(LOGWARNING, "Reimagined install: an answer we did not ask for was ignored");
  }
  java.Forget();
  env->PopLocalFrame(nullptr);
  return ours;
}
} // namespace REIMAGINED
''',
}
