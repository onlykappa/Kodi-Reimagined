"""B3 (owner logs 2026-12-28): the native reader gave up on the phone's own cache server after 4 s of silence and asked again. It waits 20 s there now; Drive's two
servers on 127.0.0.1 keep 4 s (ISSUE-335). The C cannot be compiled on this PC: the rule is read from the source and put against the addresses the app really makes."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import re,sys,unittest
from pathlib import Path
import shared_files
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(shared_files.LIB))
import drive_proxy,drive_stream,remote_media
SRC=(ROOT/'migration/airplay-ios/remux/src/kr_source.c').read_text()

def waits(url):
 """stall_seconds() of kr_source.c, with its two numbers and its path mark read from the source."""
 body=SRC[SRC.index('static int stall_seconds(const char *url)'):SRC.index('// FFmpeg calls this while a read blocks.')]
 prefix=re.search(r'strncmp\(url,"([^"]+)",(\d+)\)',body);mark=re.search(r'strncmp\(path,"([^"]+)",(\d+)\)',body)
 assert int(prefix.group(2))==len(prefix.group(1)) and int(mark.group(2))==len(mark.group(1))
 short=int(re.search(r'#define STALL_SECONDS (\d+)',SRC).group(1));long=int(re.search(r'#define RELAY_STALL_SECONDS (\d+)',SRC).group(1))
 if not url.startswith(prefix.group(1)):return short
 parts=url[len(prefix.group(1)):].split('/',2)   # port, secret, the rest
 return long if len(parts)==3 and ('/'+parts[2]).startswith(mark.group(1)) else short

class RelayWait(unittest.TestCase):
 def test_the_cache_server_gets_20_seconds(self):
  source=remote_media.Foreground('https://media.example/some%20film.mkv',open_url=lambda *a:None);self.addCleanup(source.close)
  self.assertEqual(waits(source.media_url),20)
 def test_drive_and_everything_else_keep_4_seconds(self):
  stream=drive_stream.DriveStream(lambda *a:'t');self.addCleanup(stream.close)
  for url in (stream.url('abc'),drive_proxy.url(8001,'1AbCdEfG','film.mkv'),
              'http://127.0.0.1:8001/quiet/coalesced.mp4','https://media.example/a/media/film.mkv','http://192.168.1.2:80/x/media/film.mkv'):
   self.assertEqual(waits(url),4,url.split('/')[-1])
 def test_every_cursor_carries_its_limit(self):
  self.assertIn('s->stall_s=stall_seconds(url);',SRC)
  self.assertIn('s->stall_s=root->stall_s;',SRC)
  self.assertIn('k->stall_s=s->stall_s;',SRC)   # the read-ahead helpers

if __name__=='__main__':unittest.main()
