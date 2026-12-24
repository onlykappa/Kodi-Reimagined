// Android's own keyboard for every text Kodi asks for. Added by migration/android/kodi/patch_source.py of Kodi Reimagined.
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
