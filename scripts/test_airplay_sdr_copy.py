"""The HDR10 film is offered to every AirPlay receiver as an H.264 SDR picture, behind the setting airplay_sdr_copy_for_hdr (default on); the native log says which copy and why;
the video init's boxes and the master text are logged for the next owner log (build 1371: -19601 on an HDR10 film)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import re,subprocess,sys,tempfile,unittest
from pathlib import Path
import shared_files
ROOT=Path(__file__).resolve().parents[1]
NATIVE=ROOT/'migration/airplay-ios'
remux=(NATIVE/'remux/src/kr_remux.c').read_text(encoding='utf-8')
sh=(NATIVE/'build-airplay.sh').read_text(encoding='utf-8')

class Rule(unittest.TestCase):
 def test_every_receiver_gets_the_h264_picture_when_the_film_is_hdr10_and_the_setting_is_on(self):
  self.assertIn('int third = S.compat_ok && (S.sdr_hdr || kr_remux_third_party_receiver(agent));',remux)
  self.assertIn('hdrc.transfer != 18',remux)                          # HDR10 (PQ) only: HLG is left as it is
  self.assertIn('S.sdr_hdr = 1;',remux)
 def test_the_log_says_which_copy_and_why(self):
  for line in ('copy: H.264 SDR because the film is HDR10 (setting on)','copy: HEVC HDR10 as it is (the film is HDR10, setting off)','copy: the picture as it is (the film is not HDR10)'):
   self.assertIn(line,remux)
 def test_the_setting_defaults_on_and_reaches_the_native_side_before_each_send(self):
  settings=(shared_files.BOOT/'resources/settings.xml').read_text(encoding='utf-8')
  self.assertRegex(settings,r'id="airplay_sdr_copy_for_hdr" type="boolean" label="32035"><level>0</level><default>true</default>')
  self.assertIn('static atomic_int sdr_for_hdr_on = 1;',remux)
  self.assertIn('kodi_airplay_sdr_for_hdr',sh);self.assertIn('_kodi_airplay_sdr_for_hdr\\n',sh)
  cast=(shared_files.BOOT/'cast.py').read_text(encoding='utf-8')
  self.assertLess(cast.index("getSettingBool('airplay_sdr_copy_for_hdr')"),cast.index('lib.kodi_airplay_play(source.encode'))
  self.assertIn('msgctxt "#32035"',(shared_files.BOOT/'resources/language/resource.language.en_gb/strings.po').read_text(encoding='utf-8'))
 def test_the_master_text_and_the_init_boxes_are_logged_once_per_send(self):
  self.assertIn('master.m3u8 for %.50s [%zu]: %s',remux);self.assertIn('init: %s video/init.mp4 %d bytes: %s',remux)
  self.assertIn('atomic_store(&S.master_logged, 0); atomic_store(&S.init_logged, 0);',remux)

@unittest.skipUnless(sys.platform!='win32' and subprocess.call(['which','gcc'],stdout=subprocess.DEVNULL)==0,'needs gcc')
class Boxes(unittest.TestCase):
 """kr_boxes.c compiled on the host with sanitizers, against a hand-built init segment (HDR10: hvcC 10-bit, colr nclx 9/16/9, mdcv, clli)."""
 def test_the_box_list_names_the_hdr_fields_and_never_overruns(self):
  src=r'''
#include "kr_boxes.h"
#include <stdio.h>
#include <string.h>
static size_t box(uint8_t *o,const char *t,const uint8_t *b,size_t n){uint32_t s=8+n;o[0]=s>>24;o[1]=s>>16;o[2]=s>>8;o[3]=s;memcpy(o+4,t,4);memcpy(o+8,b,n);return s;}
int main(void){
 uint8_t hvcc[23]={1,2,0x60,0,0,0,0x90,0,0,0,0,0,120,0,0,0xFD,0xFA,0xFA,0xFA};
 uint8_t colr[11]={'n','c','l','x',0,9,0,16,0,9,0};uint8_t clli[4]={0x03,0xE8,0x01,0x90};uint8_t mdcv[24]={0};
 uint8_t entry[300]={0};size_t at=78;
 at+=box(entry+at,"hvcC",hvcc,23);at+=box(entry+at,"colr",colr,11);at+=box(entry+at,"mdcv",mdcv,24);at+=box(entry+at,"clli",clli,4);
 uint8_t e2[400];size_t k=box(e2,"hvc1",entry,at);uint8_t stsd[400]={0,0,0,0,0,0,0,1};memcpy(stsd+8,e2,k);
 uint8_t a[500],b[600],c[700],d[800],e[900],f[1000];size_t n=box(a,"stsd",stsd,8+k);n=box(b,"stbl",a,n);n=box(c,"minf",b,n);n=box(d,"mdia",c,n);n=box(e,"trak",d,n);n=box(f,"moov",e,n);
 char out[600];kr_boxes_describe(f,n,out,sizeof out);puts(out);
 char small[24];int l=kr_boxes_describe(f,n,small,sizeof small);printf("%d %d\n",l,(int)strlen(small));
 printf("%d\n",kr_boxes_describe(f,5,out,sizeof out));
 f[0]=0xff;f[1]=0xff;kr_boxes_describe(f,n,out,sizeof out);
 return 0;}
'''
  with tempfile.TemporaryDirectory() as tmp:
   (Path(tmp)/'t.c').write_text(src)
   exe=str(Path(tmp)/'t')
   subprocess.run(['gcc','-Wall','-Werror','-fsanitize=address,undefined','-I',str(NATIVE/'remux/src'),str(Path(tmp)/'t.c'),str(NATIVE/'remux/src/kr_boxes.c'),'-o',exe],check=True)
   out=subprocess.run([exe],check=True,capture_output=True,text=True).stdout.splitlines()
  self.assertIn('moov[trak[mdia[minf[stbl[stsd[hvc1[',out[0])
  self.assertIn('hvcC(profile 2 tier 0 compat 60000000 level 120 chroma 2 luma_bits 10 chroma_bits 10)',out[0])
  self.assertIn('colr(nclx primaries 9 transfer 16 matrix 9 limited range)',out[0])
  self.assertIn('mdcv(',out[0]);self.assertIn('clli(max_cll 1000 max_fall 400)',out[0])
  length,real=map(int,out[1].split());self.assertEqual(length,real);self.assertLess(length,24)   # a short buffer is cut, never overrun
  self.assertEqual(out[2],'0')

if __name__=='__main__':unittest.main()
