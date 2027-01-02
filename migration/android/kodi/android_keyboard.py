"""AndroidKeyboard.h and .cpp for our Kodi library, written into its source by patch_source.py: the phone's own keyboard (AND-16)."""
FILES = {
    'AndroidKeyboard.h': r'''// Android's own keyboard for every text Kodi asks for. Added by migration/android/kodi/patch_source.py of Kodi Reimagined.
// SPDX-License-Identifier: GPL-2.0-or-later
#pragma once

#include "guilib/GUIKeyboard.h"

#include <atomic>
#include <mutex>
#include <string>

class CAndroidKeyboard : public CGUIKeyboard
{
public:
  bool ShowAndGetInput(char_callback_t callback,
                       const std::string& initialString,
                       std::string& typedString,
                       const std::string& heading,
                       bool hiddenInput) override;
  void Cancel() override { m_cancelled = true; }
  bool SetTextToKeyboard(const std::string& text, bool closeKeyboard) override;

private:
  std::atomic_bool m_cancelled{false};
  std::mutex m_lock; // for the three below
  bool m_close{false};
  bool m_replace{false};
  std::string m_replacement;
};
''',
    'AndroidKeyboard.cpp': r'''// Android's own keyboard for every text Kodi asks for. Added by migration/android/kodi/patch_source.py of Kodi Reimagined.
// SPDX-License-Identifier: GPL-2.0-or-later
//
// Kodi's on-screen keyboard is made for a TV and a few millimetres high on a phone. This shows an Android dialog with a text field, so the phone's
// keyboard comes up, as the iPhone app does with its own. The app's Java stays the official one, so no Java class of ours can be told of a tap.
// What Android offers without one: a button can send a Message that runs a FutureTask, and a FutureTask remembers that it ran. Everything else is
// asked for, twenty times a second. Android wants all of it on its own thread.
#include "AndroidKeyboard.h"

#include "platform/android/activity/JNIMainActivity.h"
#include "utils/log.h"

#include <chrono>
#include <condition_variable>
#include <functional>
#include <memory>
#include <thread>

#include <androidjni/JNIThreading.h>

using namespace std::chrono_literals;

namespace
{
struct Screen // what lives on Android's thread
{
  jobject dialog{nullptr};
  jobject field{nullptr};
  jobject confirmed{nullptr};
};

struct Answer
{
  bool worked{false};
  bool showing{false};
  bool confirmed{false};
  std::string text;
};

struct Job
{
  std::function<void(JNIEnv*)> work;
  std::mutex lock;
  std::condition_variable ready;
  bool done{false};
};

void Run(void* data)
{
  const std::unique_ptr<std::shared_ptr<Job>> holder(static_cast<std::shared_ptr<Job>*>(data));
  Job& job = **holder;
  JNIEnv* env = xbmc_jnienv();
  if (env->PushLocalFrame(64) == 0)
  {
    job.work(env);
    env->PopLocalFrame(nullptr);
  }
  if (env->ExceptionCheck())
  {
    env->ExceptionDescribe();
    env->ExceptionClear();
  }
  std::lock_guard<std::mutex> guard(job.lock);
  job.done = true;
  job.ready.notify_all();
}

// The work may still run after this gave up waiting, so it must hold everything it uses.
bool OnAndroidsThread(std::function<void(JNIEnv*)> work)
{
  auto job = std::make_shared<Job>();
  job->work = std::move(work);
  jni::CJNIMainActivity::runNativeOnUiThread(Run, new std::shared_ptr<Job>(job));
  std::unique_lock<std::mutex> guard(job->lock);
  return job->ready.wait_for(guard, 5s, [&job] { return job->done; });
}

// Every call does nothing once one has failed; Android's reason is then in its log.
struct Java
{
  JNIEnv* env;

  bool Fine() const { return !env->ExceptionCheck(); }

  template<typename... Values>
  jobject New(const char* type, const char* signature, Values... values)
  {
    jclass found = Fine() ? env->FindClass(type) : nullptr;
    jmethodID made = found ? env->GetMethodID(found, "<init>", signature) : nullptr;
    return made ? env->NewObject(found, made, values...) : nullptr;
  }

  jmethodID Method(jobject on, const char* type, const char* name, const char* signature)
  {
    jclass found = on && Fine() ? env->FindClass(type) : nullptr;
    return found ? env->GetMethodID(found, name, signature) : nullptr;
  }

  template<typename... Values>
  jobject Ask(jobject on, const char* type, const char* name, const char* signature, Values... values)
  {
    jmethodID method = Method(on, type, name, signature);
    return method ? env->CallObjectMethod(on, method, values...) : nullptr;
  }

  template<typename... Values>
  void Do(jobject on, const char* type, const char* name, const char* signature, Values... values)
  {
    if (jmethodID method = Method(on, type, name, signature))
      env->CallVoidMethod(on, method, values...);
  }

  bool Is(jobject on, const char* type, const char* name)
  {
    jmethodID method = Method(on, type, name, "()Z");
    const bool value = method && env->CallBooleanMethod(on, method);
    return Fine() && value;
  }

  template<typename... Values>
  jobject Static(const char* type, const char* name, const char* signature, Values... values)
  {
    jclass found = Fine() ? env->FindClass(type) : nullptr;
    jmethodID method = found ? env->GetStaticMethodID(found, name, signature) : nullptr;
    return method ? env->CallStaticObjectMethod(found, method, values...) : nullptr;
  }

  jint Number(const char* type, const char* name)
  {
    jclass found = Fine() ? env->FindClass(type) : nullptr;
    jfieldID field = found ? env->GetStaticFieldID(found, name, "I") : nullptr;
    return field ? env->GetStaticIntField(found, field) : 0;
  }

  // Through bytes: JNI's own strings are not real UTF-8 (an emoji comes out broken).
  jobject Text(const std::string& text)
  {
    jbyteArray bytes = Fine() ? env->NewByteArray(static_cast<jsize>(text.size())) : nullptr;
    if (!bytes)
      return nullptr;
    env->SetByteArrayRegion(bytes, 0, static_cast<jsize>(text.size()), reinterpret_cast<const jbyte*>(text.data()));
    return New("java/lang/String", "([BLjava/lang/String;)V", bytes, env->NewStringUTF("UTF-8"));
  }

  std::string Read(jobject field)
  {
    jobject content = Ask(Ask(field, "android/widget/TextView", "getText", "()Ljava/lang/CharSequence;"), "java/lang/Object", "toString", "()Ljava/lang/String;");
    auto bytes = static_cast<jbyteArray>(Ask(content, "java/lang/String", "getBytes", "(Ljava/lang/String;)[B", content ? env->NewStringUTF("UTF-8") : nullptr));
    if (!bytes || !Fine())
      return "";
    std::string text(static_cast<size_t>(env->GetArrayLength(bytes)), '\0');
    env->GetByteArrayRegion(bytes, 0, static_cast<jsize>(text.size()), reinterpret_cast<jbyte*>(&text[0]));
    return text;
  }

  void Fill(jobject field, const std::string& text)
  {
    Do(field, "android/widget/TextView", "setText", "(Ljava/lang/CharSequence;)V", Text(text));
    jmethodID length = Method(field, "android/widget/TextView", "length", "()I");
    if (length)
      Do(field, "android/widget/EditText", "setSelection", "(I)V", env->CallIntMethod(field, length));
  }
};

constexpr const char* DIALOG = "android/app/AlertDialog";
constexpr const char* BUILDER = "android/app/AlertDialog$Builder";
constexpr const char* TEXTVIEW = "android/widget/TextView";

void Open(JNIEnv* env, Screen& screen, const std::string& heading, const std::string& text, bool hidden)
{
  Java java{env};
  const jint look = java.Number("android/R$style", "Theme_Material_Dialog_Alert"); // dark, as the app is
  const jni::CJNIMainActivity* app = jni::CJNIMainActivity::GetAppInstance();
  if (!app)
    return;
  const jobject activity = app->CJNIContext::get_raw(); // a dialog needs the app's screen, not just the app
  jobject builder = java.New(BUILDER, "(Landroid/content/Context;I)V", activity, look);
  jobject context = java.Ask(builder, BUILDER, "getContext", "()Landroid/content/Context;");
  jobject field = java.New("android/widget/EditText", "(Landroid/content/Context;)V", context);

  // Several lines: a long link stays readable, and the keyboard's Enter types a line end, which confirms.
  java.Do(field, TEXTVIEW, "setInputType", "(I)V", static_cast<jint>(0x1 | 0x20000 | (hidden ? 0x80000 : 0))); // text, several lines, no suggestions
  java.Do(field, TEXTVIEW, "setMaxLines", "(I)V", static_cast<jint>(4));
  java.Do(field, TEXTVIEW, "setImeOptions", "(I)V", static_cast<jint>(0x10000000 | 0x02000000)); // never the full-screen typing page
  if (hidden)
    java.Do(field, TEXTVIEW, "setTransformationMethod", "(Landroid/text/method/TransformationMethod;)V",
            java.Static("android/text/method/PasswordTransformationMethod", "getInstance", "()Landroid/text/method/PasswordTransformationMethod;"));
  java.Fill(field, text);

  if (!heading.empty())
    java.Ask(builder, BUILDER, "setTitle", "(Ljava/lang/CharSequence;)Landroid/app/AlertDialog$Builder;", java.Text(heading));
  jobject dialog = java.Ask(builder, BUILDER, "create", "()Landroid/app/AlertDialog;");

  jobject metrics = java.Ask(java.Ask(context, "android/content/Context", "getResources", "()Landroid/content/res/Resources;"),
                             "android/content/res/Resources", "getDisplayMetrics", "()Landroid/util/DisplayMetrics;");
  jclass metricsType = metrics && java.Fine() ? env->GetObjectClass(metrics) : nullptr;
  jfieldID density = metricsType ? env->GetFieldID(metricsType, "density", "F") : nullptr;
  const jint edge = static_cast<jint>(20 * (density ? env->GetFloatField(metrics, density) : 2.0f));
  java.Do(dialog, DIALOG, "setView", "(Landroid/view/View;IIII)V", field, edge, edge / 2, edge, jint{0});

  jobject handler = java.New("android/os/Handler", "(Landroid/os/Looper;)V", java.Static("android/os/Looper", "getMainLooper", "()Landroid/os/Looper;"));
  jobject confirmed = java.New("java/util/concurrent/FutureTask", "(Ljava/lang/Runnable;Ljava/lang/Object;)V", java.New("java/lang/Thread", "()V"), jobject{nullptr});
  jobject message = java.Static("android/os/Message", "obtain", "(Landroid/os/Handler;Ljava/lang/Runnable;)Landroid/os/Message;", handler, confirmed);
  const auto button = [&](jint which, const char* word, jobject sends) {
    java.Do(dialog, DIALOG, "setButton", "(ILjava/lang/CharSequence;Landroid/os/Message;)V", which,
            java.Ask(context, "android/content/Context", "getText", "(I)Ljava/lang/CharSequence;", java.Number("android/R$string", word)), sends);
  };
  button(-1, "ok", message);
  button(-2, "cancel", nullptr);
  java.Do(dialog, "android/app/Dialog", "setCanceledOnTouchOutside", "(Z)V", static_cast<jboolean>(JNI_FALSE));
  java.Do(java.Ask(dialog, "android/app/Dialog", "getWindow", "()Landroid/view/Window;"), "android/view/Window", "setSoftInputMode", "(I)V",
          static_cast<jint>(0x5 | 0x10)); // the keyboard comes at once, and the dialog makes room for it
  if (jmethodID focus = java.Method(field, "android/view/View", "requestFocus", "()Z"))
    env->CallBooleanMethod(field, focus);
  java.Do(dialog, "android/app/Dialog", "show", "()V");
  if (!java.Fine() || !dialog || !field || !confirmed)
    return;
  screen.dialog = env->NewGlobalRef(dialog);
  screen.field = env->NewGlobalRef(field);
  screen.confirmed = env->NewGlobalRef(confirmed);
}
} // namespace

bool CAndroidKeyboard::ShowAndGetInput(char_callback_t callback,
                                       const std::string& initialString,
                                       std::string& typedString,
                                       const std::string& heading,
                                       bool hiddenInput)
{
  const auto screen = std::make_shared<Screen>();
  OnAndroidsThread([screen, heading, initialString, hiddenInput](JNIEnv* env) { Open(env, *screen, heading, initialString, hiddenInput); });

  std::string last = initialString;
  bool confirmed = false;
  bool opened = false;
  while (true)
  {
    std::shared_ptr<std::string> replacement;
    bool close;
    {
      std::lock_guard<std::mutex> guard(m_lock);
      if (m_replace)
        replacement = std::make_shared<std::string>(m_replacement);
      m_replace = false;
      close = m_close;
    }
    const auto answer = std::make_shared<Answer>();
    const bool heard = OnAndroidsThread([screen, answer, replacement](JNIEnv* env) {
      if (!screen->dialog)
        return;
      Java java{env};
      if (replacement)
        java.Fill(screen->field, *replacement);
      answer->text = java.Read(screen->field);
      answer->showing = java.Is(screen->dialog, "android/app/Dialog", "isShowing");
      answer->confirmed = java.Is(screen->confirmed, "java/util/concurrent/FutureTask", "isDone");
      answer->worked = java.Fine();
    });
    if (!heard) // Android's thread is busy, or the app is in the background: ask again
    {
      if (m_cancelled)
        break;
      continue;
    }
    if (!answer->worked)
      break;
    if (!opened)
      CLog::Log(LOGINFO, "Phone keyboard: open");
    opened = true;

    std::string text = answer->text;
    // Enter: exactly one line end more than before. A pasted list keeps its own.
    const size_t end = text.size() == last.size() + 1 ? text.find('\n') : std::string::npos;
    bool entered = false;
    for (size_t at = end; at != std::string::npos && !entered; at = text.find('\n', at + 1))
      entered = text.substr(0, at) + text.substr(at + 1) == last;
    if (entered)
      text = last;
    if (text != last)
    {
      last = text;
      resetAutoCloseTimer();
      if (callback)
        callback(this, text);
    }
    confirmed = !m_cancelled && (entered || answer->confirmed || close);
    if (confirmed || m_cancelled || !answer->showing)
      break;
    std::this_thread::sleep_for(50ms);
  }

  OnAndroidsThread([screen](JNIEnv* env) {
    Java java{env};
    if (screen->dialog)
      java.Do(screen->dialog, "android/app/Dialog", "dismiss", "()V");
    if (!java.Fine())
      env->ExceptionClear();
    for (jobject kept : {screen->dialog, screen->field, screen->confirmed})
      if (kept)
        env->DeleteGlobalRef(kept);
    *screen = {};
  });
  CLog::Log(opened ? LOGINFO : LOGERROR, "Phone keyboard: {}", !opened ? "could not open" : confirmed ? "confirmed" : "cancelled");
  if (confirmed)
    typedString = last;
  return confirmed;
}

bool CAndroidKeyboard::SetTextToKeyboard(const std::string& text, bool closeKeyboard)
{
  std::lock_guard<std::mutex> guard(m_lock);
  m_replacement = text;
  m_replace = true;
  if (closeKeyboard)
    m_close = true;
  return true;
}
''',
}
