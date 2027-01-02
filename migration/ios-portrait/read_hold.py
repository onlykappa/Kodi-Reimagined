"""Kodi's own player stops reading ahead while the film goes to a TV (Sir's log 13cfa992, 2027-01-01). Applied to Kodi 21.3 after ipad_turn.py, for the iPhone app only.

    python3 read_hold.py <Kodi's source, already patched>

A paused player goes on filling its 96 MB from the same server the TV's film comes from, and a server that gives 5 Mbit/s then has too little for the TV. The built-in
ReimaginedReadHold(seconds) lets the player's cache rest; 0 ends it. It ends by itself after those seconds (60 at most), so a script that is gone cannot hold it for long.

About 8 seconds of film (4 MB at least) are read all the same: a jump, Play and the next film's opening work while the hold is on, only without the long lead.
Nothing is different while nobody has called the built-in. Each piece of text must be there exactly once, or the build stops."""
from pathlib import Path
import sys

CACHE = 'xbmc/filesystem/FileCache.cpp'
BUILTINS = 'xbmc/interfaces/builtins/PlayerBuiltins.cpp'

EDITS = (
    (CACHE, 'using namespace XFILE;\n\nclass CWriteRate\n', '''using namespace XFILE;

// Kodi iOS r47 (read_hold.py): until when the read-ahead rests, in milliseconds of the steady clock; 0 = not at all.
namespace KODI_IOS
{
std::atomic<int64_t> g_readHoldUntil{0};

int64_t ReadHoldClock()
{
  return std::chrono::duration_cast<std::chrono::milliseconds>(
             std::chrono::steady_clock::now().time_since_epoch())
      .count();
}
}

namespace
{
// One line in the log when this cache begins to rest and one when it ends, also when the file is closed meanwhile.
class CReadRest
{
public:
  ~CReadRest() { End("the file was closed"); }

  void Begin(int64_t ahead)
  {
    if (m_resting)
      return;
    m_resting = true;
    m_since = KODI_IOS::ReadHoldClock();
    CLog::Log(LOGINFO, "Kodi iOS read hold: reading ahead rests, {} MB are here",
              ahead / (1024 * 1024));
  }

  bool End(const char* why)
  {
    if (!m_resting)
      return false;
    m_resting = false;
    CLog::Log(LOGINFO, "Kodi iOS read hold: over after {} s, {}",
              (KODI_IOS::ReadHoldClock() - m_since) / 1000, why);
    return true;
  }

private:
  bool m_resting = false;
  int64_t m_since = 0;
};
}

class CWriteRate
'''),
    (CACHE, '#include <algorithm>\n', '#include <algorithm>\n#include <atomic>\n'),
    (CACHE, '#include <cassert>\n', '#include <cassert>\n#include <chrono>\n'),
    (CACHE, '  CWriteRate limiter;\n  CWriteRate average;\n', '  CWriteRate limiter;\n  CWriteRate average;\n  CReadRest rest;\n'),
    (CACHE, '    const int64_t maxWrite = m_pCache->GetMaxWriteSize(m_chunkSize);\n', '''    // Kodi iOS r47: the film goes to a TV, the server is left to it. What is needed to play on at once is read all the same.
    if (KODI_IOS::ReadHoldClock() < KODI_IOS::g_readHoldUntil.load(std::memory_order_relaxed))
    {
      const int64_t ahead = m_pCache->WaitForData(0, 0ms);
      const int64_t enough =
          std::min<int64_t>(std::max<int64_t>(4 * 1024 * 1024, static_cast<int64_t>(m_writeRate) * 8),
                            m_maxForward / 2);
      if (enough > 0 && ahead >= enough)
      {
        rest.Begin(ahead);
        if (m_seekEvent.Wait(100ms) && !m_bStop)
          m_seekEvent.Set(); // a jump: seen at the top of this loop
        continue;
      }
    }
    else if (rest.End("the player reads on"))
    {
      // the rest was no slow server: the speed is counted afresh
      average.Reset(m_writePos);
      limiter.Reset(m_writePos);
    }

    const int64_t maxWrite = m_pCache->GetMaxWriteSize(m_chunkSize);
'''),
    (BUILTINS, '/*! \\brief Set the video saturation (Kodi iOS Picture menu).\n', '''namespace KODI_IOS
{
extern std::atomic<int64_t> g_readHoldUntil; // FileCache.cpp
int64_t ReadHoldClock();
}

/*! \\brief The player's read-ahead rests while the film goes to a TV (Kodi iOS r47).
 *  \\param params The parameters.
 *  \\details params[0] = seconds from now, 60 at most; 0 = it goes on.
 */
static int ReimaginedReadHold(const std::vector<std::string>& params)
{
  const int seconds = std::min(60, std::max(0, std::atoi(params[0].c_str())));
  KODI_IOS::g_readHoldUntil.store(
      seconds > 0 ? KODI_IOS::ReadHoldClock() + static_cast<int64_t>(seconds) * 1000 : 0,
      std::memory_order_relaxed);
  return 0;
}

/*! \\brief Set the video saturation (Kodi iOS Picture menu).
'''),
    (BUILTINS, '#include <atomic>\n#include <cstdlib>\n', '#include <algorithm>\n#include <atomic>\n#include <cstdint>\n#include <cstdlib>\n'),
    (BUILTINS, '           {"subtitleshiftup",     {', '''           {"reimaginedreadhold",  {"Kodi iOS: reading ahead rests for so many seconds (0: it goes on)", 1, ReimaginedReadHold}},
           {"subtitleshiftup",     {'''),
)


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
    print('The read hold: ' + ', '.join(apply(sys.argv[1])))
