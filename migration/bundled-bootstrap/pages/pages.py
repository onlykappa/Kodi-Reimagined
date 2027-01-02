"""Round 2 portrait pages (owner-approved mockups, docs/design/fuse-pages-mockups.html) in place of Fuse's landscape
boxes shrunk into the middle of the screen:

- Shared dialogs: DialogConfirm (yes/no, OK and progress share it in Kodi 21) as a card at the foot, DialogTextViewer,
  DialogSettings (same rows as the add-on settings sheet).
- Kodi windows: AddonBrowser, EventLog, SettingsSystemInfo, FileManager.
- Umbrella's "getting ready to play" window (source_progress.xml, filled from umbrella_ready.py).
- Play on TV over video: 1080i/IOSPlayOnTV.xml, driven by cast.py (landscape, Fuse's 1920x1080 canvas and fonts).
- Kodi's busy dialog (DialogBusy) as a centred pill in both folders (busy_dialog).

Every page keeps the control ids Kodi (or Umbrella) drives. portrait.py passes its helpers in `p`;
settings_page.py supplies the shared row/header pieces.
"""
UPDATES='!String.IsEmpty(System.AddonUpdateCount) + !String.IsEqual(System.AddonUpdateCount,0)'
BLUE='FF0A84FF';RED='FFFF453A';GREEN='FF30D158';ORANGE='FFFF9F0A'
ROW=140;TOP=200;ROWT=190

def sp(p):return p.settings_page

def tag_line(p,size=64,radius=16,stroke=3):
 """A rounded outline (nine-sliced with border=radius): the info card's tags (board 08)."""
 return p.png(size,size,lambda x,y:(255,255,255,int(255*max(0,p.coverage(x,y,size,size,radius)-p.coverage(x,y,size,size,radius,stroke)))))

def textures(p):
 half=lambda y0:p.png(208,96,lambda x,y:(255,255,255,int(255*p.coverage(x,y+y0,208,400,96))))   # the upper and lower end of a card (confirm_dialog)
 return {'tag_line.png':tag_line(p),'card_top.png':half(0),'card_foot.png':half(304),'alert.png':p.glass(120,40,(44,44,48,252),(255,255,255,40)),'sheet_l.png':p.glass(120,40,(36,36,40,230),(255,255,255,44))}

# --- shared pieces --------------------------------------------------------------------------------------
def page(p,original,body,default,extra=''):
 return p.window(original,'<controls>'+p.backdrop()+body+'</controls>',default,
                 '<animation effect="fade" start="0" end="100" time="160">WindowOpen</animation>'+extra)

def back_header(p,title,back='Action(Back)',down='50'):
 s=sp(p)
 return s.header(p,[('',back)],[(title,'')]).replace('<ondown>9300</ondown>','<ondown>%s</ondown>'%down)

def row_layout(p,w,focused,icon='$INFO[ListItem.Icon]',label='$INFO[ListItem.Label]',sub='$INFO[ListItem.Label2]',right='',
               tint='FF0F0F10',extra='',height=ROW,selected='',sub_cond='',sub_map=()):
 """iOS row for list items: icon tile, title, grey subtitle, right value, chevron, hairline."""
 x=40+84+34
 xml=(p.image(0,0,w,height,p.MEDIA+'white.png',p.SURFACE2 if focused else p.SURFACE)+
      p.image(x,height-2,w-x,2,p.MEDIA+'white.png',p.SEP)+
      p.surface(40,(height-84)//2,84,84,'tile84.png',tint,24)+
      p.image(48,(height-68)//2,68,68,icon,p.WHITE,'','>keep'))
 if sub:
  # Two lines when there is a subtitle, the title centred alone when it is empty (Kodi leaves Label2 blank often).
  has=sub_cond or '!String.IsEmpty(ListItem.Label2)'
  if sub_map:has='[%s] | [%s]'%(' | '.join('[%s]'%c for c,_ in sub_map),has)
  scroll='<scroll>%s</scroll>'%('true' if focused else 'false')
  xml+=(p.label(x,height//2-58,w-x-260,60,label,'p_body',p.WHITE,'left',scroll+'<visible>%s</visible>'%has)+
        p.label(x,height//2+2,w-x-200,52,sub,'p_foot',p.GREY,'left','<visible>%s</visible>'%has)+
        p.label(x,0,w-x-260,height,label,'p_body',p.WHITE,'left',scroll+'<visible>![%s]</visible>'%has))
  # A fixed line for a given folder (the add-ons front page): drawn over the generic subtitle, which stays hidden for it.
  for cond,text in sub_map:
   xml+=p.label(x,height//2+2,w-x-200,52,text,'p_foot',p.GREY,'left','<visible>%s</visible>'%cond)
 else:
  xml+=p.label(x,0,w-x-260,height,label,'p_body',p.WHITE,'left','<scroll>%s</scroll>'%('true' if focused else 'false'))
 if right:xml+=p.label(w-460,0,380,height,right,'p_foot',p.GREY,'right')
 if selected:xml+=p.image(w-96,(height-52)//2,52,52,p.ICONS+'circle-check.png',BLUE,'<visible>%s</visible>'%selected)
 xml+=p.icon(w-74,(height-34)//2,34,'chevron-right.png',p.DIM,extra)
 return xml

def media_list(p,id,top,bottom=0,layout=None,height=ROW,extra='',left=None,width=None):
 w=width or (p.WIDTH-2*p.SIDE);x=p.SIDE if left is None else left
 layout=layout or (lambda f:row_layout(p,w,f))
 return ('<control type="list" id="%d"><left>%d</left><top>%d</top><width>%d</width><bottom>%d</bottom><orientation>vertical</orientation>'
         '<scrolltime tween="cubic" easing="out">260</scrolltime><onup>9001</onup>%s'
         '<itemlayout height="%d">%s</itemlayout><focusedlayout height="%d">%s</focusedlayout></control>')%(
         id,x,top,w,bottom,extra,height,layout(False),height,layout(True))

def pill_button(p,id,x,y,w,text,actions='',extra='',selected=''):
 """Capsule like the category pills; blue when `selected` (a condition) holds."""
 M=p.MEDIA
 sel=('<control type="image"><left>%d</left><top>%d</top><width>%d</width><height>96</height><texture border="48" colordiffuse="%s">%spill_96.png</texture>'
      '<visible>%s</visible></control>'%(x,y,w,BLUE,M,selected)) if selected else ''
 return (sel+'<control type="button" id="%d"><left>%d</left><top>%d</top><width min="%d" max="600">auto</width><height>96</height><label>%s</label><font>p_foot_b</font>'
         '<textcolor>%s</textcolor><focusedcolor>%s</focusedcolor><align>center</align><aligny>center</aligny><textoffsetx>36</textoffsetx>'
         '<texturefocus border="48" colordiffuse="66636366">%spill_96.png</texturefocus><texturenofocus border="48" colordiffuse="%s">%spill_96.png</texturenofocus>'
         '%s%s</control>')%(id,x,y,w,p.e(text),p.WHITE,p.WHITE,M,'00000000' if selected else p.SURFACE,M,
                             ''.join('<onclick>%s</onclick>'%p.e(a) for a in actions.split('\x00') if a),extra)

# --- the card for yes/no, OK, progress ---------------------------------------------------------------------
def torrent_card(p,x,y):
 """The app's card in place of Elementum's own buffering box (owner-approved mockup docs/design/torrent-peers-mockups.html, 2026-12-07; ISSUE-699). peer_card.py sets Window(home) IOSTorrent.*:
 the film (kicker), title, a VPN chip, up to six rows (a tick, cross, ring or dash with a line and a smaller line under it; dropped versions stay), a thin bar (seg = still waiting, bar = filling)
 with a note on each side or the hint, the Details link (always shown, with a gap above the buttons) and the buttons: Close (hides the card, the try goes on) beside Cancel (the box's own button 10) while waiting, or Try another stream
 (button 11) beside Close (button 10) once every version has failed."""
 M=p.MEDIA;w=920;pad=48;inner=w-2*pad;top=214;rh=112;maxrows=6;ico=40;cnt=190
 P=lambda k:'$INFO[Window(home).Property(IOSTorrent.%s)]'%k
 V=lambda k,v:'String.IsEqual(Window(home).Property(IOSTorrent.%s),%s)'%(k,v)
 live='!String.IsEmpty(Window(home).Property(IOSTorrent.Active))'
 rows=''
 for n in range(1,maxrows+1):
  yy=top+(n-1)*rh;st=lambda v:V('Line.%d.State'%n,v)
  rows+=('<control type="group"><visible>!String.IsEmpty(Window(home).Property(IOSTorrent.Line.%d.Text))</visible>'%n+
   p.image(pad,yy+5,ico,ico,M+'dot.png','2E30D158','<visible>%s</visible>'%st('ok'))+p.icon(pad+9,yy+14,22,'check.png','FF30D158','<visible>%s</visible>'%st('ok'))+
   p.image(pad,yy+5,ico,ico,M+'dot.png','33FF453A','<visible>%s</visible>'%st('er'))+p.image(pad+12,yy+17,16,16,M+'close_cross.png','FFFF453A','<visible>%s</visible>'%st('er'))+
   p.image(pad,yy+5,ico,ico,M+'ring.png','FF0A84FF','<visible>%s</visible><animation effect="rotate" end="-360" center="auto" time="1000" loop="true" reversible="false" condition="true">Conditional</animation>'%st('wait'))+
   p.image(pad,yy+5,ico,ico,M+'dot.png','1FEBEBF5','<visible>%s</visible>'%st('none'))+p.image(pad+12,yy+23,16,4,M+'white.png',p.GREY,'<visible>%s</visible>'%st('none'))+
   p.label(pad+64,yy,inner-64-cnt,50,P('Line.%d.Text'%n),'p_body',p.WHITE,'left','<scroll>false</scroll>')+
   p.label(pad+inner-cnt,yy,cnt,50,P('Line.%d.Count'%n),'p_foot',p.GREY,'right','<scroll>false</scroll>')+
   p.label(pad+64,yy+46,inner-64,70,P('Line.%d.Sub'%n),'p_foot',p.GREY,'left','<aligny>top</aligny><wrapmultiline>true</wrapmultiline>')+'</control>')
 tail=top+maxrows*rh+6   # where the bar starts with six rows; fewer rows slide everything under them up (and shorten the card)
 pct='Window(home).Property(IOSTorrent.Pct)'
 by=tail+16;barw=inner
 bar=(p.image(pad,by,barw,8,M+'dot.png','33FFFFFF',border=4)+
  ''.join(p.image(pad,by,max(8,barw*k//20),8,M+'dot.png','FF0A84FF','<visible>%s + Integer.IsGreaterOrEqual(%s,%d)</visible>'%(V('Bar.Mode','bar'),pct,k*5),border=4) for k in range(1,21))+
  p.image(pad,by,barw//4,8,M+'dot.png','FF0A84FF','<visible>%s</visible><animation effect="slide" start="0" end="%d" time="1600" tween="sine" easing="inout" loop="true" reversible="true" condition="true">Conditional</animation>'%(V('Bar.Mode','seg'),barw-barw//4),border=4))
 notes=(p.label(pad,by+16,inner,40,P('Bar.Left'),'p_cap',p.GREY,'left','<scroll>false</scroll>')+p.label(pad,by+16,inner,40,P('Bar.Right'),'p_cap',p.GREY,'right','<scroll>false</scroll>'))
 hint=p.label(pad,tail,inner,120,P('Hint'),'p_foot',p.GREY,'center','<aligny>top</aligny><wrapmultiline>true</wrapmultiline>')
 dy=tail+130   # Details: always shown, with a clear gap before the buttons
 details=('<control type="button" id="9105"><left>%d</left><top>%d</top><width>%d</width><height>72</height><font>p_body</font><label>Details</label>'
  '<textcolor>%s</textcolor><focusedcolor>%s</focusedcolor><align>center</align><aligny>center</aligny><texturefocus /><texturenofocus />'
  '<onclick>RunScript(service.kodi.ios.bootstrap,peer_details)</onclick></control>')%(pad,dy,inner,p.ACCENT,p.ACCENT)
 btop=dy+72+44;bh=124;gap=24;half=(inner-gap)//2
 def capsule(id,label,color,fill,click,left,width,visible):
  return ('<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><font>p_btn</font><label>%s</label>'
   '<textcolor>%s</textcolor><focusedcolor>%s</focusedcolor><align>center</align><aligny>center</aligny>'
   '<texturefocus border="62" colordiffuse="%s">%spill_124.png</texturefocus><texturenofocus border="62" colordiffuse="%s">%spill_124.png</texturenofocus>'
   '<onclick>%s</onclick><visible>%s</visible></control>')%(id,left,btop,width,bh,label,color,color,fill,M,fill,M,click,visible)
 failed=V('Mode','failed')
 buttons=(capsule(9108,'Close','FFFFFFFF','FF3A3A3C','Dialog.Close(progressdialog,true)',pad,half,'!'+failed)+   # waiting: Close hides the card and the try carries on; Cancel stops it
  capsule(9104,'Cancel',RED,'FF3A3A3C','SendClick(10)',pad+half+gap,half,'!'+failed)+
  capsule(9106,'Try another[CR]stream','FFFFFFFF',BLUE,'SendClick(11)',pad,half,failed)+
  capsule(9107,'Close','FFFFFFFF','FF3A3A3C','SendClick(10)',pad+half+gap,half,failed))
 h=btop+bh+48
 slides=''.join('<animation effect="slide" end="0,-%d" time="0" condition="%s">Conditional</animation>'%((maxrows-n)*rh,V('Rows',n)) for n in range(1,maxrows))
 below='<control type="group"><left>0</left><top>0</top><width>%d</width><height>%d</height>%s'%(w,h,slides)+hint+'<control type="group"><visible>!%s</visible>'%V('Bar.Mode','none')+bar+notes+'</control>'+details+buttons+'</control>'
 bg=''.join(p.image(0,0,w,h-(maxrows-n)*rh,M+'alert.png',p.WHITE,'<visible>%s</visible>'%V('Rows',n),border=40) for n in range(1,maxrows+1))
 chip=''.join(p.image(w//2-150,148,300,46,M+'pill_56.png',fill,'<visible>%s</visible>'%V('Chip.Kind',k),border=23)+p.label(w//2-150,148,300,46,P('Chip'),'p_cap',col,'center','<visible>%s</visible><scroll>false</scroll>'%V('Chip.Kind',k)) for k,fill,col in (('ok','2630D158','FF30D158'),('warn','26FF9F0A','FFFF9F0A')))
 return ('<control type="group"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><visible>%s</visible>'%(x+(800-w)//2,y,w,h,live)+bg+
  p.label(pad,26,inner,44,P('Kicker'),'p_foot',p.GREY,'center','<scroll>false</scroll>')+p.label(pad,72,inner,64,P('Title'),'p_h3',p.WHITE,'center','<scroll>false</scroll>')+chip+rows+below+'</control>')

# The words of a button (or, under a plain Yes, of a heading) that remove or stop something, in the app's six languages. Short ones only count at the start: "Conferma" is not "Ferma".
RED_WORDS=('Delete','Remove','Clear','Reset','Erase','Eliminar','Quitar','Limpiar','Borrar','Restablecer','Supprimer','Retirer','Effacer','Réinitialiser','Löschen','Entfernen','Leeren',
           'Zurücksetzen','Elimina','Rimuovi','Pulisci','Cancella','Ripristina','Apagar','Apagá','Remover','Limpar','Annuler','Abbrechen','löschen','entfernen','abbrechen','borrar','eliminar','effacer','supprimer','retirer','annuler','limpar','remover','apagar')
RED_STARTS=('Stop','Cancel','Parar','Arrêter','Ferma','Annulla')
YES_WORDS=('Yes','Sí','Oui','Ja','Sì','Sim')
CONFIRM_LINES=10   # lines of text the card grows to; a longer text scrolls inside it
CONFIRM_LINE=43    # one line of p_foot
def grown_card(p,w,H,plain,more):
 """The card's background, standing on the lower edge of a part w wide and H high: `plain` units high, and higher by each (height, condition) of `more` that is true. It is a list of slices
 (rounded top, body, rounded foot), so its height always follows what is shown; the slices overlap by 2 units, so no line shows between them."""
 M=p.MEDIA;fill='FF2C2C2E'
 slab=lambda h,cond='':'<control type="image"><width>%d</width><height>%d</height><texture colordiffuse="%s">%swhite.png</texture>%s</control>'%(w,h+2,fill,M,'<visible>%s</visible>'%cond if cond else '')
 cap=lambda name:'<control type="image"><width>%d</width><height>98</height><texture border="96,0,96,0" colordiffuse="%s">%s%s</texture></control>'%(w,fill,M,name)
 return ('<control type="grouplist"><left>0</left><top>0</top><width>%d</width><height>%d</height><orientation>vertical</orientation><align>right</align><itemgap>-2</itemgap>%s</control>'
  %(w,H,cap('card_top.png')+slab(max(plain-192,2))+''.join(slab(h,cond) for h,cond in more)+cap('card_foot.png')))

def confirm_red():
 """The condition under which Yes / OK (11) removes or stops something: its own words, or a plain Yes under such a heading when there is a No to choose."""
 said=lambda i:' | '.join(['String.Contains(Control.GetLabel(%d),%s)'%(i,w) for w in RED_WORDS]+['String.StartsWith(Control.GetLabel(%d),%s)'%(i,w) for w in RED_STARTS])
 yes=' | '.join('String.IsEqual(Control.GetLabel(11),%s)'%w for w in YES_WORDS)
 return 'Control.IsVisible(10) + [%s | [[%s] + [%s]]]'%(said(11),yes,said(1))

def confirm_dialog(p,original):
 """portrait/DialogConfirm.xml (approved board v1.5/mobile-18-popups, 2026-12-29): every yes/no, OK, three-button and progress box of a phone is a card at the foot of the screen, in the
 quality card's own look. Kodi fills heading 1 and text 9 and shows buttons 10 (No/Cancel), 11 (Yes/OK) and 12 (custom); progress dialogs show 10 and the bar 20. The likely choice is
 the white button on top, red when it removes or stops something, then the third one, and No / Cancel last. A tap beside the card does what Back does.
 The card grows with its words: 9111 and 9112 are unseen copies of the heading and the text one line high, so their number of pages is the number of lines. Everything stands on the lowest
 button and is slid up by what is below it. The background is a list of slices with the same conditions, so it is always as high as its contents."""
 M=p.MEDIA;W=p.WIDTH;cx=48;w=W-2*cx;pad=55;iw=w-2*pad;bt=137;step=bt+24;bar=44;head=60;foot=pad;H=1800
 v=lambda i:'Control.IsVisible(%d)'%i
 named='!String.IsEmpty(Control.GetLabel(12))'   # Kodi can leave the third button standing without a name
 lines=lambda i,n:'Integer.IsGreaterOrEqual(Container(%d).NumPages,%d)'%(i,n)
 vis=lambda c:'<visible>%s</visible>'%c
 up=lambda by,cond:'<animation effect="slide" end="0,-%d" time="0" condition="%s">Conditional</animation>'%(by,cond)
 last=H-foot-bt;red=confirm_red()
 # --- buttons: 10 is the lowest, 12 stands on it, 11 on both
 on={10:'',12:up(step,v(10)),11:up(step,v(10))+up(step,v(12))}
 def ghost(id,nav):
  return ('<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label></label>'
          '<textcolor>00000000</textcolor><focusedcolor>00000000</focusedcolor><texturefocus /><texturenofocus />%s%s%s</control>')%(id,pad,last,iw,bt,vis(named) if id==12 else '',nav,on[id])
 def drawn(id,colour,ink,cond):
  return ('<control type="group">%s%s'%(vis(cond),on[id])+p.image(pad,last,iw,bt,M+'qc_btn.png',colour,border=64)+
   p.image(pad,last,iw,bt,M+'qc_btn.png','1A808080',vis('Control.HasFocus(%d)'%id),border=64)+
   # A name too long for the button is set smaller (9113-9115 count its lines like the text's); still too long, it runs along instead of being cut.
   ''.join(p.label(pad+40,last,iw-80,bt,'[B]$INFO[Control.GetLabel(%d)][/B]'%id,font,ink,'center','<scroll>true</scroll>'+vis(cond)) for font,cond in
    (('p_h3','!'+lines(9103+id,2)),('p_foot',lines(9103+id,2))))+'</control>')
 buttons=(drawn(11,'FFFFFFFF','FF000000','%s + ![%s]'%(v(11),red))+drawn(11,'24FF453A',RED,'%s + [%s]'%(v(11),red))+
  drawn(12,p.SURFACE,p.WHITE,v(12))+drawn(10,p.SURFACE,p.WHITE,v(10))+
  ghost(11,'<onup>10</onup><ondown condition="Control.IsVisible(12)">12</ondown><ondown condition="!Control.IsVisible(12)">10</ondown>')+
  ghost(12,'<onup>11</onup><ondown>10</ondown>')+
  ghost(10,'<onup condition="Control.IsVisible(12)">12</onup><onup condition="!Control.IsVisible(12)">11</onup><ondown>11</ondown>'))
 # --- words and the bar: placed as if there were no button, one line of heading and one of text
 below=''.join(up(step,v(i)) for i in (10,11,12))
 floor=H-foot+24-34          # the lowest line's foot
 bar_y=floor-13
 text_y=floor-CONFIRM_LINE
 body_up=below+up(bar,v(20))+''.join(up(CONFIRM_LINE,lines(9112,n)) for n in range(2,CONFIRM_LINES+1))
 head_y=text_y-14-head
 title=('<textcolor>%s</textcolor><align>center</align>'%p.WHITE)
 words=('<control type="group">%s'%below+
   '<control type="progress" id="20"><left>%d</left><top>%d</top><width>%d</width><height>13</height>'
   '<texturebg border="6" colordiffuse="33FFFFFF">%sdot.png</texturebg><lefttexture /><midtexture border="6" colordiffuse="%s">%sdot.png</midtexture><righttexture /></control></control>'%(pad,bar_y,iw,M,BLUE,M)+
  '<control type="group">%s'%body_up+
   '<control type="textbox" id="9"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><font>p_foot</font><textcolor>%s</textcolor>'
   '<align>center</align><autoscroll delay="4000" time="2000" repeat="6000">true</autoscroll><pagecontrol>-</pagecontrol></control>'%(pad,text_y,iw,CONFIRM_LINES*CONFIRM_LINE+8,p.GREY)+
   '<control type="group">%s'%up(head-4,lines(9111,2))+
    '<control type="textbox"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><font>p_h3</font>%s<label>$INFO[Control.GetLabel(1)]</label></control></control></control>'%(pad,head_y,iw,2*head,title))
 unseen=lambda id,font,height,of,wide=iw,bold='%s':('<control type="textbox" id="%d"><left>%d</left><top>0</top><width>%d</width><height>%d</height><font>%s</font><textcolor>00FFFFFF</textcolor><align>center</align>'
   '<label>%s</label></control>'%(id,pad,wide,height,font,bold%('$INFO[Control.GetLabel(%d)]'%of)))
 count=(unseen(9111,'p_h3',80,1)+unseen(9112,'p_foot',62,9)+''.join(unseen(9103+i,'p_h3',80,i,iw-80,'[B]%s[/B]') for i in (10,11,12))+
  '<control type="label" id="1"><left>0</left><top>0</top><width>%d</width><height>10</height><font>p_h3</font><textcolor>00FFFFFF</textcolor></control>'%iw)
 # --- the background
 plain=pad+head+14+CONFIRM_LINE+34-24+foot      # the height without a button, with one line each
 back=grown_card(p,w,H,plain,[(head-4,lines(9111,2))]+[(CONFIRM_LINE,lines(9112,n)) for n in range(2,CONFIRM_LINES+1)]+[(bar,v(20))]+[(step,v(i)) for i in (10,11,12)])
 # The Loop's JetExtractors raise a "Fetching feeds..." progress box for each provider it asks (this same window). It is never drawn: the box and the dim behind it show only when the heading
 # does not start with JetExtractor (owner, 2026-11-30: "completely disable that page from showing but have it work in the background"); the service also closes it (jet_dialog_hider).
 quiet='!String.StartsWith(Control.GetLabel(1),JetExtractor) + String.IsEmpty(Window(home).Property(IOSTorrent.Active))'   # Elementum's buffering box is the app's own card while torrent_card.py is up
 anim=('<animation effect="slide" start="0,%d" end="0,0" time="260" tween="cubic" easing="out">WindowOpen</animation><animation effect="fade" start="0" end="100" time="160">WindowOpen</animation>'
       '<animation effect="slide" start="0,0" end="0,%d" time="180" tween="cubic" easing="in">WindowClose</animation>'
       # Kodi's own install boxes ("Install this add-on?", "Installing The Loop...") while the service installs it for the person (service.install_loop): faded to nothing, still answerable
       # (a control that is not visible takes no click; one that is transparent does). Owner, 2026-12-03: "we cant have the loop install midway thru and have this popup show".
       '<animation effect="fade" start="100" end="0" time="0" condition="!String.IsEmpty(Window(home).Property(KodiIOS.QuietBox))">Conditional</animation>')%(600,600)
 card='<control type="group"><left>%d</left>%s<width>%d</width><height>%d</height><visible>%s</visible>'%(cx,p.at_foot(H,CARD_BOTTOM),w,H,quiet)+anim+back+count+words+buttons+'</control>'
 seen='!String.StartsWith(Control.GetLabel(1),JetExtractor) + String.IsEmpty(Window(home).Property(KodiIOS.QuietBox))'
 dim=p.image(0,0,W,p.HEIGHT,M+'white.png','8C000000',vis(seen))
 # A tap beside the card does what Cancel does, on a waiting box too (the board). Not while the box is not drawn.
 outside=('<control type="button" id="9119"><left>0</left><top>0</top><width>%d</width><height>%d</height><texturefocus /><texturenofocus /><onclick>Action(Back)</onclick>%s</control>'
  %(W,p.HEIGHT,vis(seen+' + String.IsEmpty(Window(home).Property(IOSTorrent.Active))')))
 # The card itself takes the taps on its words: they do nothing.
 inside=('<control type="grouplist"><left>%d</left>%s<width>%d</width><height>%d</height><orientation>vertical</orientation><align>right</align><itemgap>0</itemgap><visible>%s</visible>'%(cx,p.at_foot(H,CARD_BOTTOM),w,H,quiet)+
  ''.join('<control type="button" id="%d"><width>%d</width><height>%d</height><texturefocus /><texturenofocus /><onclick>noop</onclick><onfocus>SetFocus(9101)</onfocus>%s</control>'%(n,w,h,vis(c) if c else '')
   for n,h,c in [(9120,plain,''),(9121,head-4,lines(9111,2)),(9122,bar,v(20)),(9123,step,v(10)),(9124,step,v(11)),(9125,step,v(12))]+[(9130+k,CONFIRM_LINE,lines(9112,k)) for k in range(2,CONFIRM_LINES+1)])+'</control>')
 # Kodi hides 11 in progress dialogs; this 1x1 button takes the first focus and hands it to Yes/OK, else Cancel
 # (focus stayed nowhere before, so a remote could not cancel).
 relay=('<control type="button" id="9101"><left>0</left><top>0</top><width>1</width><height>1</height><texturefocus /><texturenofocus />'
        '<onfocus condition="Control.IsVisible(11)">SetFocus(11)</onfocus><onfocus condition="!Control.IsVisible(11) + Control.IsVisible(10)">SetFocus(10)</onfocus>'
        '<onfocus condition="!Control.IsVisible(11) + !Control.IsVisible(10)">SetFocus(12)</onfocus></control>')
 return p.window(original,'<controls>'+dim+outside+relay+inside+card+torrent_card(p,(W-800)//2,(p.HEIGHT-598)//2-100)+'</controls>','9101')

def text_viewer(p,original):
 """portrait/DialogTextViewer.xml: heading 1, text 5 (changelogs, add-on descriptions, logs)."""
 w=p.WIDTH-2*p.SIDE
 body=(back_header(p,'','Close','5').replace('<label></label></control>','<label></label></control>',1)+
  '<control type="label" id="1"><left>230</left><top>36</top><width>%d</width><height>108</height><font>p_h3</font><textcolor>%s</textcolor>'
  '<align>center</align><aligny>center</aligny><scroll>true</scroll></control>'%(p.WIDTH-460,p.WHITE)+
  p.surface(p.SIDE,TOP,w,p.HEIGHT-TOP-60,'group.png',p.SURFACE,70)+
  '<control type="textbox" id="5"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><font>p_sub</font><textcolor>FFD1D1D6</textcolor>'
  '<pagecontrol>61</pagecontrol><onup>9001</onup></control>'%(p.SIDE+48,TOP+44,w-96,p.HEIGHT-TOP-150)+
  '<control type="scrollbar" id="61"><left>%d</left><top>%d</top><width>10</width><height>%d</height><texturesliderbackground />'
  '<texturesliderbar border="5" colordiffuse="66FFFFFF">%sdot.png</texturesliderbar><orientation>vertical</orientation><showonepage>false</showonepage></control>'%(
   p.WIDTH-p.SIDE-26,TOP+50,p.HEIGHT-TOP-170,p.MEDIA))
 return p.window(original,'<controls>'+p.backdrop()+body+'</controls>','5')

def settings_dialog(p,original):
 """portrait/DialogSettings.xml (Kodi's generic settings dialogs: set content, library, profile...): the same sheet
 as the add-on settings, Cancel 29 and Done 28, custom button 30 hidden like Fuse."""
 # These dialogs mostly have one unnamed section, so no category pills (an empty pill showed otherwise).
 return sp(p).addon_settings_window(p,original,categories=False)

# --- Add-ons ---------------------------------------------------------------------------------------------
ADDON_ROOT='String.IsEqual(Container.FolderPath,addons://) | String.IsEmpty(Container.FolderPath)'
ADDON_UPDATES_PAGE='String.StartsWith(Container.FolderPath,addons://outdated)'
ADDON_SEARCH_PAGE='String.StartsWith(Container.FolderPath,addons://search)'
ADDON_REPOS_PAGE='String.IsEqual(Container.FolderPath,addons://repos/)'
ADDON_RUNNING_PAGE='String.StartsWith(Container.FolderPath,addons://running)'
ADDON_ROOT_SUBS=[('[%s] + String.StartsWith(ListItem.FolderPath,%s)'%(ADDON_ROOT,path),text) for path,text in (
  ('addons://user','Add-ons on this iPhone'),('addons://outdated','$INFO[System.AddonUpdateCount] can update'),
  ('addons://recently_updated','Add-ons that changed lately'),('addons://downloading','Add-ons being installed'),
  ('addons://repos','Browse add-ons'),('addons://install','Add-ons you downloaded yourself'),
  ('addons://search','Find an add-on by name'))]+[('String.StartsWith(ListItem.FolderPath,addons://update_all)','Updates every add-on in one go')]

# --- File browser (Install from zip file, pick a folder) ----------------------------------------------------
BROWSER_NAMES=[('Home folder','Kodi folder','Files you copied in'),
               ('Inbox','Shared with Kodi','Sent with Share or AirDrop')]
def file_browser(p,original):
 """portrait/FileBrowser.xml (owner-approved docs/design/addon-pages-mockups.html frame 5): Kodi's file and folder
 browser, used by Install from zip file, as a normal page. Kodi writes the heading into label 411 and the path into 412,
 fills list 450 and shows or hides buttons 413 (select), 414 (cancel), 415 (new folder) and the switch 416; those stay
 Kodi's ids. "Home folder" is the app's Documents folder (On My iPhone > Kodi in the Files app), so it is named that way."""
 w=p.WIDTH-2*p.SIDE;x=40+84+34
 def item(f):
  names=''.join(p.label(x,ROW//2-58,w-x-200,60,t,'p_body',p.WHITE,'left','<visible>String.IsEqual(ListItem.Label,%s)</visible>'%k)+
                p.label(x,ROW//2+2,w-x-200,52,sub,'p_foot',p.GREY,'left','<visible>String.IsEqual(ListItem.Label,%s)</visible>'%k)
                for k,t,sub in BROWSER_NAMES)
  mapped=' + '.join('![String.IsEqual(ListItem.Label,%s)]'%k for k,_,_ in BROWSER_NAMES)
  scroll='<scroll>%s</scroll>'%('true' if f else 'false')
  return (p.image(0,0,w,ROW,p.MEDIA+'white.png',p.SURFACE2 if f else p.SURFACE)+p.image(x,ROW-2,w-x,2,p.MEDIA+'white.png',p.SEP)+
          p.surface(40,(ROW-84)//2,84,84,'tile84.png','FF0F0F10',24)+p.image(48,(ROW-68)//2,68,68,'$INFO[ListItem.Icon]',p.WHITE,'','>keep')+
          names+p.label(x,0,w-x-200,ROW,'$INFO[ListItem.Label]','p_body',p.WHITE,'left','<visible>%s</visible>'%mapped+scroll)+
          p.icon(w-74,(ROW-34)//2,34,'chevron-right.png',p.DIM,'<visible>ListItem.IsFolder</visible>'))
 hidden=''.join('<control type="button" id="%d"><width>1</width><height>1</height><label></label><texturefocus /><texturenofocus /></control>'%i for i in (413,414,415))
 bar_y=p.HEIGHT-420
 pills=('<control type="group"><left>%d</left><top>%d</top><width>%d</width><height>128</height><visible>Control.IsVisible(413) + Control.IsEnabled(413)</visible>'%(p.SIDE,bar_y,w)+
        p.pill_button(9413,0,0,w,128,'$LOCALIZE[31032]',[('','SendClick(413)')],'primary')+'</control>'+
        '<control type="group"><left>%d</left><top>%d</top><width>%d</width><height>128</height><visible>Control.IsVisible(415) + Control.IsEnabled(415) + !Control.IsVisible(413)</visible>'%(p.SIDE,bar_y,w)+
        p.pill_button(9415,0,0,w,128,'$LOCALIZE[119]',[('','SendClick(415)')],'glass')+'</control>')
 switch=('<control type="radiobutton" id="416"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label>$LOCALIZE[31121]</label>'
         '<font>p_body</font><textcolor>%s</textcolor><focusedcolor>%s</focusedcolor><align>left</align><aligny>center</aligny><textoffsetx>40</textoffsetx>'
         '<radioposx>%d</radioposx><radioposy>%d</radioposy><radiowidth>130</radiowidth><radioheight>58</radioheight>'
         '<texturefocus border="26" colordiffuse="1FFFFFFF">%sround_s.png</texturefocus><texturenofocus />'
         '<textureradioonfocus>%stoggle_on.png</textureradioonfocus><textureradioonnofocus>%stoggle_on.png</textureradioonnofocus>'
         '<textureradioofffocus>%stoggle_off.png</textureradioofffocus><textureradiooffnofocus>%stoggle_off.png</textureradiooffnofocus>'
         '<visible>false</visible></control>')%(
         p.SIDE,bar_y-150,w,ROW,p.WHITE,p.WHITE,w-40-130,(ROW-58)//2,p.MEDIA,p.MEDIA,p.MEDIA,p.MEDIA,p.MEDIA)
 heading=('<control type="label" id="411"><left>260</left><top>36</top><width>%d</width><height>108</height><font>p_h3</font><textcolor>%s</textcolor>'
          '<align>center</align><aligny>center</aligny><scroll>false</scroll></control>')%(p.WIDTH-520,p.WHITE)
 path=('<control type="label" id="412"><left>%d</left><top>%d</top><width>%d</width><height>52</height><font>p_cap</font><textcolor>%s</textcolor>'
       '<align>left</align><aligny>center</aligny><scroll>false</scroll></control>')%(p.SIDE+20,TOP-10,w-40,p.GREY)
 body=(media_list(p,450,TOP+60,440,item)+hidden+pills+switch+p.image(0,0,p.WIDTH,TOP+50,p.MEDIA+'white.png',p.BG)+
       back_header(p,'','SendClick(414)','450')+heading+path)
 return page(p,original,body,'450')

# --- Event log -------------------------------------------------------------------------------------------
def event_log(p,original):
 """portrait/EventLog.xml: Kodi's buttons 21 (level), 22 (that level only), 4 (order) and 20 (clear) become pills
 over list 50; each event is a row with its level badge, description and time."""
 w=p.WIDTH-2*p.SIDE
 def item(f):
  h=170;x=40+84+34
  return (p.image(0,0,w,h,p.MEDIA+'white.png',p.SURFACE2 if f else p.SURFACE)+p.image(x,h-2,w-x,2,p.MEDIA+'white.png',p.SEP)+
          p.surface(40,(h-84)//2,84,84,'tile84.png','FF0F0F10',24)+p.image(52,(h-60)//2,60,60,'$INFO[ListItem.Icon]',p.WHITE,'','>keep')+
          p.label(x,22,w-x-230,60,'$INFO[ListItem.Label]','p_body',p.WHITE,'left','<scroll>%s</scroll>'%('true' if f else 'false'))+
          p.label(x,86,w-x-40,56,'$INFO[ListItem.Label2]','p_foot',p.GREY))
 rh=112;M=p.MEDIA;card_top=TOP+20
 # Owner-approved docs/design/addon-pages-mockups.html frame 7: the four pills (one clipped at the edge) become a card of
 # three rows over the list (Kodi's buttons 21, 22 and 4 keep their ids and labels) and a red Clear in the header (20).
 def rb(id,y,loc,kind='button',extra=''):
  return ('<control type="%s" id="%d"><left>0</left><top>%d</top><width>%d</width><height>%d</height><label>$LOCALIZE[%s]</label>'
          '<altlabel>$LOCALIZE[%s]</altlabel><font>p_body</font><textcolor>%s</textcolor><focusedcolor>%s</focusedcolor><align>left</align>'
          '<aligny>center</aligny><textoffsetx>40</textoffsetx><texturefocus border="26" colordiffuse="33FFFFFF">%sround_s.png</texturefocus>'
          '<texturenofocus />%s</control>')%(kind,id,y,w,rh,loc[0],loc[1],p.WHITE,p.WHITE,M,extra)
 hair=lambda y:p.image(40,y,w-40,2,M+'white.png',p.SEP)
 card=('<control type="group"><left>%d</left><top>%d</top>'%(p.SIDE,card_top)+p.surface(0,0,w,3*rh,'round_s.png',p.SURFACE,26)+hair(rh)+hair(2*rh)+
       '<control type="group" id="9010">'+
       rb(21,0,('14119','14119'),extra='<ondown>22</ondown><onup>9001</onup>')+
       rb(22,rh,('14121','14121'),'togglebutton','<onup>21</onup><ondown>4</ondown>'+
          '<alttexturefocus border="26" colordiffuse="33FFFFFF">%sround_s.png</alttexturefocus><alttexturenofocus />'%M)+
       rb(4,2*rh,('584','585'),'togglebutton','<onup>22</onup><ondown>50</ondown>'+
          '<alttexturefocus border="26" colordiffuse="33FFFFFF">%sround_s.png</alttexturefocus><alttexturenofocus />'%M)+
       '</control>'+
       '</control>')
 clear=('<control type="button" id="20"><left>%d</left><top>36</top><width>240</width><height>108</height><label>$LOCALIZE[192]</label><font>p_btn</font>'
        '<textcolor>%s</textcolor><focusedcolor>66FF453A</focusedcolor><align>right</align><aligny>center</aligny><texturefocus /><texturenofocus />'
        '<onleft>9001</onleft><ondown>21</ondown></control>')%(p.WIDTH-p.SIDE-240,RED)
 list_top=card_top+3*rh+40
 body=(media_list(p,50,list_top,40,item,170)+p.image(0,0,p.WIDTH,TOP-10,p.MEDIA+'white.png',p.BG)+back_header(p,'Event Log','Action(Back)','21')+card+clear+
       '<control type="group"><top>%d</top><visible>Integer.IsEqual(Container(50).NumItems,0)</visible>'%(TOP+400)+
       p.label(p.SIDE,0,w,80,'No events','p_h3',p.GREY,'center')+'</control>')
 return page(p,original,body,'50')

# --- System information ----------------------------------------------------------------------------------
INFO_TABS=[(95,'$LOCALIZE[20037]'),(94,'$LOCALIZE[154]'),(96,'$LOCALIZE[705]'),(97,'$LOCALIZE[157]'),(98,'$LOCALIZE[13281]'),
           (99,'$LOCALIZE[31000]'),(100,'$LOCALIZE[12389]')]
def system_info(p,original):
 """portrait/SettingsSystemInfo.xml. Kodi switches the section when a button 94-100 gets focus and fills labels
 2-11 (and the privacy policy textbox 30); 52/53 carry the build. Live meters on top, like the mockup."""
 w=p.WIDTH-2*p.SIDE;M=p.MEDIA
 # 9003, not Fuse's 3: Kodi writes its third info line into control 3, which Fuse also gave its tab list.
 tabs=('<control type="grouplist" id="9003"><left>%d</left><top>%d</top><width>%d</width><height>96</height><orientation>horizontal</orientation>'
       '<itemgap>16</itemgap><ondown>9001</ondown>'%(p.SIDE,TOP,w))
 for i,(id,label) in enumerate(INFO_TABS):
  tabs+=('<control type="button" id="%d"><width min="%d" max="600">auto</width><height>96</height><label>%s</label><font>p_foot_b</font><textcolor>%s</textcolor>'
         '<focusedcolor>%s</focusedcolor><align>center</align><aligny>center</aligny><textoffsetx>30</textoffsetx>'
         '<texturefocus border="48" colordiffuse="%s">%spill_96.png</texturefocus><texturenofocus border="48" colordiffuse="%s">%spill_96.png</texturenofocus>'
         '<onup>9001</onup></control>')%(id,200,label,p.GREY,p.WHITE,BLUE,M,p.SURFACE,M)
 tabs+='</control>'
 tile=lambda x,y,title,value,info,color:(p.label(x+34,y+22,400,44,title,'p_foot',p.GREY)+p.label(x+34,y+66,400,70,value,'p_h2')+
  '<control type="progress"><left>%d</left><top>%d</top><width>%d</width><height>18</height><info>%s</info>'
  '<texturebg border="9" colordiffuse="FF3A3A3C">%sdot.png</texturebg><lefttexture /><midtexture border="9" colordiffuse="%s">%sdot.png</midtexture><righttexture /></control>'%(
   x+34,y+150,w//2-80,info,M,color,M))
 th=210
 meters=('<control type="group"><left>%d</left><top>%d</top><visible>!Control.IsVisible(30)</visible>'%(p.SIDE,TOP+130)+
  p.surface(0,0,w,th*2,'group.png',p.SURFACE,70)+p.image(w//2,20,2,th*2-40,M+'white.png',p.SEP)+p.image(30,th,w-60,2,M+'white.png',p.SEP)+
  tile(0,0,'Memory','$INFO[System.Memory(used.percent)]','System.Memory(used)','FFBF5AF2')+
  tile(w//2,0,'CPU','','System.CPUUsage',ORANGE)+
  p.label(34,th+22,400,44,'Free space','p_foot',p.GREY)+p.label(34,th+66,w//2-60,70,'$INFO[System.FreeSpace]','p_h3')+
  p.label(w//2+34,th+22,400,44,'Screen','p_foot',p.GREY)+p.label(w//2+34,th+66,w//2-60,70,'$INFO[System.ScreenWidth]×$INFO[System.ScreenHeight]','p_h3')+
  '</control>')
 rows_top=TOP+130+th*2+60
 rows=''.join(('<control type="label" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><font>p_sub</font>'
               '<textcolor>%s</textcolor><aligny>center</aligny></control>')%(i,p.SIDE+44,rows_top+(i-2)*104,w-88,104,p.WHITE)
              +p.image(p.SIDE+44,rows_top+(i-1)*104-1,w-44,2,M+'white.png',p.SEP,'<visible>!String.IsEmpty(Control.GetLabel(%d))</visible>'%(i+1))
              for i in range(2,12))
 card=('<control type="group"><visible>!Control.IsVisible(30)</visible>'+
  p.surface(p.SIDE,rows_top-20,w,10*104+40,'group.png',p.SURFACE,70)+rows+'</control>')
 policy=('<control type="textbox" id="30"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><font>p_foot</font>'
         '<textcolor>FFD1D1D6</textcolor><pagecontrol>61</pagecontrol></control>')%(p.SIDE+20,TOP+140,w-40,p.HEIGHT-TOP-260)
 build=(p.label(p.SIDE,p.HEIGHT-110,w,50,'Kodi $INFO[System.BuildVersionShort]  ·  $INFO[System.BuildDate]','p_cap',p.DIM,'center')+
        '<control type="label" id="52"><width>1</width><height>1</height><visible>false</visible></control>'
        '<control type="label" id="53"><width>1</width><height>1</height><visible>false</visible></control>'
        '<control type="label" id="40"><width>1</width><height>1</height><visible>false</visible></control>')
 body=meters+card+policy+build+back_header(p,'Information','Action(Back)','9003')+tabs
 # Fuse's kept onload focuses its old tab list (3); focus Summary after it, or Kodi shows no section at all.
 return page(p,original,body,'95','<onload>SetFocus(95)</onload>')

# --- File manager ----------------------------------------------------------------------------------------
def file_manager(p,original):
 """portrait/FileManager.xml. Kodi's file manager copies and moves between its two lists (20 and 21), so both stay:
 stacked, each with its folder (101/102) and item count (12/13). Long-press or the context menu acts on items."""
 w=p.WIDTH-2*p.SIDE;half=(p.HEIGHT-TOP-60)//2
 def pane(id,label_id,count_id,top,title):
  def item(f):
   return row_layout(p,w,f,'$INFO[ListItem.Icon]','$INFO[ListItem.Label]','$INFO[ListItem.Label2]',
                     selected='ListItem.IsSelected',height=130)
  other=21 if id==20 else 20
  return (p.label(p.SIDE+44,top,w-300,70,title,'p_h3',p.GREY)+
          '<control type="label" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>50</height><font>p_cap</font><textcolor>%s</textcolor>'
          '<scroll>true</scroll></control>'%(label_id,p.SIDE+44,top+66,w-88,p.DIM)+
          '<control type="label" id="%d"><left>%d</left><top>%d</top><width>260</width><height>70</height><font>p_foot</font><textcolor>%s</textcolor>'
          '<align>right</align><aligny>center</aligny></control>'%(count_id,p.WIDTH-p.SIDE-300,top,p.GREY)+
          media_list(p,id,top+130,p.HEIGHT-(top+half-20),item,130,
                     '<ondown>%d</ondown>'%other if id==20 else '<onup>20</onup>').replace('<onup>9001</onup><onup>20</onup>','<onup>20</onup>'))
 body=(pane(20,101,12,TOP,'Files')+pane(21,102,13,TOP+half,'Copy & Move To')+
       p.image(0,0,p.WIDTH,TOP-10,p.MEDIA+'white.png',p.BG)+back_header(p,'File Manager','Action(Back)','20'))
 return page(p,original,body,'20')

# --- Umbrella: getting ready to play ---------------------------------------------------------------------
def umbrella_ready(p):
 """portrait/source_progress.xml (Umbrella looks in the current skin folder first). Same ids and properties as
 Umbrella's own window: textbox 2001 (its text, hidden here), Window.Property(umbrella.*), percent."""
 R=lambda k:'$INFO[Window(home).Property(IOSReady.%s)]'%k
 ready='String.IsEqual(Window(home).Property(IOSReady.Ready),true)'
 STAGED='!String.IsEmpty(Window(home).Property(IOSReady.Line))';UNSTAGED='String.IsEmpty(Window(home).Property(IOSReady.Line))'
 STAGED_SLIDE='[%s + String.IsEmpty(Window(home).Property(IOSReady.Fill))]'%STAGED
 NO_SLIDE='[%s | !String.IsEmpty(Window(home).Property(IOSReady.Fill))]'%UNSTAGED
 hidden='String.IsEqual(Window.Property(umbrella.isHidden),true) | String.IsEqual(Window.Property(umbrella.icononly),true)'
 W=p.WIDTH;w=W-2*p.SIDE;M=p.MEDIA
 card_h=520;card_y=p.HEIGHT-card_h-250
 # Opaque black page (it is a dialog over whatever was open), fanart on the top part fading into it.
 art_h=card_y-60
 art=(p.backdrop()+
      ('<control type="image"><left>0</left><top>0</top><width>%d</width><height>%d</height><aspectratio>scale</aspectratio>'
       '<texture background="true" colordiffuse="CCFFFFFF">$INFO[Window.Property(umbrella.fanart)]</texture></control>')%(W,art_h)+
      p.image(0,0,W,art_h,M+'hero_fade.png'));top_fade=p.image(0,0,W,260,M+'fade_down.png')
 logo=('<control type="image"><left>%d</left><top>%d</top><width>%d</width><height>260</height><aspectratio align="left" aligny="bottom">keep</aspectratio>'
       '<texture background="true">$INFO[Window.Property(umbrella.clearlogo)]</texture></control>')%(p.SIDE,card_y-700,w-200)
 # Board 10: a long title wraps to two lines (bottom-aligned above the show line and the plot), never "...".
 title=p.label(p.SIDE,card_y-680,w,200,'$INFO[Window.Property(umbrella.title)]','p_title',p.WHITE,'left',
               '<aligny>bottom</aligny><wrapmultiline>true</wrapmultiline><visible>String.IsEmpty(Window.Property(umbrella.clearlogo))</visible>')
 plot=('<control type="textbox"><left>%d</left><top>%d</top><width>%d</width><height>200</height><font>p_foot</font><textcolor>%s</textcolor>'
       '<label>$INFO[Window.Property(umbrella.plot)]</label></control>')%(p.SIDE,card_y-400,w,p.GREY)
 tv=p.label(p.SIDE,card_y-460,w,56,'$INFO[Window.Property(umbrella.tvtitle)]','p_foot_b','FFFF6B6B')
 # Owner, 2026-11-21 (chosen from the mockups of the same day): no card. The source in small capitals, a large stage headline, one thin bar, the
 # numbers under it, and Cancel as a blue text button. Same properties as before (umbrella_ready.stage adds Head and Sub: "Opening the video" / "0 of 12 MB").
 X0,BW=100,w-200;BY=250
 has=lambda k:'!String.IsEmpty(Window(home).Property(IOSReady.%s))'%k
 caps=lambda text,cond:p.label(0,40,w,50,text,'p_cap',p.GREY,'center','<visible>%s</visible>'%cond)
 head=lambda text,cond:p.label(0,100,w,100,text,'p_h2',p.WHITE,'center','<scroll>false</scroll><visible>%s</visible>'%cond)
 grey=lambda value,extra='':('<control type="label"><width>auto</width><height>60</height><font>p_foot</font><textcolor>%s</textcolor><aligny>center</aligny>'
                              '<scroll>false</scroll>%s<label>%s</label></control>')%(p.GREY,extra,value)
 numbers=('<control type="grouplist"><left>0</left><top>%d</top><width>%d</width><height>60</height><orientation>horizontal</orientation><align>center</align>'
          '<itemgap>12</itemgap><usecontrolcoords>true</usecontrolcoords><visible>%s + %s</visible>%s%s%s</control>')%(
          BY+40,w,ready,STAGED,grey(R('Sub'),'<visible>%s</visible>'%has('Sub')),
          grey('\u00b7','<visible>%s + %s</visible>'%(has('Sub'),has('Size'))),
          grey('$INFO[Window(home).Property(IOSReady.Size),, file]','<visible>%s</visible>'%has('Size')))
 card=('<control type="group"><left>%d</left><top>%d</top><width>%d</width><height>%d</height>'%(p.SIDE,card_y,w,card_h)+
  caps('[UPPERCASE]$INFO[Window(home).Property(IOSReady.Provider)][/UPPERCASE][UPPERCASE]$INFO[Window(home).Property(IOSReady.Via), \u00b7 ,][/UPPERCASE]',ready)+
  head('$INFO[Window(home).Property(IOSReady.Head)]','%s + %s'%(ready,STAGED))+
  head('Getting ready to play','%s + %s'%(ready,UNSTAGED))+
  # Before a source is known (board 10): where it looks, then Umbrella's own words under the bar.
  caps('UMBRELLA \u00b7 YOUR ACCOUNTS','!%s'%ready)+head('Looking for a source','!%s'%ready)+
  '<control type="textbox"><left>60</left><top>%d</top><width>%d</width><height>170</height><font>p_foot</font><textcolor>%s</textcolor><aligny>top</aligny>'
  '<align>center</align><label>%s</label><visible>!%s</visible></control>'%(BY+110,w-120,'FFD1D1D6',R('Text'),ready)+
  # Kodi's progress control cannot read a window property, so the bar is 50 segments (2 % each: owner, 2026-11-21, a smooth fill) shown by Umbrella's percent.
  # DEC-036: one thin bar (11 units). It follows Umbrella's percent once a source is known, and slides while Umbrella is still looking.
  # ISSUE-280 (board S1): once the source is known the stage's real numbers fill it (IOSReady.Fill) or it slides while nothing is measurable.
  p.image(X0,BY,BW,11,M+'dot.png','33FFFFFF',border=6,extra='<visible>%s + %s</visible>'%(ready,NO_SLIDE))+
  ''.join(p.image(X0,BY,max(11,BW*k//50),11,M+'dot.png',BLUE,
                  '<visible>%s + [[%s + Integer.IsGreaterOrEqual(Window.Property(percent),%d)] | Integer.IsGreaterOrEqual(Window(home).Property(IOSReady.Fill),%d)]</visible>'%(
                   ready,UNSTAGED,k*2,k*2),border=6) for k in range(1,51))+
  slide_bar(M,X0,BY,BW,extra='<visible>!%s | %s</visible>'%(ready,STAGED_SLIDE))+
  p.label(0,BY+40,w,60,'$INFO[Window.Property(percent)]%','p_foot',p.GREY,'center','<visible>%s + %s</visible>'%(ready,UNSTAGED))+
  numbers+
  p.label(0,BY+100,w,50,R('Elapsed'),'p_foot',p.GREY,'center','<scroll>false</scroll><visible>%s</visible>'%has('Elapsed'))+   # how long the open has taken, under the size (owner, 2026-11-21)
  '<control type="textbox"><left>60</left><top>%d</top><width>%d</width><height>90</height><font>p_cap</font><textcolor>%s</textcolor><align>center</align>'
  '<label>$INFO[Window(home).Property(IOSReady.Slow)]</label><visible>%s</visible></control>'%(BY+160,w-120,p.GREY,STAGED)+'</control>')
 cancel=('<control type="button" id="9001"><left>%d</left><top>%d</top><width>%d</width><height>140</height><label>Cancel</label>'
         '<font>p_btn</font><textcolor>%s</textcolor><focusedcolor>%s</focusedcolor><align>center</align><aligny>center</aligny>'
         '<texturefocus border="70" colordiffuse="14FFFFFF">%sglass_150.png</texturefocus><texturenofocus />'
         '<onclick>Action(Back)</onclick></control>')%((W-460)//2,p.HEIGHT-200,460,p.ACCENT,p.ACCENT,M)
 # Umbrella's "icon only" setting: just a small spinner in the corner, as Umbrella draws it.
 small=('<control type="group"><visible>String.IsEqual(Window.Property(umbrella.icononly),true) + !String.IsEqual(Window.Property(umbrella.isHidden),true)</visible>'+
        slide_bar(M,W-p.SIDE-240,90,240)+'</control>')
 hidden_text='<control type="textbox" id="2001"><left>-4000</left><top>0</top><width>800</width><height>800</height><font>p_cap</font></control>'
 full='<control type="group"><visible>![%s]</visible>%s</control>'%(hidden,art+top_fade+logo+title+tv+plot+card+cancel if p.ON_PC else p.backdrop()+p.bottom_anchored(art+logo+title+tv+plot+card+cancel)+top_fade)
 return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- %s -->\n<window><defaultcontrol always="true">9001</defaultcontrol>'
         '<animation effect="fade" start="0" end="100" time="250">WindowOpen</animation><controls>%s%s%s</controls></window>\n')%(
         p.MARKER,full,small,hidden_text)

def image_bg(p,texture):
 return ('<control type="image"><left>0</left><top>0</top><width>%d</width><height>%d</height><aspectratio>scale</aspectratio>'
         '<texture background="true" colordiffuse="B3FFFFFF">%s</texture></control>')%(p.WIDTH,p.HEIGHT,texture)

# --- Play on TV (landscape, over video) -------------------------------------------------------------------
def _addon_info():
 """addon_info_page.py beside this file (loaded by path like airplay_flow)."""
 import importlib.util,os
 spec=importlib.util.spec_from_file_location('addon_info_page',os.path.join(os.path.dirname(os.path.abspath(__file__)),'addon_info_page.py'))
 module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);return module

def _airplay_flow():
 """airplay_flow.py beside this file (pages.py is also loaded by path, without resources/lib on sys.path)."""
 import importlib.util,os
 spec=importlib.util.spec_from_file_location('airplay_flow',os.path.join(os.path.dirname(os.path.abspath(__file__)),'airplay_flow.py'))
 module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);return module

def close_button_1080(id,x,y,extra='',size=100,disc=None,circle=True):
 """close_button (portrait.py) for the landscape sheets (Play on TV, AirPlay check, the Info card), on Fuse's 1920x1080 canvas. circle=False: just the cross, no grey disc behind it
 (owner, 2026-11-24, on the Info card: "remove the grey circle around the X, it can just be the X"); the cross is a little larger then and the touch area is the same."""
 disc=disc or int(size*104/118);g=int(disc/2) if circle else int(disc*0.6);d=(size-disc)//2;o=(size-g)//2
 img=lambda x,y,s,tex,col,more='':('<control type="image"><left>%d</left><top>%d</top><width>%d</width><height>%d</height>'
                                   '<texture colordiffuse="%s">%s%s</texture>%s</control>'%(x,y,s,s,col,'special://skin/extras/portrait/',tex,more))
 return ('<control type="group"><left>%d</left><top>%d</top><width>%d</width><height>%d</height>'%(x,y,size,size)+
  (img(d,d,disc,'close_disc.png','2EFFFFFF')+img(d,d,disc,'close_disc.png','24FFFFFF','<visible>Control.HasFocus(%d)</visible>'%id) if circle else '')+
  img(o,o,g,'close_cross.png','FFFFFFFF')+
  '<control type="button" id="%d"><width>%d</width><height>%d</height><label></label><texturefocus /><texturenofocus />%s</control>'%(id,size,size,extra)+
  '</control>')

TV_ROWS=6
def play_on_tv():
 """1080i/IOSPlayOnTV.xml for cast.py, on Fuse's landscape 1920x1080 canvas with Fuse's fonts: an AirPlay-style
 sheet (owner-approved round 2, docs/design/play-on-tv-sheet-mockups.html): This iPhone, then AirPlay with a blue tile and a
 chevron. Rows 9601+ are filled through properties tv.<n>.name / .kind / .icon / .on / .accent; 9500 closes. No search for other TVs
 (no spinner) and no "Last time" button (owner, 2026-12-06). The sheet is as tall as its rows and centred with <centerleft>
 (the phone's landscape layout is wider than 1920): cast.py sets `count` (rows shown) and one of the backgrounds matches."""
 MEDIA='special://skin/extras/portrait/';ICONS='special://skin/extras/icons/'
 P=lambda k:'$INFO[Window().Property(%s)]'%k
 has=lambda k:'!String.IsEmpty(Window().Property(%s))'%k
 w=760;row=132;head=170;foot=124
 def img(x,y,w,h,tex,color='FFFFFFFF',extra='',border=''):
  return ('<control type="image"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><texture%s colordiffuse="%s">%s</texture>%s</control>'
          %(x,y,w,h,' border="%s"'%border if border else '',color,tex,extra))
 def lab(x,y,w,h,text,font,color='FFFFFFFF',align='left',extra=''):
  return ('<control type="label"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><font>%s</font><textcolor>%s</textcolor>'
          '<align>%s</align><aligny>center</aligny><label>%s</label>%s</control>'%(x,y,w,h,font,color,align,text,extra))
 count='Window().Property(count)'
 backs=''.join(img(0,0,w,head+k*row+foot,MEDIA+'sheet_l.png',border='40',extra='<visible>String.IsEqual(%s,%d)</visible>'%(count,k))
               for k in range(1,TV_ROWS+2))
 def tv_row(n):
  pre='tv.%d.'%n;acc='<visible>%s</visible>'%has(pre+'accent')
  plain='<visible>String.IsEmpty(Window().Property(%saccent))</visible>'%pre
  return ('<control type="group"><width>%d</width><height>%d</height><visible>%s</visible>'%(w,row,has(pre+'name'))+
   '<control type="button" id="%d"><left>12</left><top>0</top><width>%d</width><height>%d</height><label></label>'
   '<texturefocus border="30" colordiffuse="26FFFFFF">%sround_s.png</texturefocus><texturenofocus />'
   '<onup>%d</onup><ondown>%d</ondown></control>'%(9600+n,w-24,row,MEDIA,9600+n-1 if n>1 else 9500,9600+n+1 if n<TV_ROWS else 9600+n)+
   (img(150,0,w-186,2,MEDIA+'white.png','1AFFFFFF') if n>1 else '')+
   img(36,(row-88)//2,88,88,MEDIA+'tile_mask.png','24FFFFFF',plain)+img(36,(row-88)//2,88,88,MEDIA+'tile_mask.png','FF0A84FF',acc)+
   img(54,(row-52)//2,52,52,ICONS+P(pre+'icon'),'FFFFFFFF',plain)+img(54,(row-52)//2,52,52,MEDIA+'airplay.png','FFFFFFFF',acc)+
   lab(150,20,w-290,48,P(pre+'name'),'font_main_bold')+lab(150,68,w-290,42,P(pre+'kind'),'font_mini','99EBEBF5')+
   img(w-96,(row-40)//2,40,40,ICONS+'check.png','FF4FA8FF','<visible>%s</visible>'%has(pre+'on'))+
   lab(w-110,0,64,row,'\u203a','font_head_bold','99EBEBF5','center',acc)+'</control>')
 note=('<control type="textbox"><left>36</left><top>16</top><width>%d</width><height>%d</height><font>font_mini</font><textcolor>99EBEBF5</textcolor>'
       '<autoscroll>false</autoscroll><label>%s</label></control>')%(w-72,foot-28,P('note'))
 stack=('<control type="grouplist" id="9300"><left>0</left><top>%d</top><width>%d</width><height>%d</height><orientation>vertical</orientation>'
        '<itemgap>0</itemgap><usecontrolcoords>true</usecontrolcoords>'%(head,w,(TV_ROWS+1)*row+foot)+
        ''.join(tv_row(n) for n in range(1,TV_ROWS+1))+
        '<control type="group"><width>%d</width><height>%d</height>%s</control></control>'%(w,foot,note))
 body=('<control type="image"><left>0</left><top>0</top><width>100%%</width><height>100%%</height><texture colordiffuse="73000000">%swhite.png</texture></control>'%MEDIA+
  '<control type="button" id="9099"><left>0</left><top>0</top><width>100%%</width><height>100%%</height><texturefocus /><texturenofocus /><onclick>Close</onclick><onfocus>SetFocus(9601)</onfocus></control>'
  '<control type="group"><centerleft>50%%</centerleft><centertop>50%%</centertop><width>%d</width><height>%d</height>'%(w,head+2*row+foot)+
  '<animation effect="zoom" start="94" end="100" center="auto" time="220" tween="back" easing="out">WindowOpen</animation>'+
  '<animation effect="fade" start="0" end="100" time="160">WindowOpen</animation><animation effect="fade" start="100" end="0" time="120">WindowClose</animation>'+
  backs+img(36,36,80,80,MEDIA+'dot.png','1FFFFFFF')+img(56,56,40,40,MEDIA+'airplay.png')+
  lab(140,26,w-290,56,'Play on TV','font_head_bold')+
  '<control type="textbox"><left>140</left><top>84</top><width>%d</width><height>72</height><font>font_mini</font><textcolor>99EBEBF5</textcolor>'
  '<autoscroll>false</autoscroll><label>%s</label></control>'%(w-290,P('subtitle'))+
  close_button_1080(9500,w-130,26,'<ondown>9601</ondown>')+stack+'</control>')
 return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- Kodi-iOS player controls: Play on TV sheet r2 (navigation.patch_skin leaves this marker alone) -->\n'
         '<window type="dialog"><defaultcontrol always="true">9601</defaultcontrol><controls>%s</controls></window>\n')%body

UP_NEXT='IOSUpNext.xml';STILL_WATCHING='IOSStillWatching.xml'
UP_PLAY,UP_CANCEL,UP_PLAY_SLIM,UP_CANCEL_SLIM,STILL_KEEP,STILL_STOP=9901,9902,9903,9904,9911,9912
def _land(MEDIA='special://skin/extras/portrait/'):
 """Small helpers for the two landscape cards (Fuse's canvas: 2340 x 1080 on the phone, 2.68 units/pt)."""
 P=lambda k:'$INFO[Window().Property(%s)]'%k
 def img(x,y,w,h,tex,color='FFFFFFFF',extra='',border=''):
  return ('<control type="image"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><texture%s colordiffuse="%s">%s%s</texture>%s</control>'
          %(x,y,w,h,' border="%s"'%border if border else '',color,MEDIA,tex,extra))
 def lab(x,y,w,h,text,font,color='FFFFFFFF',align='left',extra=''):
  return ('<control type="label"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><font>%s</font><textcolor>%s</textcolor>'
          '<align>%s</align><aligny>center</aligny><label>%s</label><scroll>false</scroll>%s</control>'%(x,y,w,h,font,color,align,text,extra))
 def btn(id,x,y,w,h,label,white,nav=''):
  fg='FF000000' if white else 'FF64D2FF'
  bg=img(x,y,w,h,'pill_112.png','FFFFFFFF','','56') if white else img(x,y,w,h,'pill_112.png','1FFFFFFF','','56')
  return (bg+img(x,y,w,h,'pill_112.png','33000000','<visible>Control.HasFocus(%d)</visible>'%id,'56')+
   '<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label>%s</label><font>font_main_bold</font>'
   '<textcolor>%s</textcolor><focusedcolor>%s</focusedcolor><align>center</align><aligny>center</aligny><texturefocus /><texturenofocus />%s</control>'%(id,x,y,w,h,label,fg,fg,nav))
 return P,img,lab,btn
def up_next_card():
 """1080i/IOSUpNext.xml (approved mockup docs/design/up-next-mockups.html boards 1-3, DEC-101): a corner card over the last 5 seconds of an episode, a slim row above the seek bar while the
 controls are up (window property slim). Properties: show, sub (S02 · E04), count (Up next · 5 s), line (what is happening). Controls: 9901 Play Now, 9902 Cancel (slim: 9903, 9904)."""
 P,img,lab,btn=_land()
 vis=lambda c:'<visible>%s</visible>'%c;slim='!String.IsEmpty(Window().Property(slim))';full='String.IsEmpty(Window().Property(slim))'
 fade='<animation effect="fade" start="0" end="100" time="200">WindowOpen</animation><animation effect="fade" start="100" end="0" time="160">WindowClose</animation>'
 # Approved board 1: a 872 x 454 card, UP NEXT in blue, the show, S02 · E04, a blue bar running down the seconds, "Starts in 5 s", then two pills. The pills are 112 high: pill_112.png has a
 # 56 border, so a shorter control squeezes the border and draws a band through the pill (build 1057 on the phone).
 MUTED='99EBEBF5';BLUE='FF0A84FF';MEDIA_='special://skin/extras/portrait/'
 big=('<control type="group"><right>94</right><bottom>94</bottom><width>872</width><height>454</height>'+vis(full)+fade+
  img(0,0,872,454,'round_s.png','F52C2C2E','','26')+
  img(36,34,248,140,'white.png','1FFFFFFF','','')+
  '<control type="image"><left>36</left><top>34</top><width>248</width><height>140</height><aspectratio>scale</aspectratio><texture background="true">%s</texture></control>'%P('thumb')+
  lab(312,30,524,44,'[B]UP NEXT[/B]','font_mini',BLUE)+lab(312,76,524,60,'[B]%s[/B]'%P('show'),'font_main_bold')+lab(312,130,524,44,P('sub'),'font_main',MUTED)+
  img(36,206,800,8,'white.png','1FFFFFFF','','')+
  '<control type="image"><left>36</left><top>206</top><width>800</width><height>8</height><texture colordiffuse="%s">%swhite.png</texture>'
  '<animation effect="zoom" start="0,100" end="100,100" center="36,0" time="5000" tween="linear" condition="String.IsEmpty(Window().Property(go))">Conditional</animation></control>'%(BLUE,MEDIA_)+
  lab(36,222,800,48,P('count'),'font_mini',MUTED)+
  btn(UP_PLAY,36,290,386,112,'Play Now',True,'<right>%d</right>'%UP_CANCEL)+btn(UP_CANCEL,450,290,386,112,'Cancel',False,'<left>%d</left>'%UP_PLAY)+'</control>')
 small=('<control type="group"><right>70</right><bottom>330</bottom><width>1250</width><height>150</height>'+vis(slim)+fade+
  img(0,0,1250,150,'round_s.png','F52C2C2E','','26')+
  lab(36,18,582,48,'[B]%s[/B]'%P('count'),'font_mini',BLUE)+lab(36,66,582,64,'[B]%s[/B]'%P('show')+'  ·  '+P('sub'),'font_main_bold')+
  btn(UP_PLAY_SLIM,636,19,300,112,'Play Now',True,'<right>%d</right>'%UP_CANCEL_SLIM)+btn(UP_CANCEL_SLIM,956,19,258,112,'Cancel',False,'<left>%d</left>'%UP_PLAY_SLIM)+'</control>')
 return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- Kodi-iOS player controls: Up Next card (approved mockup, DEC-101; navigation.patch_skin leaves this marker alone) -->\n<window type="dialog"><defaultcontrol always="true">%d</defaultcontrol>'
         '<controls>%s%s</controls></window>\n')%(UP_PLAY,big,small)
def still_watching_card():
 """1080i/IOSStillWatching.xml: centred after the episodes in a row (mockup board 4). Properties: body. Controls: 9911 Keep Watching, 9912 Stop."""
 P,img,lab,btn=_land()
 return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- Kodi-iOS player controls: Still watching card (approved mockup, DEC-101; navigation.patch_skin leaves this marker alone) -->\n<window type="dialog"><defaultcontrol always="true">%d</defaultcontrol><controls>'
  '<control type="image"><width>100%%</width><height>100%%</height><texture colordiffuse="99000000">special://skin/extras/portrait/white.png</texture><animation effect="fade" start="0" end="100" time="200">WindowOpen</animation></control>'
  '<control type="group"><centerleft>50%%</centerleft><centertop>50%%</centertop><width>1000</width><height>620</height>'
  '<animation effect="fade" start="0" end="100" time="200">WindowOpen</animation>'%STILL_KEEP+
  img(0,0,1000,620,'round_s.png','F52C2C2E','','26')+lab(60,50,880,90,'[B]Still watching?[/B]','font_main_bold','FFFFFFFF','center')+
  '<control type="textbox"><left>80</left><top>150</top><width>840</width><height>130</height><font>font_main</font><textcolor>99EBEBF5</textcolor><align>center</align><label>%s</label></control>'%P('body')+
  btn(STILL_KEEP,80,310,840,112,'Keep Watching',True,'<down>%d</down>'%STILL_STOP)+btn(STILL_STOP,80,440,840,112,'Stop',False,'<up>%d</up>'%STILL_KEEP)+
  '</control></controls></window>\n')
TRACK_MENU='IOSTrackMenu.xml'
TRACK_ROWS=3   # rows shown before the list scrolls
# Subtitles is a full-height drawer (owner, 2026-11-16, option C): up to five rows, its own list and controls.
SUBS_LIST=9312;SUBS_ROWS=5;T_MINUS_S=9405;T_PLUS_S=9406;SYNC=9407
HOLD_FIND=9601;HOLD_REMOVE=9602;HOLD_SCRIM=9690;SURE_SCRIM=9691;SURE_CANCEL=9611;SURE_REMOVE=9612
# Board 02: Playback speed shows every speed Kodi plays (0.8x-1.5x) in its own list, so none scrolls away.
SPEED_LIST=9311;SPEED_ROWS=6
def track_menu():
 """1080i/IOSTrackMenu.xml for tracks.py: the Subtitles / Audio menu over the video (owner-approved mockup
 docs/design/player-subtitles-audio-mockups.html, round 2). A popover under the button that opened it, on the
 landscape canvas (2340 x 1080 on the phone, 2.68 units/pt). Window properties: mode (subtitles|audio), title,
 cta / cta_state (idle|busy|done|none|error), hint, timing, boost. Controls: 9500 close, 9501 More, 9510 Download
 and apply, 9310 the tracks (filled by the script), 9401/9402 timing -/+, 9403/9404 volume boost -/+."""
 MEDIA='special://skin/extras/portrait/';ICONS='special://skin/extras/icons/'
 P=lambda k:'$INFO[Window().Property(%s)]'%k
 isp=lambda k,v:'String.IsEqual(Window().Property(%s),%s)'%(k,v)
 subs=isp('mode','subtitles')
 # Roadmap B.7/2.12: Playback speed is a third mode: the list of speeds, no Download/Timing/Boost.
 speed=isp('mode','speed')
 # Board 02 (Subtitles › More and its found subtitles): a sub-page under a blue back link in the header, without
 # Download and apply or Timing (Window property page: '' for the tracks, else the page; back: the link's text).
 sub='!String.IsEmpty(Window().Property(page))'
 w=840;row=118;head=108;pad=27;cpad=38;list_h=TRACK_ROWS*row;cta_h=112
 def img(x,y,w,h,tex,color='FFFFFFFF',extra='',border=''):
  return ('<control type="image"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><texture%s colordiffuse="%s">%s</texture>%s</control>'
          %(x,y,w,h,' border="%s"'%border if border else '',color,tex,extra))
 def lab(x,y,w,h,text,font,color='FFFFFFFF',align='left',extra=''):
  return ('<control type="label"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><font>%s</font><textcolor>%s</textcolor>'
          '<align>%s</align><aligny>center</aligny><label>%s</label><scroll>false</scroll>%s</control>'%(x,y,w,h,font,color,align,text,extra))
 def stepper(x,y,minus,plus,value,nav=''):
  disc=lambda bx,id,g:(img(bx+10,y+(row-76)//2,86,76,MEDIA+'pill_72.png','1FFFFFFF',border='36')+
                       img(bx+10,y+(row-76)//2,86,76,MEDIA+'pill_72.png','24FFFFFF','<visible>Control.HasFocus(%d)</visible>'%id,'36')+
                       img(bx+35,y+(row-6)//2,36,6,MEDIA+'white.png')+
                       (img(bx+50,y+(row-36)//2,6,36,MEDIA+'white.png') if g=='plus' else '')+
                       '<control type="button" id="%d"><left>%d</left><top>%d</top><width>106</width><height>%d</height><texturefocus /><texturenofocus />%s</control>'%(id,bx,y,row,nav))
  return (disc(x,minus,'minus')+lab(x+106,y,150,row,P(value),'font_main','FFFFFFFF','center')+disc(x+256,plus,'plus'))
 def card(y,rows,body):
  return img(pad,y,w-2*pad,rows*row,MEDIA+'round_s.png','47000000',border='26')+body
 WRAP='<wrapmultiline>true</wrapmultiline>'   # a long release name takes a second line, it is never cut off (DEC-050)
 item=lambda focused:(
  (img(0,0,w-2*pad,row,MEDIA+'round_s.png','1AFFFFFF',border='26') if focused else '')+
  img(100,row-2,w-2*pad-100,2,MEDIA+'white.png','1FEBEBF5','<visible>!String.IsEmpty(ListItem.Property(sep))</visible>')+
  img(28,(row-52)//2,52,52,ICONS+'check.png','FF4FA8FF','<visible>!String.IsEmpty(ListItem.Property(on))</visible>')+
  lab(100,0,w-2*pad-330,row,'$INFO[ListItem.Label]','font_main_bold','FFFFFFFF','left','<visible>!String.IsEmpty(ListItem.Property(on))</visible>'+WRAP)+
  lab(100,0,w-2*pad-330,row,'$INFO[ListItem.Label]','font_main','FFFFFFFF','left','<visible>String.IsEmpty(ListItem.Property(on)) + String.IsEmpty(ListItem.Property(danger))</visible>'+WRAP)+
  lab(100,0,w-2*pad-330,row,'$INFO[ListItem.Label]','font_main','FFFF453A','left','<visible>!String.IsEmpty(ListItem.Property(danger))</visible>'+WRAP)+
  lab(w-2*pad-226,0,200,row,'$INFO[ListItem.Property(tag)]','font_mini','99EBEBF5','right','<visible>String.IsEmpty(ListItem.Property(new))</visible>')+
  lab(w-2*pad-226,0,200,row,'$INFO[ListItem.Property(tag)]','font_mini','FF30D158','right','<visible>!String.IsEmpty(ListItem.Property(new))</visible>'))
 def tracks(y,up,down,id=9310,rows=TRACK_ROWS,cond=''):
  nrows='Window().Property(rows)'
  cards=''.join(img(pad,y,w-2*pad,k*row,MEDIA+'round_s.png','47000000','<visible>String.IsEqual(%s,%d)</visible>'%(nrows,k),'26') for k in range(1,rows+1))
  return ('<control type="group"><visible>%s</visible>'%cond if cond else '')+(cards+
   '<control type="list" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><orientation>vertical</orientation>'
   '<onup>%s</onup><ondown>%s</ondown><scrolltime>200</scrolltime>'%(id,pad,y,w-2*pad,rows*row,up,down)+
   '<itemlayout height="%d" width="%d">%s</itemlayout><focusedlayout height="%d" width="%d">%s</focusedlayout></control>'%(row,w-2*pad,item(False),row,w-2*pad,item(True)))+('</control>' if cond else '')
 # Subtitles: header, Download and apply, its hint, tracks, Timing.
 y_cta=head;y_hint=y_cta+cta_h;y_list=y_hint+42;y_time=y_list+list_h+16;h_subs=y_time+2*row+pad
 cta=('<control type="group"><visible>%s + !%s</visible>'%(subs,sub)+
  img(cpad,y_cta,w-2*cpad,cta_h,MEDIA+'pill_112.png','FFFFFFFF','<visible>%s | %s | %s</visible>'%(isp('cta_state','idle'),isp('cta_state','none'),isp('cta_state','error')),'56')+
  img(cpad,y_cta,w-2*cpad,cta_h,MEDIA+'pill_112.png','1FFFFFFF','<visible>%s</visible>'%isp('cta_state','busy'),'56')+
  img(cpad,y_cta,w-2*cpad,cta_h,MEDIA+'pill_112.png','2930D158','<visible>%s</visible>'%isp('cta_state','done'),'56')+
  img(cpad,y_cta,w-2*cpad,cta_h,MEDIA+'pill_112.png','1A000000','<visible>Control.HasFocus(9510)</visible>','56')+
  img(w//2-200,y_cta+(cta_h-44)//2,44,44,MEDIA+'ring.png','FFFFFFFF','<visible>%s</visible>'
      '<animation effect="rotate" end="-360" center="auto" time="1000" loop="true" reversible="false" condition="true">Conditional</animation>'%isp('cta_state','busy'))+
  lab(cpad,y_cta,w-2*cpad,cta_h,P('cta'),'font_main_bold','FF000000','center','<visible>!%s + !%s</visible>'%(isp('cta_state','busy'),isp('cta_state','done')))+
  lab(cpad+40,y_cta,w-2*cpad-40,cta_h,P('cta'),'font_main_bold','FFFFFFFF','center','<visible>%s</visible>'%isp('cta_state','busy'))+
  lab(cpad,y_cta,w-2*cpad,cta_h,P('cta'),'font_main_bold','FF30D158','center','<visible>%s</visible>'%isp('cta_state','done'))+
  '<control type="button" id="9510"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><texturefocus /><texturenofocus />'
  '<onup>9500</onup><ondown>%d</ondown></control>'%(cpad,y_cta,w-2*cpad,cta_h,SUBS_LIST)+
  lab(pad,y_hint,w-2*pad,42,P('hint'),'font_mini','99EBEBF5','center')+
  '</control>')
 # Shared by both modes, drawn once (one set of ids): the tracks and Timing. Audio has no Download and apply, so
 # they slide up by its height; Volume boost is Audio's own row under Timing.
 lift=y_list-head;h_audio=y_time-lift+2*row+pad
 audio=('<control type="group"><left>0</left><top>0</top><width>%d</width>'%w+
  '<animation effect="slide" start="0,0" end="0,-%d" time="0" condition="!%s | %s">Conditional</animation>'%(lift,subs,sub)+
  tracks(y_list,9510,9401,cond='!%s + !%s'%(speed,subs))+tracks(y_list,9500,9500,SPEED_LIST,SPEED_ROWS,speed)+
  '<control type="group"><left>0</left><top>0</top><width>%d</width>'%w+
  ''.join('<animation effect="slide" start="0,0" end="0,-%d" time="0" condition="String.IsEqual(Window().Property(rows),%d)">Conditional</animation>'%((TRACK_ROWS-k)*row,k) for k in range(1,TRACK_ROWS))+
  '<control type="group"><visible>!%s + !%s + !%s</visible>'%(speed,sub,subs)+
  img(pad,y_time,w-2*pad,2*row,MEDIA+'round_s.png','47000000','','26')+
  lab(pad+36,y_time,300,row,'Timing','font_main')+stepper(w-pad-372,y_time,9401,9402,'timing','<onup>9310</onup><ondown>9501</ondown>')+
  '<control type="group"><visible>!%s</visible>'%subs+
  img(pad+36,y_time+row-1,w-2*pad-36,2,MEDIA+'white.png','1FEBEBF5')+
  lab(pad+36,y_time+row,300,row,'Volume boost','font_main')+stepper(w-pad-372,y_time+row,9403,9404,'boost','<onup>9401</onup>')+
  '</control></control></control></control>')
 h_speed=y_list-lift+list_h+pad
 back=''.join(img(0,0,w,hh-(TRACK_ROWS-k)*row,MEDIA+'round_s.png','F52C2C2E','<visible>%s + String.IsEqual(Window().Property(rows),%d)</visible>'%(cond,k),'26')
              for cond,hh in (('!%s + !%s'%(subs,speed),h_audio),) for k in range(1,TRACK_ROWS+1))
 back+=img(0,0,w+200,1100,MEDIA+'round_s.png','F52C2C2E','<visible>%s</visible>'%subs,'26')   # one tall drawer; its right end is off the screen
 back+=''.join(img(0,0,w,h_speed+(k-TRACK_ROWS)*row,MEDIA+'round_s.png','F52C2C2E','<visible>%s + String.IsEqual(Window().Property(rows),%d)</visible>'%(speed,k),'26')
               for k in range(1,SPEED_ROWS+1))

 # --- Subtitles drawer (owner, 2026-11-16, mockup option C + hold menu, docs/design/subtitles-manage-mockups.html) ---
 # Full height at the right edge. Tracks page: header, Download and apply, its hint, "On this video" and up to five
 # tracks, then one row "Timing and more" pinned at the foot. A sub-page (More, Find another, Add from a file, keys)
 # has the blue back link and its rows; More also carries Timing. Holding a track opens Find another / Remove.
 y_lab=y_hint+42;y_ls=y_lab+44;y_more=y_ls+SUBS_ROWS*row+16;lift_s=y_ls-(head+12);y_tm=head+12+SUBS_ROWS*row+20
 def subs_cards(rows):
  return ''.join(img(pad,y_ls,w-2*pad,k*row,MEDIA+'round_s.png','47000000','<visible>String.IsEqual(Window().Property(rows),%d)</visible>'%k,'26') for k in range(1,rows+1))
 subs_list=('<control type="group"><left>0</left><top>0</top><width>%d</width>'%w+
  '<animation effect="slide" start="0,0" end="0,-%d" time="0" condition="%s">Conditional</animation>'%(lift_s,sub)+
  subs_cards(SUBS_ROWS)+
  '<control type="list" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><orientation>vertical</orientation>'
  '<onup>9510</onup><ondown>9501</ondown><scrolltime>200</scrolltime>'%(SUBS_LIST,pad,y_ls,w-2*pad,SUBS_ROWS*row)+
  '<itemlayout height="%d" width="%d">%s</itemlayout><focusedlayout height="%d" width="%d">%s</focusedlayout></control></control>'%(row,w-2*pad,item(False),row,w-2*pad,item(True)))
 subs_more=('<control type="group"><visible>!%s</visible>'%sub+
  img(pad,y_more,w-2*pad,row,MEDIA+'round_s.png','47000000','','26')+
  img(pad,y_more,w-2*pad,row,MEDIA+'round_s.png','1AFFFFFF','<visible>Control.HasFocus(9501)</visible>','26')+
  lab(pad+36,y_more,w-2*pad-150,row,'Timing and more','font_main')+
  img(w-pad-70,y_more+(row-56)//2,40,56,ICONS+'chevron-right.png','80EBEBF5')+
  '<control type="button" id="9501"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><texturefocus /><texturenofocus />'
  '<onup>%d</onup></control></control>'%(pad,y_more,w-2*pad,row,SUBS_LIST))
 # Auto sync (owner, 2026-11-22; docs/design/subtitles-autosync-mockup.html): under Timing. Window properties sync (the line under the title) and
 # sync_state (busy | done | fail; empty = ready). 9407 is the button; tracks.py listens to the video and moves the subtitle.
 sst=lambda v:isp('sync_state',v)
 y_sy=y_tm+row
 subs_timing=('<control type="group"><visible>String.IsEqual(Window().Property(page),more)</visible>'+
  img(pad,y_tm,w-2*pad,2*row,MEDIA+'round_s.png','47000000','','26')+
  lab(pad+36,y_tm,300,row,'Timing','font_main')+stepper(w-pad-372,y_tm,T_MINUS_S,T_PLUS_S,'timing','<onup>%d</onup><ondown>%d</ondown>'%(SUBS_LIST,SYNC))+
  img(pad+36,y_tm+row-1,w-2*pad-36,2,MEDIA+'white.png','1FEBEBF5')+
  img(pad,y_sy,w-2*pad,row,MEDIA+'round_s.png','1AFFFFFF','<visible>Control.HasFocus(%d)</visible>'%SYNC,'26')+
  lab(pad+36,y_sy+8,w-2*pad-200,64,'Auto sync','font_main')+
  lab(pad+36,y_sy+66,w-2*pad-200,40,'$INFO[Window().Property(sync)]','font_mini','99EBEBF5','left','<visible>!%s + !%s + !%s</visible>'%(sst('busy'),sst('done'),sst('fail')))+
  lab(pad+36,y_sy+66,w-2*pad-200,40,'$INFO[Window().Property(sync)]','font_mini','FFFFFFFF','left','<visible>%s</visible>'%sst('busy'))+
  lab(pad+36,y_sy+66,w-2*pad-200,40,'$INFO[Window().Property(sync)]','font_mini','FF30D158','left','<visible>%s</visible>'%sst('done'))+
  lab(pad+36,y_sy+66,w-2*pad-200,40,'$INFO[Window().Property(sync)]','font_mini','FFFF453A','left','<visible>%s</visible>'%sst('fail'))+
  img(w-pad-78,y_sy+(row-44)//2,44,44,MEDIA+'ring.png','FFFFFFFF','<visible>%s</visible>'
      '<animation effect="rotate" end="-360" center="auto" time="1000" loop="true" reversible="false" condition="true">Conditional</animation>'%sst('busy'))+
  img(w-pad-76,y_sy+(row-40)//2,40,40,ICONS+'check.png','FF30D158','<visible>%s</visible>'%sst('done'))+
  img(w-pad-70,y_sy+(row-56)//2,40,56,ICONS+'chevron-right.png','80EBEBF5','<visible>!%s + !%s</visible>'%(sst('busy'),sst('done')))+
  '<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><texturefocus /><texturenofocus />'
  '<onup>%d</onup></control>'%(SYNC,pad,y_sy,w-2*pad,row,T_MINUS_S)+'</control>')
 # The hold menu sits left of the drawer, level with the held row (ctx.row 0-4); a scrim over the drawer ends it with one tap.
 hold_w=640;hold_x=-(hold_w+24)
 hold_item=lambda y,id,prop,color:(
  img(hold_x,y,hold_w,row,MEDIA+'round_s.png','1AFFFFFF','<visible>Control.HasFocus(%d)</visible>'%id,'26')+
  lab(hold_x+40,y,hold_w-80,row,P(prop),'font_main',color)+
  '<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><texturefocus /><texturenofocus /></control>'%(id,hold_x,y,hold_w,row))
 hold=('<control type="group"><visible>String.IsEqual(Window().Property(ctx),1)</visible>'
  '<control type="button" id="%d"><left>-3000</left><top>-300</top><width>6000</width><height>1700</height><texturefocus /><texturenofocus /></control>'%HOLD_SCRIM+
  '<control type="group"><left>0</left><top>0</top><width>%d</width>'%w+
  ''.join('<animation effect="slide" start="0,0" end="0,%d" time="0" condition="String.IsEqual(Window().Property(ctx.row),%d)">Conditional</animation>'%(k*row,k) for k in range(1,SUBS_ROWS))+
  img(hold_x,y_ls,hold_w,row,MEDIA+'round_s.png','F23A3A3C','<visible>String.IsEmpty(Window().Property(ctx.remove))</visible>','26')+
  img(hold_x,y_ls,hold_w,2*row,MEDIA+'round_s.png','F23A3A3C','<visible>!String.IsEmpty(Window().Property(ctx.remove))</visible>','26')+
  hold_item(y_ls,HOLD_FIND,'ctx.find','FFFFFFFF')+
  '<control type="group"><visible>!String.IsEmpty(Window().Property(ctx.remove))</visible>'+
  img(hold_x+30,y_ls+row-1,hold_w-30,2,MEDIA+'white.png','33EBEBF5')+hold_item(y_ls+row,HOLD_REMOVE,'ctx.remove','FFFF453A')+'</control></control></control>')
 subs_ui='<control type="group"><visible>%s</visible>'%subs+lab(pad+8,y_lab,w-2*pad,44,'On this video','font_mini','99EBEBF5','left','<visible>!%s</visible>'%sub)+subs_list+subs_more+subs_timing+hold+'</control>'
 # "Remove this subtitle?": centred over everything, with a scrim that swallows taps (Cancel is the only way back).
 sure_w=840;sure_h=430
 sure=('<control type="group"><visible>%s + String.IsEqual(Window().Property(ctx),sure)</visible>'%subs+
  '<control type="button" id="%d"><left>0</left><top>0</top><width>100%%</width><height>100%%</height><texturefocus /><texturenofocus /></control>'%SURE_SCRIM+
  '<control type="image"><left>0</left><top>0</top><width>100%</width><height>100%</height><texture colordiffuse="99000000">'+MEDIA+'white.png</texture></control>'
  '<control type="group"><centerleft>50%</centerleft><centertop>50%</centertop><width>'+str(sure_w)+'</width><height>'+str(sure_h)+'</height>'+
  img(0,0,sure_w,sure_h,MEDIA+'alert.png','FFFFFFFF','','40')+
  lab(40,36,sure_w-80,70,P('sure.title'),'font_head_bold','FFFFFFFF','center')+
  '<control type="label"><left>60</left><top>110</top><width>%d</width><height>130</height><font>font_main</font><textcolor>99EBEBF5</textcolor><align>center</align><aligny>top</aligny>'
  '<wrapmultiline>true</wrapmultiline><scroll>false</scroll><label>%s</label></control>'%(sure_w-120,P('sure.text'))+
  img(0,sure_h-124,sure_w,2,MEDIA+'white.png','33EBEBF5')+img(sure_w//2,sure_h-124,2,124,MEDIA+'white.png','33EBEBF5')+
  '<control type="button" id="%d"><left>0</left><top>%d</top><width>%d</width><height>124</height><label>Cancel</label><font>font_main</font><textcolor>FF4FA8FF</textcolor><focusedcolor>FF4FA8FF</focusedcolor>'
  '<align>center</align><aligny>center</aligny><texturefocus colordiffuse="1AFFFFFF">%swhite.png</texturefocus><texturenofocus /><onright>%d</onright></control>'%(SURE_CANCEL,sure_h-124,sure_w//2,MEDIA,SURE_REMOVE)+
  '<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>124</height><label>Remove</label><font>font_main_bold</font><textcolor>FFFF453A</textcolor><focusedcolor>FFFF453A</focusedcolor>'
  '<align>center</align><aligny>center</aligny><texturefocus colordiffuse="1AFFFFFF">%swhite.png</texturefocus><texturenofocus /><onleft>%d</onleft></control>'%(SURE_REMOVE,sure_w//2,sure_h-124,sure_w//2,MEDIA,SURE_CANCEL)+
  '</control></control>')
 more=''   # More is a row under Timing (mockup board 1)
 inner=('<animation effect="fade" start="0" end="100" time="180">WindowOpen</animation><animation effect="fade" start="100" end="0" time="120">WindowClose</animation>'
  '<animation effect="slide" start="0,-24" end="0,0" time="220" tween="cubic" easing="out">WindowOpen</animation>'+
  back+lab(36,0,w-170,head,P('title'),'font_head_bold','FFFFFFFF','left','<visible>!%s</visible>'%sub)+
  # The sub-page's back link (9502): blue, where the title was; tracks.py goes one page up.
  '<control type="button" id="9502"><left>12</left><top>0</top><width>%d</width><height>%d</height><label>$INFO[Window().Property(back)]</label>'
  '<font>font_head_bold</font><textcolor>FF4FA8FF</textcolor><focusedcolor>FF64D2FF</focusedcolor><textoffsetx>24</textoffsetx><align>left</align><aligny>center</aligny>'
  '<texturefocus /><texturenofocus /><onright>9500</onright><ondown>9310</ondown><visible>%s</visible></control>'%(w-170,head,sub)+more+subs_ui+(img(w-97,16,75,75,MEDIA+'close_disc.png','2EFFFFFF')+img(w-97,16,75,75,MEDIA+'close_disc.png','24FFFFFF','<visible>Control.HasFocus(9500)</visible>')+img(w-74,39,29,29,MEDIA+'close_cross.png','B3EBEBF5')+'<control type="button" id="9500"><left>%d</left><top>-5</top><width>118</width><height>118</height><texturefocus /><texturenofocus /><ondown>9510</ondown></control>'%(w-118))+cta+audio)
 body=('<control type="button" id="9099"><left>0</left><top>0</top><width>100%</width><height>100%</height><texturefocus /><texturenofocus />'
  '<onclick>Close</onclick><onfocus>SetFocus(9310)</onfocus></control>'
  # Under the button that opened it: CC (subtitles), 140 in from the right (SAFE); Audio slides 190 left, under the
  # waveform. One copy of the controls (two copies would share their ids).
  '<control type="group"><right>140</right><top>172</top><width>'+str(w)+'</width>'
  '<animation effect="slide" start="0,0" end="40,-172" time="0" condition="'+subs+'">Conditional</animation>'   # the drawer: full height, 100 in from the right edge
  '<animation effect="slide" start="0,0" end="-190,0" time="0" condition="!'+subs+'">Conditional</animation>'
  '<animation effect="slide" start="0,0" end="-180,0" time="0" condition="'+speed+'">Conditional</animation>'+inner+'</control>'+sure)
 return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- Kodi-iOS player controls: track menu r1 (navigation.patch_skin leaves this marker alone) -->\n'
         '<window type="dialog"><defaultcontrol always="true">9500</defaultcontrol><controls>%s</controls></window>\n')%body

# --- Kodi's busy dialog (DialogBusy: opening a video, buffering, loading a list) ---------------------------
# Build 191 (owner: a white badge with the Kodi logo over the Library posters, and a small spinner over the video
# "instead of the pill loader"): Fuse's DialogBusy, its Kodi logo in a white circle with a spinning arc made for
# the bottom-right corner of a 1920x1080 screen, was shrunk into the portrait screen as it is (so it floated over
# the poster grid) and left untouched in landscape (1080i, over the video). Both folders now get one pill in the
# middle of the screen: the glass of the activity pill, the open ring spinning, "Loading…". The 1080i copy carries
# the landscape marker (navigation.patch_skin leaves it alone) and is centred with centerleft/centertop, so it
# holds on the 2340-wide layout too. Progress 10 stays (Kodi drives it), never drawn.
BUSY='DialogBusy.xml'
def slide_bar(media,x,y,w,h=11,segment=0.36,time=1100,extra='',fill='FF0A84FF',track=True):
 """Indeterminate progress (DEC-036): the 20 % white track with a short blue segment sliding along it. Kodi cannot clip,
 so the segment moves between the two ends of the track. `extra` (a <visible> or animation) goes on both pieces."""
 seg=int(w*segment)
 return (('<control type="image"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><texture border="%d" colordiffuse="33FFFFFF">%sdot.png</texture>%s</control>'%(x,y,w,h,h//2,media,extra) if track else '')+
         '<control type="image"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><texture border="%d" colordiffuse="%s">%sdot.png</texture>'
         '<animation effect="slide" start="0,0" end="%d,0" time="%d" tween="sine" easing="inout" loop="true" condition="true">Conditional</animation>%s</control>')%(
         x,y,seg,h,h//2,fill,media,w-seg,time,extra)
def busy_dialog(marker,font,media='special://skin/extras/portrait/'):
 """DialogBusy: the opening card of owner-approved boards 04/05 (docs/design/fuse-windows-mockups.html). When the opener
 has set Window(home).Property(IOSOpen.Title) the card names the open ("Opening X", IOSOpen.Source, then stages 1-3
 from IOSOpen.Stage ticked as they finish, a sliding bar, and after about ten seconds IOSOpen.Slow in plain words).
 Cancel (9850) is Kodi's Back, which the busy dialog honours (roadmap 2.18). Any other wait is the white spinning
 circle in the middle of the screen, no card and no Cancel (owner, 2026-11-12, DEC-037: "I miss my white loading circle")."""
 w=720;pad=48;inner=w-2*pad;icons='special://skin/extras/icons/'
 title='Window(home).Property(IOSOpen.Title)'
 # Owner, 2026-12-14: after a quality is chosen the quality sheet stays on screen (its pressed row turns and says Opening); this dialog, drawn above it (zorder 1000), then shows nothing at all
 # (KodiIOS.SheetHolds, set by busy_hold.sheet_holds until the sheet closes), so the stale get-it copy with "Finding sources…" can never cover the sheet.
 sheet='String.IsEmpty(Window(home).Property(KodiIOS.SheetHolds))'
 hold='!String.IsEmpty(Window(home).Property(KodiIOS.WatchHold)) + !String.IsEmpty(Window(home).Property(KodiIOS.BusyHold)) + %s'%sheet
 not_hold='[String.IsEmpty(Window(home).Property(KodiIOS.WatchHold)) | String.IsEmpty(Window(home).Property(KodiIOS.BusyHold))]'
 has='!String.IsEmpty(%s) + %s + %s'%(title,not_hold,sheet);no='String.IsEmpty(%s) + %s + %s'%(title,not_hold,sheet)
 stage=lambda n:'Window(home).Property(IOSOpen.Stage)'
 def only(cond,body):return '<control type="group"><visible>%s</visible>%s</control>'%(cond,body)
 L=lambda x,y,wd,h,text,f,color,align='left',extra='':('<control type="label"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><font>%s</font>'
   '<textcolor>%s</textcolor><align>%s</align><aligny>center</aligny><scroll>false</scroll><label>%s</label>%s</control>')%(x,y,wd,h,f,color,align,text,extra)
 stages=''
 for n,(doing,done) in enumerate((('Finding your copy…','Found your copy'),('Connecting…','Connected'),('Reading the file…','Read the file')),1):
  y=190+(n-1)*66
  at='Integer.IsEqual(Window(home).Property(IOSOpen.Stage),%d)'%n
  passed=' | '.join('Integer.IsEqual(Window(home).Property(IOSOpen.Stage),%d)'%k for k in range(n+1,5))
  stages+=(
   '<control type="image"><left>%d</left><top>%d</top><width>44</width><height>44</height><aspectratio>keep</aspectratio><texture colordiffuse="FF30D158">%scircle-check.png</texture><visible>%s</visible></control>'%(pad,y+11,icons,passed)+
   '<control type="image"><left>%d</left><top>%d</top><width>44</width><height>44</height><aspectratio>keep</aspectratio><texture colordiffuse="FF0A84FF">%scircle.png</texture><visible>%s</visible></control>'%(pad,y+11,icons,at)+
   '<control type="image"><left>%d</left><top>%d</top><width>44</width><height>44</height><aspectratio>keep</aspectratio><texture colordiffuse="33EBEBF5">%scircle.png</texture><visible>![%s | %s]</visible></control>'%(pad,y+11,icons,at,passed)+
   L(pad+66,y,inner-66,66,doing,'p_sub','FFFFFFFF','left','<visible>%s</visible>'%at)+
   L(pad+66,y,inner-66,66,done,'p_sub','99EBEBF5','left','<visible>%s</visible>'%passed)+
   L(pad+66,y,inner-66,66,doing.rstrip('…'),'p_sub','4DEBEBF5','left','<visible>![%s | %s]</visible>'%(at,passed)))
 long_h=720;short_h=340
 card=(
  '<control type="image"><left>0</left><top>0</top><width>%d</width><height>%d</height><texture border="40" colordiffuse="FFFFFFFF">%salert.png</texture><visible>%s</visible></control>'%(w,long_h,media,has)+

  only(has,L(pad,40,inner,64,'$INFO[%s,Opening ,]'%title,'p_h3','FFFFFFFF','center')+
       L(pad,104,inner,52,'$INFO[Window(home).Property(IOSOpen.Source)]','p_foot','99EBEBF5','center')+
       only('!String.IsEmpty(Window(home).Property(IOSOpen.Stage))',stages)+
       slide_bar(media,pad,420,inner)+
       # About ten seconds in, why it is slow, in the host's own words.
       '<control type="group"><visible>!String.IsEmpty(Window(home).Property(IOSOpen.Slow))</visible>'
       '<animation effect="fade" start="0" end="100" delay="10000" time="250">WindowOpen</animation>'+
       L(pad,452,inner,52,'Taking longer than usual.','p_foot_b','FFFFFFFF','center')+
       L(pad,500,inner,52,'$INFO[Window(home).Property(IOSOpen.Slow)]','p_foot','99EBEBF5','center')+'</control>')+
  # Owner (2026-11-12, Watch Options): any other wait is the white spinning circle again, no card and no Cancel
  # (Back still leaves); the card stays for opening a video, where its stages and Cancel help.
  # The trailer page turns its own ring while a trailer loads: this one, drawn above it, would be a second (rig, 2026-12-28). The tap area below stays.
  only(no+' + !Window.IsVisible(IOSTrailer.xml)','<control type="image"><left>%d</left><top>%d</top><width>96</width><height>96</height><texture colordiffuse="FFFFFFFF">%sring.png</texture>'
          # Owner, 2026-12-07 (iPhone 16 log b47118c8, "the loading circle goes away then comes back"): Kodi closes the plugin's busy window and opens the player's 0.14 s later, and this
          # ring waited 0.4 s + faded for 0.2 s each time it opened, so the circle was missing for about 0.75 s in between. While a play is opening (KodiIOS.Open, set at the tap
          # and cleared at the first picture) the ring is there at once (0.12 s fade, no wait); any other wait keeps the quiet 0.4 s start.
          '<animation effect="fade" start="0" end="100" time="120" condition="!String.IsEmpty(Window(home).Property(KodiIOS.Open))">WindowOpen</animation>'
          '<animation effect="fade" start="0" end="100" time="200" delay="400" condition="String.IsEmpty(Window(home).Property(KodiIOS.Open))">WindowOpen</animation>'
          '<animation effect="rotate" end="-360" center="auto" time="1000" loop="true" reversible="false" condition="true">Conditional</animation></control>'%((w-96)//2,(long_h-96)//2,media)))
 # One Cancel for both cards: secondary (a glass-styled capsule, 124 units), at the foot of whichever card shows.
 cancel=('<control type="button" id="9850"><left>%d</left><top>%d</top><width>%d</width><height>124</height><font>%s</font>'
  '<label>Cancel</label><textcolor>FFFFFFFF</textcolor><focusedcolor>FFFFFFFF</focusedcolor><align>center</align><aligny>center</aligny>'
  '<texturefocus border="62" colordiffuse="FF5A5A5E">%spill_124.png</texturefocus><texturenofocus border="62" colordiffuse="FF3A3A3C">%spill_124.png</texturenofocus>'
  '<onclick>Action(Back)</onclick><visible>%s</visible></control>')%(
  pad,long_h-124-40,inner,font,media,media,has)
 # The page held between "Stream" on the get-it card and the quality card (owner, 2026-12-08: "it showed the picture of the season then jumped to the quality page"): the same
 # backdrop, poster, title and card as IOSWatchGet.xml, with the Stream capsule turning, so the hand-over shows no other page. ios_watch_dialog sets KodiIOS.WatchHold (and
 # the three KodiIOS.WatchHold.* lines) with the loading circle's hold; busy_hold.release clears both.
 P=lambda k:'$INFO[Window(home).Property(KodiIOS.WatchHold.%s)]'%k
 img=lambda x,y,wd,h,tex,color,extra='':('<control type="image"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><texture%s colordiffuse="%s">%s%s</texture>%s</control>'
   %(x,y,wd,h,'' ,color,media,tex,extra))
 pill=lambda y,fill,_unused:('<control type="image"><left>55</left><top>%d</top><width>874</width><height>219</height><texture border="109" colordiffuse="%s">%spill_246.png</texture></control>'%(y,fill,media))
 spin=lambda x,y,sz,color:('<control type="image"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><texture colordiffuse="40FFFFFF">%sqc_track.png</texture></control>'
   '<control type="image"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><texture colordiffuse="%s">%sqc_arc.png</texture>'
   '<animation effect="rotate" end="-360" center="auto" time="900" tween="linear" loop="true" reversible="false" condition="true">Conditional</animation></control>')%(x,y,sz,sz,media,x,y,sz,sz,color,media)
 held=('<control type="group"><visible>%s</visible>'%hold+
  '<control type="image"><left>0</left><top>0</top><right>0</right><bottom>0</bottom><texture colordiffuse="FF000000">%swhite.png</texture></control>'%media+
  ('<control type="image"><left>-460</left><top>%d</top><width>2000</width><height>2000</height><aspectratio>stretch</aspectratio><texture>$INFO[Window(home).Property(KodiIOS.WatchHold.Glow)]</texture><visible>!String.IsEmpty(Window(home).Property(KodiIOS.WatchHold.Glow))</visible></control>'%(40+359-1000))+
  '<control type="image"><left>0</left><top>1700</top><right>0</right><bottom>0</bottom><texture colordiffuse="FF000000">%swhite.png</texture></control>'%media+
  '<control type="image"><left>300</left><top>40</top><width>479</width><height>718</height><texture diffuse="%sposter_mask.png" colordiffuse="FF2C2C2E">%swhite.png</texture></control>'%(media,media)+
  '<control type="image"><left>300</left><top>40</top><width>479</width><height>718</height><aspectratio>scale</aspectratio><texture background="true" diffuse="%sposter_mask.png">%s</texture></control>'%(media,P('Poster'))+
  L(48,788,984,70,'[B]%s[/B]'%P('Title'),'p_h2','FFFFFFFF','center')+L(48,858,984,50,P('Sub'),'p_foot','FF8E8E93','center')+
  '<control type="group"><left>48</left><bottom>103</bottom><width>984</width><height>997</height>'+
  '<control type="image"><left>0</left><top>0</top><width>984</width><height>997</height><texture border="96" colordiffuse="F52C2C2E">%sqc_card.png</texture></control>'%media+
  L(55,51,874,62,'[B]How would you like to get it?[/B]','p_sub','FFFFFFFF','center')+L(55,113,874,40,'Stream it now, or keep it to watch any time','p_foot','FF8E8E93','center')+
  pill(201,'FFFFFFFF',0)+L(430,201,400,219,'[B]Stream[/B]','p_h2','FF000000','left')+
  pill(454,'FF1C1C1E',0)+L(430,454,400,219,'[B]Download[/B]','p_h2','FFFFFFFF','left')+
  '<control type="image"><left>55</left><top>714</top><width>874</width><height>137</height><texture border="68" colordiffuse="FF1C1C1E">%sqc_btn.png</texture></control>'%media+
  L(55,714,874,137,'[B]Cancel[/B]','p_h3','FFFFFFFF','center')+
  '</control></control>')
 return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- %s: Kodi busy dialog as the opening card -->\n<window><zorder>1000</zorder><controls>'
  '<control type="group"><centerleft>50%%</centerleft><centertop>50%%</centertop><width>%d</width><height>%d</height>'
  '<animation effect="fade" start="0" end="100" time="120" condition="!String.IsEmpty(Window(home).Property(KodiIOS.Open))">WindowOpen</animation>'
  '<animation effect="fade" start="0" end="100" time="200" condition="String.IsEmpty(Window(home).Property(KodiIOS.Open))">WindowOpen</animation><animation effect="fade" start="100" end="0" time="150">WindowClose</animation>'
  '%s%s</control>'
  '%s'
  '<control type="group"><left>-4000</left><top>-4000</top><width>10</width><height>10</height><visible>false</visible>'
  '<control type="progress" id="10"><width>10</width><height>10</height><texturebg /><lefttexture /><midtexture /><righttexture /></control></control>'
  # A background wait (no opening card) swallowed every tap meant for the page behind it (owner, 2026-11-29, log b279369a: Play pressed three times while Crew's source search showed
  # this circle: "DialogBusy.xml control 0 (not handled)"). A tap anywhere on that circle now closes it, so the next tap reaches the page.
  '<control type="button" id="9851"><left>-2000</left><top>-2000</top><width>6000</width><height>6000</height><label></label><texturefocus /><texturenofocus />'
  '<onclick>Dialog.Close(busydialognocancel,true)</onclick><onclick>Dialog.Close(busydialog,true)</onclick><visible>%s</visible></control>'
  '</controls></window>\n')%(marker,w,long_h,card,cancel,held,no)

# Board 09, option A (owner, 2026-11-12): while Elementum's Burst asks the torrent sites, a card in the style of the
# opening card (board 04) says what is happening, instead of only the pill. Burst opens it (build_customized_ipa
# BURST_PATCHES: _kios_card) and keeps Window(home).Property(IOSSearch.*) up to date: Title, Answered, Total, Found, Pct.
# Stop (9801) ends the search and goes on with what was found; Cancel (9802) drops the search.
SEARCHING='IOSSearching.xml'
SEASON_QUALITY='IOSSeasonQuality.xml';STREAM_QUALITY='IOSStreamQuality.xml';WATCH_GET_XML='IOSWatchGet.xml';SEASON_READY='IOSSeasonReady.xml'
def searching_card(p):
 """IOSSearching.xml (season-pack-mockups boards A and C, owner 2026-11-12): one card for every wait on sources. Burst's
 site search (build_customized_ipa BURST_CARD) and Build Season (season_sheet.Card) fill Window(home).Property(IOSSearch.*):
 Kicker (small grey line), Title, Lines (1-5) with Line.N.Text / .Count / .State (ok: green tick, wait: spinning ring,
 none: grey dash) and Pct for the bar. Close (9803) hides the card while the work goes on; Cancel (9802) stops it;
 no Stop (owner: "I'd never press Stop")."""
 M=p.MEDIA;w=760;pad=44;inner=w-2*pad;top=196;lh=66;foot=40+11+40+124+40
 P=lambda k:'$INFO[Window(home).Property(IOSSearch.%s)]'%k
 lines_is=lambda n:'String.IsEqual(Window(home).Property(IOSSearch.Lines),%d)'%n
 height=lambda n:top+n*lh+foot
 backs=''.join(p.image(0,0,w,height(n),M+'alert.png',p.WHITE,'<visible>%s</visible>'%lines_is(n),border=40) for n in range(1,6))
 rows=''
 for n in range(1,6):
  y=top+(n-1)*lh;st=lambda v:'String.IsEqual(Window(home).Property(IOSSearch.Line.%d.State),%s)'%(n,v)
  has='!String.IsEmpty(Window(home).Property(IOSSearch.Line.%d.Text))'%n
  rows+=('<control type="group"><visible>%s</visible>'%has+
   p.image(pad,y+15,36,36,M+'dot.png','2E30D158','<visible>%s</visible>'%st('ok'))+
   p.icon(pad+7,y+22,22,'check.png','FF30D158','<visible>%s</visible>'%st('ok'))+
   p.image(pad,y+15,36,36,M+'ring.png','FF0A84FF','<visible>%s</visible><animation effect="rotate" end="-360" center="auto" time="1000" loop="true" reversible="false" condition="true">Conditional</animation>'%st('wait'))+
   p.image(pad,y+15,36,36,M+'dot.png','1FEBEBF5','<visible>%s</visible>'%st('none'))+
   p.image(pad+11,y+31,14,4,M+'white.png',p.GREY,'<visible>%s</visible>'%st('none'))+
   # A line without a count ("Looking for episode 13") gets the whole width (rig: it was cut short).
   p.label(pad+56,y,inner-56-220,lh,P('Line.%d.Text'%n),'p_body',p.WHITE,'left','<scroll>false</scroll><visible>!String.IsEmpty(Window(home).Property(IOSSearch.Line.%d.Count))</visible>'%n)+
   p.label(pad+56,y,inner-56,lh,P('Line.%d.Text'%n),'p_body',p.WHITE,'left','<scroll>false</scroll><visible>String.IsEmpty(Window(home).Property(IOSSearch.Line.%d.Count))</visible>'%n)+
   p.label(pad+inner-220,y,220,lh,P('Line.%d.Count'%n),'p_foot',p.GREY,'right','<scroll>false</scroll>')+'</control>')
 pct='Window(home).Property(IOSSearch.Pct)'
 bar=(p.image(pad,0,inner,11,M+'dot.png','33FFFFFF',border=6)+
  ''.join(p.image(pad,0,max(11,inner*k//20),11,M+'dot.png','FF0A84FF','<visible>Integer.IsGreaterOrEqual(%s,%d)</visible>'%(pct,k*5),border=6) for k in range(1,21)))
 # Owner (2026-11-12): "it should say close and cancel ... then i can play around as its doing it in the background".
 # Close (9803) only hides the card and the work goes on; Cancel (9802, red: it ends the work) stops it.
 half=(inner-24)//2
 button=lambda id,x,label,color,nav:('<control type="button" id="%d"><left>%d</left><top>51</top><width>%d</width><height>124</height><font>p_btn</font><label>%s</label>'
  '<textcolor>%s</textcolor><focusedcolor>%s</focusedcolor><align>center</align><aligny>center</aligny>'
  '<texturefocus border="62" colordiffuse="FF5A5A5E">%spill_124.png</texturefocus><texturenofocus border="62" colordiffuse="FF3A3A3C">%spill_124.png</texturenofocus>%s</control>')%(
  id,x,half,label,color,color,M,M,nav)
 cancel=(button(9803,pad,'Close','FFFFFFFF','<onright>9802</onright>')+button(9802,pad+half+24,'Cancel','FFFF453A','<onleft>9803</onleft>'))
 # The bar and Cancel sit under the last line: one step per line count (Kodi cannot measure).
 low=('<control type="group"><top>%d</top>'%(top+40)+
  ''.join('<animation effect="slide" end="0,%d" time="0" condition="%s">Conditional</animation>'%(n*lh,lines_is(n)) for n in range(1,6))+bar+cancel+'</control>')
 body=(backs+p.label(pad,36,inner,52,P('Kicker'),'p_foot',p.GREY,'center','<scroll>false</scroll>')+
  p.label(pad,92,inner,70,P('Title'),'p_h3',p.WHITE,'center','<scroll>false</scroll>')+rows+low)
 # Centred on the screen for every line count: the card's group moves up half of what it grows.
 centre=''.join('<animation effect="slide" end="0,%d" time="0" condition="%s">Conditional</animation>'%(-(height(n)-height(1))//2,lines_is(n)) for n in range(2,6))
 return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- Kodi-iOS: searching / building card (season-pack boards A, C) -->\n<window type="dialog"><defaultcontrol always="true">9803</defaultcontrol><controls>'
  '<control type="image"><width>100%%</width><height>100%%</height><texture colordiffuse="8C000000">%swhite.png</texture></control>'
  '<control type="group"><left>%d</left><top>%d</top><width>%d</width><height>%d</height>%s'
  '<animation effect="fade" start="0" end="100" time="200">WindowOpen</animation><animation effect="fade" start="100" end="0" time="150">WindowClose</animation>'
  '%s</control></controls></window>\n')%(M,(p.WIDTH-w)//2,(p.HEIGHT-height(1))//2,w,height(5),centre,body)

def _sheet(p,name,comment,default,h,body,shift=''):
 """A bottom sheet in the activity sheet's style (season-pack boards B and D): grabber, SURFACE, 38 pt top corners.
 shift: conditional slide animations for the sheet's top edge (a shorter sheet while a state needs less room)."""
 M=p.MEDIA;W=p.WIDTH
 anim=('<animation effect="slide" start="0,%d" end="0,0" time="300" tween="cubic" easing="out">WindowOpen</animation>'
       '<animation effect="slide" start="0,0" end="0,%d" time="220" tween="cubic" easing="in">WindowClose</animation>')%(h,h)
 return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- Kodi-iOS: %s -->\n<window type="dialog"><defaultcontrol always="true">%d</defaultcontrol><controls>'
  '<control type="image"><width>%d</width><height>%d</height><texture colordiffuse="8C000000">%swhite.png</texture>'
  '<animation effect="fade" start="0" end="100" time="200">WindowOpen</animation></control>'
  '<control type="group"><left>0</left>%s<width>%d</width><height>%d</height>%s'%(comment,default,W,p.HEIGHT,M,p.at_foot(h),W,h,anim)+
  '<control type="group">%s'%shift+p.image(0,0,W,h+140,M+'sheet_bg.png',p.SURFACE,border=102)+
  p.image((W-100)//2,22,100,14,M+'dot.png','4DFFFFFF',border=7)+'</control>'+
  body+'</control></controls></window>\n')

def _header(p,title,sub,y=70,poster='$INFO[Window(home).Property(IOSSeason.Poster)]'):
 """Poster (the show's) beside the large title and the grey line under it."""
 M=p.MEDIA;S=p.SIDE
 return (p.image(S,y,118,172,M+'white.png',p.SURFACE2,diffuse=M+'poster_mask.png')+
  p.image(S,y,118,172,poster,p.WHITE,'','>scale',M+'poster_mask.png',background=True)+
  p.label(S+150,y+30,p.WIDTH-2*S-150,74,title,'p_h2',p.WHITE,'left','<scroll>false</scroll>')+
  p.label(S+150,y+104,p.WIDTH-2*S-150,52,sub,'p_foot',p.GREY,'left','<scroll>false</scroll>'))

def _white_button(p,id,x,y,w,label,nav=''):
 M=p.MEDIA
 return ('<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>140</height><font>p_btn</font><label>%s</label>'
  '<textcolor>FF000000</textcolor><focusedcolor>FF000000</focusedcolor><align>center</align><aligny>center</aligny>'
  '<texturefocus border="70" colordiffuse="FFFFFFFF">%spill_150.png</texturefocus><texturenofocus border="70" colordiffuse="FFFFFFFF">%spill_150.png</texturenofocus>'
  # White as in the mockups: it has the focus from the start, so a grey focus colour made it look pressed (rig).
  '%s</control>')%(id,x,y,w,label,M,M,nav)

def _text_button(p,id,x,y,w,label,nav=''):
 """Cancel and its kind: the blue word on a dark pill so there is a visible place to press (owner, 2026-12-10). 96 high, centred in the 118 slot, so it keeps a gap to the button above."""
 M=p.MEDIA;pw=min(w,420)
 return ('<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>96</height><font>p_btn</font><label>%s</label>'
  '<textcolor>%s</textcolor><focusedcolor>%s</focusedcolor><align>center</align><aligny>center</aligny>'
  '<texturefocus border="48" colordiffuse="FF636366">%sglass_96.png</texturefocus><texturenofocus border="48" colordiffuse="FF3A3A3C">%sglass_96.png</texturenofocus>%s</control>')%(id,x+(w-pw)//2,y+11,pw,label,p.ACCENT,p.ACCENT,M,M,nav)

def season_quality_sheet(p):
 """IOSSeasonQuality.xml (season-pack board B3, DEC-041): the season and show; while three episodes are looked up, a
 check card (title, which episodes, a thin bar, each quality's state) and a grey Build; then three full-width rows
 (9701-9703: 4K, 1080p, 720p) with the season's size and an episode's, a green BEST FIT tag, a tick circle (filled
 blue on the chosen one), a quality nobody has greyed; one sentence, Build (9720) with the quality and size, Cancel
 (9721). season_sheet.pick_quality fills Window().Property(...)."""
 M=p.MEDIA;S=p.SIDE;W=p.WIDTH;w=W-2*S;gap=22;rh=184
 P=lambda k:'$INFO[Window().Property(%s)]'%k;has=lambda k:'!String.IsEmpty(Window().Property(%s))'%k
 list_y=290;how_y=list_y+3*rh+2*gap+40;btn_y=how_y+170;h=btn_y+140+20+118+60
 checking=has('checking')
 rows=''
 for n in range(1,4):
  y=list_y+(n-1)*(rh+gap);on=has('q.%d.on'%n);off=has('q.%d.off'%n)
  up=9700+n-1 if n>1 else 9701;down=9700+n+1 if n<3 else 9720
  colour=lambda live:'<visible>%s</visible>'%live
  rows+=(p.image(S,y,w,rh,M+'round.png','FF0A84FF',colour(on),border=32)+
   p.image(S+6,y+6,w-12,rh-12,M+'round.png','FF16273D',colour(on),border=28)+
   p.image(S,y,w,rh,M+'round.png',p.SURFACE2,colour('!'+on),border=32)+
   p.label(S+38,y+26,260,80,'[B]%s[/B]'%P('q.%d.label'%n),'p_h2',p.WHITE,'left','<scroll>false</scroll><visible>!%s</visible>'%off)+
   p.label(S+38,y+26,260,80,'[B]%s[/B]'%P('q.%d.label'%n),'p_h2',p.DIM,'left','<scroll>false</scroll><visible>%s</visible>'%off)+
   '<control type="group"><visible>%s</visible>'%has('q.%d.rec'%n)+p.image(S+38,y+108,272,50,M+'pill_150.png','2E30D158',border=25)+
   p.label(S+38,y+108,272,50,'[B]%s[/B]'%P('q.%d.rec'%n),'p_cap',p.GREEN,'center','<scroll>false</scroll>')+'</control>'+
   p.label(S+320,y+38,w-320-130,52,P('q.%d.size'%n),'p_foot_b',p.WHITE,'left','<scroll>false</scroll><visible>!%s</visible>'%off)+
   p.label(S+320,y+38,w-320-130,52,P('q.%d.size'%n),'p_foot',p.DIM,'left','<scroll>false</scroll><visible>%s</visible>'%off)+
   p.label(S+320,y+96,w-320-130,48,P('q.%d.each'%n),'p_foot',p.GREY,'left','<scroll>false</scroll><visible>!%s</visible>'%off)+
   p.label(S+320,y+96,w-320-130,48,P('q.%d.each'%n),'p_foot',p.DIM,'left','<scroll>false</scroll><visible>%s</visible>'%off)+
   p.image(S+w-98,y+(rh-60)//2,60,60,M+'circle_line.png','4DEBEBF5','<visible>!%s + !%s</visible>'%(on,off))+
   p.image(S+w-98,y+(rh-60)//2,60,60,M+'dot.png','FF0A84FF',colour(on))+p.icon(S+w-84,y+(rh-60)//2+14,32,'check.png',p.WHITE,colour(on))+
   '<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><texturefocus colordiffuse="14FFFFFF" border="32">%sround.png</texturefocus>'
   '<texturenofocus /><enable>!%s</enable><onup>%d</onup><ondown>%d</ondown></control>'%(9700+n,S,y,w,rh,M,off,up,down))
 # Q2 (owner-approved, docs/design/build442-mockups.html; ISSUE-318): found qualities as chips (green: the whole
 # season, orange: part), a sliding bar while it looks, one line on what is still being checked. The card fills the
 # rows' place, so nothing is left as an empty gap; no sample-episode numbers, no "4K · …" placeholders.
 ch=3*rh+2*gap;iw=w-76;cw=(iw-24)//2
 chip=lambda n,x,y:('<control type="group"><visible>%s</visible>'%has('check.chip.%d.text'%n)+
  p.image(x,y,cw,84,M+'round.png','2E30D158','<visible>%s</visible>'%has('check.chip.%d.whole'%n),border=32)+
  p.image(x,y,cw,84,M+'round.png','2EFF9F0A','<visible>%s</visible>'%has('check.chip.%d.part'%n),border=32)+
  p.label(x,y,cw,84,'[B]%s[/B]'%P('check.chip.%d.text'%n),'p_foot',p.GREEN,'center','<scroll>false</scroll><visible>%s</visible>'%has('check.chip.%d.whole'%n))+
  p.label(x,y,cw,84,'[B]%s[/B]'%P('check.chip.%d.text'%n),'p_foot','FFFF9F0A','center','<scroll>false</scroll><visible>%s</visible>'%has('check.chip.%d.part'%n))+
  '</control>')
 cy=list_y+32
 # No gap (Q2): the bar and the line under it follow the chips (one row, or two when a third quality is found), the
 # card ends there, and the sheet's top comes down to meet Build (shift).
 two=has('check.chip.3.text');tail=''
 for bar,vis in ((cy+266,'!'+two),(cy+372,two)):
  tail+=('<control type="group"><visible>%s</visible>'%vis+
   slide_bar(M,S+38,bar,iw,extra='<visible>%s</visible>'%has('check.busy'))+
   p.image(S+38,bar,iw,11,M+'dot.png','FF0A84FF','<visible>!%s</visible>'%has('check.busy'),border=6)+
   '<control type="textbox"><left>%d</left><top>%d</top><width>%d</width><height>56</height><font>p_foot</font><textcolor>%s</textcolor>'
   '<label>%s</label></control>'%(S+38,bar+34,iw,p.GREY,P('check.looking'))+'</control>')
 card_h=(32+266+34+56+26,32+372+34+56+26)
 drop=[btn_y-60-(list_y+c) for c in card_h]
 shift=''.join('<animation effect="slide" start="0,0" end="0,%d" time="200" tween="cubic" easing="out" condition="%s">Conditional</animation>'
               %(d,c) for d,c in ((drop[0],'%s + !%s'%(checking,two)),(drop[1],'%s + %s'%(checking,two))))
 check=('<control type="group"><visible>%s</visible>'%checking+
  p.image(S,list_y,w,card_h[0],M+'round.png',p.SURFACE2,'<visible>!%s</visible>'%two,border=32)+
  p.image(S,list_y,w,card_h[1],M+'round.png',p.SURFACE2,'<visible>%s</visible>'%two,border=32)+
  p.label(S+38,cy,iw,56,'[B]%s[/B]'%P('check.title'),'p_body',p.WHITE,'left','<scroll>false</scroll>')+
  '<control type="textbox"><left>%d</left><top>%d</top><width>%d</width><height>170</height><font>p_foot</font><textcolor>%s</textcolor>'
  '<label>%s</label></control>'%(S+38,cy+80,iw,'FFD1D1D6',P('check.intro'))+
  p.label(S+38,cy+80,iw,50,P('check.found'),'p_foot','FFD1D1D6','left','<scroll>false</scroll>')+
  chip(1,S+38,cy+150)+chip(2,S+38+cw+24,cy+150)+chip(3,S+38,cy+256)+tail+
  '</control>')
 off_btn=has('button.off')
 body=('<control type="group">%s'%shift+_header(p,P('season.title'),P('season.sub'))+
  '<control type="group"><visible>!%s</visible>%s</control>'%(checking,rows)+check+'</control>'+
  '<control type="textbox"><left>%d</left><top>%d</top><width>%d</width><height>150</height><font>p_foot</font><textcolor>%s</textcolor><label>%s</label></control>'%(S+6,how_y,w-12,p.GREY,P('how'))+
  _white_button(p,9720,S,btn_y,w,P('button'),'<onup>9703</onup><ondown>9721</ondown><enable>!%s</enable>'%off_btn)+
  # Board B3·1: Build is grey until the check has answered (and when nothing was found).
  '<control type="group"><visible>%s</visible>'%off_btn+p.image(S,btn_y,w,140,M+'pill_150.png','FF3A3A3C',border=70)+
  p.label(S,btn_y,w,140,P('button'),'p_btn',p.DIM,'center')+'</control>'+
  _text_button(p,9721,S,btn_y+150,w,'Cancel','<onup>9720</onup>'))
 # has() is '!String.IsEmpty(...)': its negation is written plainly, not as '!!'.
 return _sheet(p,SEASON_QUALITY,'Build Season quality sheet (board B3)',9720,h,body.replace('!!String.IsEmpty','String.IsEmpty'),
               shift.replace('!!String.IsEmpty','String.IsEmpty'))

# Round 6 (owner-approved 2026-12-08, docs/design/watch-and-live-now-redesign-mockups.html board 1B): one set of numbers for the picture and the card on both pages.
POSTER_W,POSTER_H,POSTER_Y=479,718,40
SHORT_POSTER=84      # per cent, on a home-button phone
CARD_BOTTOM=103
def quality_backdrop(p):
 """The page behind the quality picker's card and behind the Stream / Download card (IOSWatchGet.xml): the same poster, title and year in the same places, so only the card changes.
 The colour comes from the poster itself: the picture, drawn far larger and faint, is the wash behind everything (no colour is computed, so it follows any poster)."""
 M=p.MEDIA;W=p.WIDTH;H=p.HEIGHT;cx=48;cw=W-2*cx
 P=lambda k:'$INFO[Window().Property(%s)]'%k;has=lambda k:'!String.IsEmpty(Window().Property(%s))'%k
 px=(W-POSTER_W)//2
 gy=POSTER_Y+POSTER_H//2-1000
 wash=(p.image(-460,gy,2000,2000,P('glow'),'FFFFFFFF','<visible>%s</visible>'%has('glow'),'>stretch')+
  p.image(0,1700,W,max(H-1700,0),M+'white.png','FF000000'))      # the poster's own colour as a soft glow behind it (poster_glow), not the picture enlarged (owner, build 1098)
 # A home-button phone's screen is 170 units shorter and the card stands at its foot: poster, title and year are drawn smaller there, so the card does not cover the year.
 smaller='<animation effect="zoom" start="100" end="%d" center="%d,%d" time="0" condition="String.IsEqual(Skin.AspectRatio,9:16)">Conditional</animation>'%(SHORT_POSTER,W//2,POSTER_Y)
 return (p.image(0,0,W,H,M+'white.png','FF000000')+wash+('' if p.ON_PC else '<control type="group">'+smaller)+
  p.image(px,POSTER_Y,POSTER_W,POSTER_H,M+'white.png',p.SURFACE2,diffuse=M+'poster_mask.png')+
  p.image(px,POSTER_Y,POSTER_W,POSTER_H,'$INFO[Window().Property(poster)]','FFFFFFFF','<visible>%s + String.IsEmpty(Window().Property(poster.fit))</visible>'%has('poster'),'>scale',M+'poster_mask.png',background=True)+
  # A channel's logo is shown whole, never cut to a poster's shape (board v1.5/mobile-17).
  p.image(px+40,POSTER_Y+120,POSTER_W-80,POSTER_H-240,'$INFO[Window().Property(poster)]','FFFFFFFF','<visible>%s</visible>'%has('poster.fit'),'>keep',background=True)+
  p.label(cx,POSTER_Y+POSTER_H+30,cw,70,'[B]%s[/B]'%P('title'),'p_h2','FFFFFFFF','center','<scroll>false</scroll>')+
  p.label(cx,POSTER_Y+POSTER_H+100,cw,50,P('sub'),'p_foot',p.GREY,'center','<scroll>false</scroll>')+('' if p.ON_PC else '</control>'))

WATCH_GET='IOSWatchGet.xml';WATCH_STREAM,WATCH_DOWNLOAD,WATCH_CANCEL=9821,9822,9811
def watch_get_sheet(p):
 """IOSWatchGet.xml: "How would you like to get it?" (owner-approved board 1, 2026-12-08). The quality picker's own page and card position; the card holds Stream (the white
 primary capsule), Download (dark) and Cancel, and a foot line that says whether the sources are still being found ("Finding sources..." with a spinner, then "12 sources ready" with
 a tick). watch_get.props fills Window().Property(...): title, sub, poster, head, hint, foot, foot_state (busy | ready)."""
 M=p.MEDIA;W=p.WIDTH;H=p.HEIGHT
 P=lambda k:'$INFO[Window().Property(%s)]'%k;is_=lambda k,v:'String.IsEqual(Window().Property(%s),%s)'%(k,v)
 vis=lambda live:'<visible>%s</visible>'%live
 cx=48;cw=W-2*cx;pad=55;gap=34;bh=219;bottom=CARD_BOTTOM;cap=219;bt=137
 top_pad=51;sub_y=top_pad+62;grid_y=sub_y+36+52;btn_y=grid_y+2*bh+gap+41;end=btn_y+bt;foot_y=end+45;ch=foot_y+46+pad      # the picker's own numbers: the card is the same size
 def capsule(ident,row,fill,ink,label,glyph,nav):
  y=grid_y+row*(bh+gap);w=cw-2*pad
  return (p.image(pad,y,w,cap,M+'pill_246.png',fill,border=cap//2)+
   '<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label></label><texturefocus border="%d" colordiffuse="33808080">%spill_246.png</texturefocus><texturenofocus />%s</control>'%(ident,pad,y,w,cap,cap//2,M,nav)+
   '<control type="grouplist"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><orientation>horizontal</orientation><align>center</align><itemgap>30</itemgap><usecontrolcoords>true</usecontrolcoords>'%(pad,y,w,cap)+
   p.icon(0,(cap-60)//2,60,glyph,ink)+
   '<control type="label"><width>auto</width><height>%d</height><font>p_h2</font><textcolor>%s</textcolor><aligny>center</aligny><scroll>false</scroll><label>[B]%s[/B]</label></control></control>'%(cap,ink,label))
 foot=''   # owner, 2026-12-14: the get-it page is static (no loader, no "Finding sources…" line, Stream and Download both ready at once); the quality sheet that follows shows the searching state
 body=(p.image(0,0,cw,ch,M+'qc_card.png','F52C2C2E',border=96)+
  p.label(pad,top_pad,cw-2*pad,62,'[B]%s[/B]'%P('head'),'p_sub',p.WHITE,'center','<scroll>false</scroll>')+
  p.label(16,sub_y,cw-32,40,P('hint'),'p_foot',p.GREY,'center','<scroll>false</scroll>')+
  capsule(WATCH_STREAM,0,'FFFFFFFF','FF000000','Stream',M+'play.png','<ondown>%d</ondown>'%WATCH_DOWNLOAD)+
  capsule(WATCH_DOWNLOAD,1,p.SURFACE,'FFFFFFFF','Download',p.ICONS+'download.png','<onup>%d</onup><ondown>%d</ondown>'%(WATCH_STREAM,WATCH_CANCEL))+
  p.image(pad,btn_y,cw-2*pad,bt,M+'qc_btn.png',p.SURFACE,border=bt//2)+
  p.label(pad,btn_y,cw-2*pad,bt,'[B]Cancel[/B]','p_h3',p.WHITE,'center','<scroll>false</scroll>')+
  '<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>137</height><texturefocus border="68" colordiffuse="1AFFFFFF">%sqc_btn.png</texturefocus><texturenofocus /><onup>%d</onup></control>'%(WATCH_CANCEL,pad,btn_y,cw-2*pad,M,WATCH_DOWNLOAD)+foot)
 anim='<animation effect="fade" start="0" end="100" time="200">WindowOpen</animation><animation effect="fade" start="100" end="0" time="160" condition="String.IsEmpty(Window.Property(instant))">WindowClose</animation>'
 outside='<control type="button" id="9812"><left>0</left><top>0</top><width>%d</width><height>%d</height><texturefocus /><texturenofocus /></control>'%(W,H)
 card='<control type="group"><left>%d</left>%s<width>%d</width><height>%d</height>%s</control>'%(cx,p.at_foot(ch,bottom),cw,ch,body)
 return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- Kodi-iOS: How would you like to get it? (board 1, 2026-12-08) -->\n<window type="dialog"><defaultcontrol always="true">%d</defaultcontrol><controls>'
  '<control type="group">%s%s%s%s</control></controls></window>\n')%(WATCH_STREAM,anim,quality_backdrop(p),outside,card)

def foot_card(p,key='msg',first=9821,count=4,unseen_ids=(9841,9842),red_words=False):
 """A card at the foot that says something: `key`.h (heading), .b (text), .logo (a service's own logo above the heading, board v1.5/mobile-17), .n buttons named .b1 to .bN (ids from `first`;
 the first is white; with `red_words` the one whose number is in `key`.red has red words, as id + 10 times `count`). What it says stands on its buttons and the card is as high as its words (as confirm_dialog): the two
 unseen controls are copies of the heading and the text, one line high, whose pages are the lines."""
 M=p.MEDIA;W=p.WIDTH;H=p.HEIGHT;cx=48;cw=W-2*cx;pad=55;bt=137;step=bt+24;bottom=CARD_BOTTOM;x=cx+pad;w=cw-2*pad;last=H-bottom-pad-bt
 K=lambda k:'Window().Property(%s.%s)'%(key,k);P=lambda k:'$INFO[%s]'%K(k);has=lambda k:'!String.IsEmpty(%s)'%K(k);HEAD_ID,TEXT_ID=unseen_ids
 lines=lambda i,n:'Integer.IsGreaterOrEqual(Container(%d).NumPages,%d)'%(i,n);over=lambda n:'Integer.IsGreaterOrEqual(%s,%d)'%(K('n'),n)
 up=lambda by,cond:'<animation effect="slide" end="0,-%d" time="0" condition="%s">Conditional</animation>'%(by,cond)
 head=56;line=43;most=7;mark=150;HH=1800;foot_y=HH-pad-bt-34      # foot_y: the lowest line's foot over one button
 lift=''.join(up(step,over(n)) for n in range(2,count+1));grow=''.join(up(line,lines(TEXT_ID,n)) for n in range(2,most+1))
 unseen=lambda ident,font,height,label:('<control type="textbox" id="%d"><left>%d</left><top>0</top><width>%d</width><height>%d</height><font>%s</font><textcolor>00FFFFFF</textcolor><align>center</align>'
  '<label>%s</label></control>'%(ident,pad,w,height,font,label))
 said=('<control type="group">%s'%(lift+grow)+
  '<control type="textbox"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><font>p_foot</font><textcolor>%s</textcolor><align>center</align>'
  '<autoscroll delay="4000" time="2000" repeat="6000">true</autoscroll><label>%s</label></control>'%(pad,foot_y-line,w,most*line+8,p.GREY,P('b'))+
  '<control type="group">%s'%up(head-4,lines(HEAD_ID,2))+
   '<control type="textbox"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><font>p_sub</font><textcolor>%s</textcolor><align>center</align><label>[B]%s[/B]</label></control>'%(pad,foot_y-line-14-head,w,2*head,p.WHITE,P('h'))+
   '<control type="image"><left>%d</left><top>%d</top><width>112</width><height>112</height><aspectratio>keep</aspectratio><texture>%s</texture><visible>%s</visible></control></control></control>'
   %(pad+(w-112)//2,foot_y-line-14-head-mark+8,P('logo'),has('logo')))
 xml=('<control type="group"><left>%d</left><top>%d</top><width>%d</width><height>%d</height>'%(cx,H-bottom-HH,cw,HH)+
  grown_card(p,cw,HH,pad+head+14+line+34+bt+pad,[(mark,has('logo')),(head-4,lines(HEAD_ID,2))]+[(line,lines(TEXT_ID,n)) for n in range(2,most+1)]+[(step,over(n)) for n in range(2,count+1)])+
  unseen(HEAD_ID,'p_sub',70,'[B]%s[/B]'%P('h'))+unseen(TEXT_ID,'p_foot',62,P('b'))+said+'</control>')
 for k in range(1,count+1):
  ident=first+k-1;fill='FFFFFFFF' if k==1 else p.SURFACE;red='String.IsEqual(%s,%d)'%(K('red'),k)
  looks=[(('FF000000' if k==1 else p.WHITE),'!'+red,0),(RED,red,count)] if red_words else [(('FF000000' if k==1 else p.WHITE),'',0)]
  for ink,cond,shift in looks:
   xml+=('<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><font>p_h3</font><label>[B]%s[/B]</label><textcolor>%s</textcolor><focusedcolor>%s</focusedcolor>'
    '<align>center</align><aligny>center</aligny><texturefocus border="68" colordiffuse="%s">%sqc_btn.png</texturefocus><texturenofocus border="68" colordiffuse="%s">%sqc_btn.png</texturenofocus>'
    '<onup>%d</onup><ondown>%d</ondown><visible>%s</visible>%s</control>')%(ident+shift*10,x,last,w,bt,P('b%d'%k),ink,ink,fill,M,fill,M,max(first,ident-1),min(first+count-1,ident+1),has('b%d'%k)+(' + '+cond if cond else ''),
     ''.join('<animation effect="slide" start="0,0" end="0,-%d" time="0" condition="String.IsEqual(%s,%d)">Conditional</animation>'%((n-k)*step,K('n'),n) for n in range(k+1,count+1)))
 return xml

def quality_messages(p):
 """The quality card saying something (approved board v1.5/mobile-02-quality-hosted): a heading, a few lines and up to four buttons, or a list of debrid services. The same card at
 the foot; only the words and buttons change. Properties: stream_quality.Sheet.message / service_list. The card grows with its buttons, so they are placed from the bottom and slid up."""
 M=p.MEDIA;W=p.WIDTH;H=p.HEIGHT;cx=48;cw=W-2*cx;pad=55;bt=137;step=bt+24;bottom=CARD_BOTTOM
 P=lambda k:'$INFO[Window().Property(%s)]'%k;has=lambda k:'!String.IsEmpty(Window().Property(%s))'%k;no=lambda k:'String.IsEmpty(Window().Property(%s))'%k
 is_=lambda k,v:'String.IsEqual(Window().Property(%s),%s)'%(k,v)
 x=cx+pad;w=cw-2*pad;last=H-bottom-pad-bt      # the lowest button's top
 def backdrop(height,head_h,body_h,cond):
  top=H-bottom-height
  return ('<control type="group"><visible>%s</visible>'%cond+p.image(cx,top,cw,height,M+'qc_card.png','F52C2C2E',border=96)+
   '<control type="textbox"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><font>p_sub</font><textcolor>%s</textcolor><align>center</align><label>[B]%s[/B]</label></control>'%(x,top+51,w,head_h,p.WHITE,P('msg.h'))+
   '<control type="textbox"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><font>p_foot</font><textcolor>%s</textcolor><align>center</align><label>%s</label></control></control>'%(x,top+51+head_h+10,w,body_h,p.GREY,P('msg.b')))
 def button(ident,y,label,shown,colour,text,up,down,moves=''):
  return ('<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><font>p_h3</font><label>[B]%s[/B]</label><textcolor>%s</textcolor><focusedcolor>%s</focusedcolor>'
   '<align>center</align><aligny>center</aligny><texturefocus border="68" colordiffuse="%s">%sqc_btn.png</texturefocus><texturenofocus border="68" colordiffuse="%s">%sqc_btn.png</texturenofocus>'
   '<onup>%d</onup><ondown>%d</ondown><visible>%s</visible>%s</control>')%(ident,x,y,w,bt,label,text,text,colour,M,colour,M,up,down,shown,moves)
 slide=lambda places,cond:'<animation effect="slide" start="0,0" end="0,-%d" time="0" condition="%s">Conditional</animation>'%(places*step,cond)
 text=foot_card(p)
 rows_n={1:no('msg.r2'),2:has('msg.r2')+' + '+no('msg.r3'),3:has('msg.r3')};listing=''
 for count,cond in rows_n.items():
  listing+=backdrop(51+70+10+60+30+(count+1)*step-24+pad,70,60,cond)
 for k in (1,2,3):
  key='msg.r%d'%k;ident=9830+k;y=last-step
  moves=''.join(slide(count-k,rows_n[count]) for count in range(k+1,4))
  listing+=button(ident,y,'',has(key),p.SURFACE,p.WHITE,max(9831,ident-1),ident+1 if k<3 else 9835,moves)
  listing+=('<control type="group"><visible>%s</visible>%s'%(has(key),moves)+
   '<control type="image"><left>%d</left><top>%d</top><width>80</width><height>80</height><aspectratio>keep</aspectratio><texture>%s</texture></control>'%(x+30,y+28,P(key+'.logo'))+
   p.label(x+140,y+20,w-170,56,'[B]%s[/B]'%P(key),'p_h3',p.WHITE,'left','<scroll>false</scroll>')+
   p.label(x+140,y+76,w-170,44,P(key+'.sub'),'p_foot',p.GREY,'left','<scroll>false</scroll>')+'</control>')
 listing+=button(9835,last,P('msg.b1'),has('msg.b1'),p.SURFACE,p.WHITE,9831,9831)
 return '<control type="group"><visible>%s</visible>%s</control><control type="group"><visible>%s</visible>%s</control>'%(is_('msg','text'),text,is_('msg','list'),listing)

def stream_quality_sheet(p):
 """IOSStreamQuality.xml: the quality card of the approved mockup (docs/design/quality-picker-v2-mockups.html boards G, J, K; DEC-102), measured from its CSS at 3.42 units per mockup px
 (the mockup phone is 316 px wide, this window 1080 units). The title's own poster, name, year and length sit dimmed behind a card at the foot: "Tap a quality to play", "Best fit is
 highlighted", four boxes in fixed places (slots 1-4 = 9801-9804: 4K, 1080p / 720p, SD), a full-width Cancel (9811) and the footer "Always pick for me". The best fit has a green outline, a
 soft green fill and a BEST FIT pill centred on its top edge; a quality nothing was found for stays in place at 35% ("Not found"). Once one is tapped its box shows a spinner and "Opening...",
 the others dim to 30%, the sub line says "Opening 1080p...", Cancel turns red and the footer goes (the card is then shorter, as in G2). stream_quality.props fills Window().Property(...)."""
 M=p.MEDIA;W=p.WIDTH;H=p.HEIGHT
 P=lambda k:'$INFO[Window().Property(%s)]'%k;has=lambda k:'!String.IsEmpty(Window().Property(%s))'%k;no=lambda k:'String.IsEmpty(Window().Property(%s))'%k
 is_=lambda k,v:'String.IsEqual(Window().Property(%s),%s)'%(k,v)
 vis=lambda live:'<visible>%s</visible>'%live
 LOADER_DELAY=1500      # ms before the loader appears
 GREEN='FF30D158';DIM_OFF='A62C2C2E';DIM_BUSY='B32C2C2E'      # opacity .35 and .30 of a box over the card, as the mockup's .gt.off / .gt.dm
 cx=48;cw=W-2*cx;pad=55;gap=34;bw=(cw-2*pad-gap)//2;bh=219;bottom=CARD_BOTTOM;bt=137
 def card(busy):
  top_pad=62 if busy else 51;h4_y=top_pad;sub_y=h4_y+62;grid_y=sub_y+36+(60 if busy else 52);btn_y=grid_y+2*bh+gap+41;end=btn_y+bt
  foot_y=end+45;ch=(end if busy else foot_y+46)+pad
  def box(n):
   x=pad+(n-1)%2*(bw+gap);y=grid_y+(n-1)//2*(bh+gap);q='q.%d.'%n;best=is_(q+'kind','best');on=has(q+'on');off=has(q+'off')
   out=p.image(x,y,bw,bh,M+'qc_box.png',p.SURFACE,border=62)
   out+=p.image(x,y,bw,bh,M+'qc_box.png','2930D158',vis(best),border=62)+p.image(x,y,bw,bh,M+'qc_box_line.png',GREEN,vis(best),border=62)
   if busy:
    tw=(97,190,170,90)[n-1];sx=x+(bw-(50+25+tw))//2        # the spinner, a gap of 9 px and the name, centred as one (name widths are the quality names at this font)
    out+=p.label(x,y+40,bw,70,'[B]%s[/B]'%P(q+'label'),'p_h2',p.WHITE,'center','<scroll>false</scroll>'+vis(no(q+'on')))
    # The loader only appears when opening takes a moment (owner: "depending on speed we may not need a loader circle"): after LOADER_DELAY ms it fades in and the name slides over to make room.
    out+=p.label(x,y+40,bw,70,'[B]%s[/B]'%P(q+'label'),'p_h2',p.WHITE,'center','<scroll>false</scroll>'+vis(on)+
                 '<animation type="Visible" effect="slide" start="0,0" end="37,0" delay="%d" time="250" tween="cubic" easing="out">Visible</animation>'%LOADER_DELAY)
    out+=p.label(x,y+120,bw,46,P(q+'size'),'p_foot',p.GREY,'center','<scroll>false</scroll>'+vis(no(q+'on')))
    out+=p.label(x,y+120,bw,46,P('busy_word'),'p_foot','FFFFFFFF','center','<scroll>false</scroll>'+vis(on))
    out+=('<control type="group"><left>0</left><top>0</top>%s<animation type="Visible" effect="fade" start="0" end="100" delay="%d" time="250">Visible</animation>'
          '<control type="image"><left>%d</left><top>%d</top><width>50</width><height>50</height><texture colordiffuse="40FFFFFF">%sqc_track.png</texture></control>'
          '<control type="image"><left>%d</left><top>%d</top><width>50</width><height>50</height><texture colordiffuse="FF0A84FF">%sqc_arc.png</texture>'
          '<animation effect="rotate" end="-360" center="auto" time="900" tween="linear" loop="true" reversible="false" condition="true">Conditional</animation></control></control>')%(vis(on),LOADER_DELAY,sx,y+40+10,M,sx,y+40+10,M)   # a thick blue arc turning on a faint ring
    out+=p.image(x,y,bw,bh,M+'qc_box.png',DIM_BUSY,vis(no(q+'on')),border=62)
   else:
    seeds=has(q+'seeders')      # a source that is not stored: its live seeder count under the size, green / amber / red (docs/design/quality-seeders-mockups.html); the other lines move up to make room
    out+=p.label(x,y+40,bw,70,'[B]%s[/B]'%P(q+'label'),'p_h2',p.WHITE,'center','<scroll>false</scroll>'+vis(no(q+'seeders')))
    out+=p.label(x,y+120,bw,46,P(q+'size'),'p_foot',p.GREY,'center','<scroll>false</scroll>'+vis(no(q+'seeders')))
    out+=p.label(x,y+22,bw,70,'[B]%s[/B]'%P(q+'label'),'p_h2',p.WHITE,'center','<scroll>false</scroll>'+vis(seeds))
    out+=p.label(x,y+96,bw,46,P(q+'size'),'p_foot',p.GREY,'center','<scroll>false</scroll>'+vis(seeds))
    for tone,color in (('hi',GREEN),('mid','FFFF9F0A'),('lo','FFFF453A')):
     out+=p.label(x,y+148,bw,46,P(q+'seeders'),'p_foot_b',color,'center','<scroll>false</scroll>'+vis(is_(q+'tone',tone)+' + '+seeds))
    out+=p.image(x,y,bw,bh,M+'qc_box.png',DIM_OFF,vis(off),border=62)
   if True:
    pill=has(q+'tag')+' + '+best
    out+=(p.image(x+(bw-200)//2,y-27,200,54,M+'qc_tag.png',GREEN,vis(pill),border=27)+
          p.label(x+(bw-200)//2,y-27,200,54,'[B]%s[/B]'%P(q+'tag'),'p_foot_b','FF000000','center','<scroll>false</scroll>'+vis(pill)))
    # A quality that did not play on the TV (airplay_failed) wears an orange tag instead of the green BEST FIT, wide enough for its words.
    warn=has(q+'tag')+' + '+is_(q+'kind','warn')
    out+=(p.image(x+(bw-300)//2,y-27,300,54,M+'qc_tag.png','FFFF9F0A',vis(warn),border=27)+
          p.label(x+(bw-300)//2,y-27,300,54,'[B]%s[/B]'%P(q+'tag'),'p_foot_b','FF000000','center','<scroll>false</scroll>'+vis(warn)))
   if not busy:
    nav={1:'<onright>9802</onright><ondown>9803</ondown><onup>9811</onup>',2:'<onleft>9801</onleft><ondown>9804</ondown><onup>9811</onup>',
         3:'<onright>9804</onright><onup>9801</onup><ondown>9811</ondown>',4:'<onleft>9803</onleft><onup>9802</onup><ondown>9811</ondown>'}[n]
    out+=('<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><texturefocus border="62" colordiffuse="1AFFFFFF">%sqc_box.png</texturefocus><texturenofocus />%s</control>'
          %(9800+n,x,y,bw,bh,M,nav))
   return out
  body=(p.image(0,0,cw,ch,M+'qc_card.png','F52C2C2E',border=96)+
   p.label(pad,h4_y,cw-2*pad,62,'[B]%s[/B]'%P('head'),'p_sub',p.WHITE,'center','<scroll>false</scroll>')+
   p.label(16,sub_y,cw-32,40,P('hint'),'p_foot',p.GREY,'center','<scroll>false</scroll>')+
   ''.join(box(n) for n in (1,2,3,4))+
   p.image(pad,btn_y,cw-2*pad,bt,M+'qc_btn.png','24FF453A' if busy else p.SURFACE,border=bt//2)+
   p.label(pad,btn_y,cw-2*pad,bt,'[B]Cancel[/B]','p_h3','FFFF453A' if busy else p.WHITE,'center','<scroll>false</scroll>')+
   '<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>137</height><texturefocus border="68" colordiffuse="1AFFFFFF">%sqc_btn.png</texturefocus><texturenofocus /><onup>9803</onup><ondown>9814</ondown></control>'%(9813 if busy else 9811,pad,btn_y,cw-2*pad,M))   # one Cancel per state: ids stay unique (9813 while opening)
  if not busy:
   body+=p.label(pad,foot_y,cw-2*pad,46,P('note'),'p_foot',p.GREY,'center','<scroll>false</scroll>')
   # Download: the foot reads "Saves to Premiumize cloud · Change" and a tap on it opens Where downloads go (stream_quality.CHANGE, Version 1.1)
   body+='<control type="button" id="9814"><left>%d</left><top>%d</top><width>%d</width><height>46</height><texturefocus border="23" colordiffuse="1AFFFFFF">%sqc_btn.png</texturefocus><texturenofocus /><onup>9811</onup><visible>%s</visible></control>'%(pad,foot_y,cw-2*pad,M,has('save'))
  return ('<control type="group"><left>%d</left>%s<width>%d</width><height>%d</height>%s%s</control>'%(cx,p.at_foot(ch,bottom),cw,ch,vis((has('busy') if busy else no('busy'))+' + '+no('msg')),body))
 anim='<animation effect="fade" start="100" end="0" time="160">WindowClose</animation>'      # no fade-in: the page behind (the show page, or the held get-it page) must not show through while the card arrives (owner, build 1098)
 # The page behind the card (watch-and-live-now-redesign mockups, 2026-12-08: the dimming is gone, so Stream and the picker share one page): the title's own poster, its name and the year, at full brightness.
 page=quality_backdrop(p)
 outside='<control type="button" id="9812"><left>0</left><top>0</top><width>%d</width><height>%d</height><texturefocus /><texturenofocus /></control>'%(W,H)
 return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- Kodi-iOS: quality picker card (boards G, J, K; DEC-102) -->\n<window type="dialog"><defaultcontrol always="true">9801</defaultcontrol><controls>'
  '<control type="group">%s%s%s%s%s%s</control></controls></window>\n')%(anim,page,outside,card(False),card(True),p.foot(quality_messages(p)))

def season_ready_sheet(p):
 """IOSSeasonReady.xml (season-pack board D round 2): the season, three numbers (episodes, quality, size), up to four
 episodes (number, name, an orange tag for a lower quality, size), "N more", one line on what was not in the quality,
 Download All (9730) and Cancel (9731). season_sheet.confirm_ready fills Window().Property(...)."""
 M=p.MEDIA;S=p.SIDE;W=p.WIDTH;w=W-2*S;gap=22;sw=(w-2*gap)//3;sh=150;rh=104
 P=lambda k:'$INFO[Window().Property(%s)]'%k;has=lambda k:'!String.IsEmpty(Window().Property(%s))'%k
 st_y=280;list_y=st_y+sh+34;rows_h=4*rh+rh;warn_y=list_y+rows_h+24;btn_y=warn_y+170;h=btn_y+140+20+118+60
 stats=''.join(p.image(S+i*(sw+gap),st_y,sw,sh,M+'round.png',p.SURFACE2,border=32)+
  p.label(S+i*(sw+gap)+30,st_y+22,sw-40,70,P(k),'p_h2',p.WHITE,'left','<scroll>false</scroll>')+
  p.label(S+i*(sw+gap)+30,st_y+90,sw-40,44,t,'p_foot',p.GREY,'left') for i,(k,t) in enumerate((('count','episodes'),('quality','quality'),('total','total'))))
 rows=p.image(S,list_y,w,rows_h,M+'round.png',p.SURFACE2,border=32)
 for n in range(1,5):
  y=list_y+(n-1)*rh;low=has('row.%d.low'%n)
  rows+=('<control type="group"><visible>%s</visible>'%has('row.%d.name'%n)+
   (p.image(S+110,y,w-110,2,M+'white.png',p.SEP) if n>1 else '')+
   p.label(S+20,y,70,rh,P('row.%d.no'%n),'p_foot_b',p.GREY,'right')+
   p.label(S+110,y,w-110-340,rh,P('row.%d.name'%n),'p_body',p.WHITE,'left','<scroll>false</scroll>')+
   '<control type="group"><visible>%s</visible>'%low+p.image(S+w-330,y+(rh-50)//2,120,50,M+'tag_line.png','FFFF9F0A',border=16)+
   p.label(S+w-330,y,120,rh,P('row.%d.low'%n),'p_cap','FFFF9F0A','center')+'</control>'+
   p.label(S+w-200,y,170,rh,P('row.%d.size'%n),'p_foot',p.GREY,'right')+'</control>')
 # Board F: the row opens every episode (season_sheet.show_episodes).
 rows+=('<control type="group"><visible>%s</visible>'%has('more')+p.image(S+110,list_y+4*rh,w-110,2,M+'white.png',p.SEP)+
  p.label(S+110,list_y+4*rh,w-200,rh,P('more'),'p_body',p.ACCENT,'left')+
  p.icon(S+w-70,list_y+4*rh+(rh-40)//2,40,'chevron-right.png',p.GREY)+
  '<control type="button" id="9732"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><texturefocus colordiffuse="14FFFFFF">%swhite.png</texturefocus><texturenofocus />'
  '<onup>9730</onup><ondown>9730</ondown></control>'%(S,list_y+4*rh,w,rh,M)+'</control>')
 warn=(p.label(S+6,warn_y,40,56,'!','p_foot_b','FFFF9F0A','left','<visible>!%s</visible>'%has('ok'))+
  p.icon(S+6,warn_y+12,30,'check.png','FF30D158','<visible>%s</visible>'%has('ok'))+
  '<control type="textbox"><left>%d</left><top>%d</top><width>%d</width><height>156</height><font>p_foot</font><textcolor>%s</textcolor><label>%s</label></control>'%(S+52,warn_y,w-58,p.GREY,P('warn')))
 body=(_header(p,P('title'),P('sub'))+stats+rows+warn+
  _white_button(p,9730,S,btn_y,w,P('button'),'<ondown>9731</ondown>')+_text_button(p,9731,S,btn_y+150,w,'Cancel','<onup>9730</onup>'))
 return _sheet(p,SEASON_READY,'Build Season ready sheet (board D)',9730,h,body)

SEASON_EPISODES='IOSSeasonEpisodes.xml'
def season_episodes_sheet(p):
 """IOSSeasonEpisodes.xml (season-pack board F): every episode of the ready sheet. A blue back link (9742), the title
 and line under it, three filter buttons (9745-9747: All, Lower, Not found; the chosen one filled), a list (9740) of
 two-line rows (number, name, an orange tag when only found lower or a grey 'Left out', the size; the version's
 details under it) and Download All (9741). season_sheet.show_episodes fills it."""
 M=p.MEDIA;S=p.SIDE;W=p.WIDTH;w=W-2*S;rh=150
 P=lambda k:'$INFO[Window().Property(%s)]'%k;LP=lambda k:'$INFO[ListItem.Property(%s)]'%k
 lhas=lambda k:'!String.IsEmpty(ListItem.Property(%s))'%k
 h=p.HEIGHT-120;seg_y=330;list_y=seg_y+130;btn_y=h-140-60;list_h=btn_y-list_y-30
 back=('<control type="button" id="9742"><left>%d</left><top>60</top><width>420</width><height>100</height><label>%s</label><font>p_btn</font>'
  '<textcolor>%s</textcolor><focusedcolor>FF64D2FF</focusedcolor><align>left</align><aligny>center</aligny><textoffsetx>0</textoffsetx>'
  '<texturefocus /><texturenofocus /><ondown>9745</ondown></control>')%(S,P('back'),p.ACCENT)
 head=(p.label(S,160,w,80,P('title'),'p_h2',p.WHITE,'left','<scroll>false</scroll>')+
  p.label(S,238,w,56,P('sub'),'p_foot',p.GREY,'left','<scroll>false</scroll>'))
 seg_w=(w-12)//3
 seg=p.image(S,seg_y,w,96,M+'round.png',p.SURFACE2,border=24)
 for n,(key,_) in enumerate((('all',''),('lower',''),('gone',''))):
  x=S+6+n*seg_w;on='String.IsEqual(Window().Property(filter),%s)'%key
  seg+=(p.image(x,seg_y+6,seg_w,84,M+'round.png','FF636366','<visible>%s</visible>'%on,border=20)+
   '<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>84</height><label>%s</label><font>p_foot_b</font>'
   '<textcolor>%s</textcolor><focusedcolor>FFFFFFFF</focusedcolor><align>center</align><aligny>center</aligny>'
   '<texturefocus colordiffuse="14FFFFFF" border="20">%sround.png</texturefocus><texturenofocus />'
   '<onleft>%d</onleft><onright>%d</onright><onup>9742</onup><ondown>9740</ondown></control>')%(
   9745+n,x,seg_y+6,seg_w,P('f.'+key),p.GREY,M,9745+max(0,n-1),9745+min(2,n+1))
 def row(focused):
  return ((p.image(0,0,w,rh,M+'white.png','14FFFFFF') if focused else '')+
   p.image(110,0,w-110,2,M+'white.png',p.SEP)+
   p.label(20,22,70,60,LP('no'),'p_foot_b',p.GREY,'right')+
   p.label(110,18,w-110-330,64,'$INFO[ListItem.Label]','p_body',p.WHITE,'left','<scroll>false</scroll><visible>!%s</visible>'%lhas('gone'))+
   p.label(110,18,w-110-330,64,'$INFO[ListItem.Label]','p_body',p.GREY,'left','<scroll>false</scroll><visible>%s</visible>'%lhas('gone'))+
   '<control type="group"><visible>%s</visible>'%lhas('low')+p.image(w-320,25,120,50,M+'tag_line.png','FFFF9F0A',border=16)+
   p.label(w-320,25,120,50,LP('low'),'p_cap','FFFF9F0A','center')+'</control>'+
   '<control type="group"><visible>%s</visible>'%lhas('gone')+p.image(w-220,25,190,50,M+'tag_line.png','99EBEBF5',border=16)+
   p.label(w-220,25,190,50,'Left out','p_cap',p.GREY,'center')+'</control>'+
   p.label(w-200,18,170,64,LP('size'),'p_foot',p.GREY,'right')+
   p.label(110,82,w-150,52,LP('detail'),'p_cap',p.GREY,'left','<scroll>false</scroll>'))
 lst=(p.image(S,list_y,w,list_h,M+'round.png',p.SURFACE2,border=32)+
  '<control type="list" id="9740"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><orientation>vertical</orientation>'
  '<onup>9745</onup><ondown>9741</ondown><scrolltime tween="cubic" easing="out">300</scrolltime>'
  '<itemlayout height="%d">%s</itemlayout><focusedlayout height="%d">%s</focusedlayout></control>')%(S,list_y,w,list_h,rh,row(False),rh,row(True))
 body=back+head+seg+lst+_white_button(p,9741,S,btn_y,w,P('button'),'<onup>9740</onup>')
 return _sheet(p,SEASON_EPISODES,'Build Season every episode (board F)',9740,h,body)

FADE_H=170   # a list's foot fades over this much of its last row (owner, 2026-11-29: "it doesnt fade": 90 was too little to see on a phone)
SEASON_MENU='IOSSeasonMenu.xml';MENU_LIST=9760;MENU_DONE=9761;MENU_ROWS=7;MENU_STRIP=44
def season_menu_sheet(p):
 """IOSSeasonMenu.xml (owner-approved option A, 2026-11-28: "Season 3 ⌄" at the right of the Episodes heading): the show's seasons as a bottom sheet, first season at the top, the shown
 season ticked, a list (9760) that scrolls for a show with many seasons (One Pace has 38) and opens with the shown season in view. season_menu.py fills it: Window().Property(title) over
 the list's rows (Label, Property(on) for the shown season). A tap on a row picks it; Done or a tap outside closes."""
 M=p.MEDIA;S=p.SIDE;W=p.WIDTH;w=W-2*S;rh=124
 P=lambda k:'$INFO[Window().Property(%s)]'%k
 list_h=MENU_ROWS*rh;h=list_h+250+MENU_STRIP
 head=p.label(S,70,w,84,P('title'),'p_h3',p.WHITE,'center','<scroll>false</scroll>')
 done=('<control type="button" id="%d"><left>%d</left><top>79</top><width>240</width><height>72</height><label>Done</label><font>p_btn</font>'
  '<textcolor>%s</textcolor><focusedcolor>%s</focusedcolor><align>center</align><aligny>center</aligny>'
  '<texturefocus border="36" colordiffuse="FF636366">%sglass_72.png</texturefocus><texturenofocus border="36" colordiffuse="FF3A3A3C">%sglass_72.png</texturenofocus><onclick>Close</onclick></control>')%(MENU_DONE,W-S-240,p.ACCENT,p.ACCENT,M,M)
 def row(focused):
  return (p.image(30,rh-2,w-30,2,M+'white.png',p.SEP)+
   p.label(30,0,w-170,rh,'$INFO[ListItem.Label]','p_body',p.WHITE,'left','<scroll>false</scroll><visible>!String.IsEmpty(ListItem.Property(on))</visible>')+
   p.label(30,0,w-170,rh,'$INFO[ListItem.Label]','p_body',p.WHITE,'left','<scroll>false</scroll><visible>String.IsEmpty(ListItem.Property(on))</visible>')+
   p.label(w-330,0,230,rh,'$INFO[ListItem.Label2]','p_cap',p.GREY,'right','<scroll>false</scroll>')+
   p.image(w-90,(rh-44)//2,44,44,p.ICONS+'check.png',p.ACCENT,'<visible>!String.IsEmpty(ListItem.Property(on))</visible>','>keep'))
 lst=(p.image(S,170,w,list_h+MENU_STRIP,M+'round.png',p.SURFACE2,border=32)+
  '<control type="list" id="%d"><left>%d</left><top>170</top><width>%d</width><height>%d</height><orientation>vertical</orientation>'
  '<onup>%d</onup><scrolltime tween="cubic" easing="out">300</scrolltime>'
  '<itemlayout height="%d">%s</itemlayout><focusedlayout height="%d">%s</focusedlayout></control>')%(MENU_LIST,S,w,list_h,MENU_DONE,rh,row(False),rh,row(True))
 # Owner (build 812): "some people may not scroll down and miss seasons": while more rows are below, the list's bottom edge fades into the sheet and a small chevron says there is more.
 more='<visible>Container(%d).HasNext</visible>'%MENU_LIST
 lst+=(p.image(S,170+list_h-FADE_H,w,FADE_H,M+'fade_tint.png',p.SURFACE2,more,border=0)+p.icon(S+(w-44)//2,170+list_h,44,'chevron-down.png',p.GREY,more))
 scrim=('<control type="button" id="9099"><left>0</left><top>0</top><width>%d</width>%s<texturefocus /><texturenofocus /><onclick>Close</onclick></control>')%(W,'<height>%d</height>'%(p.HEIGHT-h) if p.ON_PC else '<bottom>%d</bottom>'%h)
 return _sheet(p,SEASON_MENU,'Season selector menu (option A)',MENU_LIST,h,head+done+lst).replace('<control type="group"><left>0</left>'+p.at_foot(h),scrim+'<control type="group"><left>0</left>'+p.at_foot(h),1)

BELL_SHEET='IOSBellSheet.xml';BELL_WAITING='IOSBellWaiting.xml';BELL_LIST=9770;BELL_ALERT=9771;BELL_AUTO=9772;BELL_DONE=9773;BELL_OUT=9774;BELL_ROWS=4;BELL_OUT_ROW=124
def bell_name(mode,out=0,rows=4):
 """The bell sheet's window for what is to come (mode 'list' with 1 to 4 rows, 'wait' or 'none') and how many episodes are out (0 to 2): the cards fit their rows, so there is one window each."""
 rows=min(max(rows,1),BELL_ROWS)
 if mode=='list':return BELL_SHEET if (rows,out)==(BELL_ROWS,0) else 'IOSBellList%d%d.xml'%(rows,out)
 return BELL_WAITING if (mode,out)==('wait',0) else 'IOSBell%s%d.xml'%(mode.title(),out)
BELL_VARIANTS=[(bell_name('list',o,r),'list',o,r) for o in (0,1,2) for r in range(1,BELL_ROWS+1)]+[(bell_name(m,o),m,o,BELL_ROWS) for m,o in (('wait',0),)+tuple((m,o) for o in (1,2) for m in ('wait','none'))]
def bell_sheet(p,waiting=False,out=0,mode=None,rows=BELL_ROWS):
 """IOSBellSheet.xml (owner-approved mockup docs/design/anticipated-bell-mockups.html, 2026-11-29): the bell's sheet. The show's name, "Upcoming episodes", Done; COMING UP: the next
 episodes as rows (a date block, "Season 3 · Episode 1", the weekday and title, a chip "in 6 days") in a list (9770) that scrolls with a fade and a chevron while more are below; TRACK THIS
 SHOW: two switch rows, Alert me (9771) and Add to downloads automatically (9772). waiting=True is IOSBellWaiting.xml (docs/design/season-announced-mockups.html, approved 2026-11-29):
 a season is announced but no date or episode is out, so COMING UP holds one card (title and body from the window properties waittitle, waitbody) and the sheet is shorter.
 out (1 or 2) adds OUT NOW above it (docs/design/bell-watch-mockups.html, approved 2026-11-29): the episodes that came out, a list (9774) whose rows each have a Watch pill; mode 'none' has no COMING UP at all. anticipated_bell.py fills it: Window().Property(title|sub|alert|auto|rows), list items day, month, title, sub, chip, soon."""
 n_rows=min(max(rows,1),BELL_ROWS)
 M=p.MEDIA;S=p.SIDE;W=p.WIDTH;w=W-2*S;rh=132;lh=n_rows*rh
 P=lambda k:'$INFO[Window().Property(%s)]'%k;has=lambda k:'!String.IsEmpty(Window().Property(%s))'%k
 mode=mode or ('wait' if waiting else 'list');waiting=mode=='wait'
 y_title=64;y_out_head=250;STRIP=44 if n_rows==BELL_ROWS else 0;WAIT_H=300;orh=BELL_OUT_ROW   # the strip under a full list holds the chevron
 y_out=y_out_head+70;out_h=out*orh
 y_list_head=y_out+out_h+34 if out else y_out_head
 y_list=y_list_head+70
 y_track=(y_list+(WAIT_H if waiting else lh+STRIP)+34) if mode!='none' else y_list_head
 y_sw=y_track+70;sw_h=150
 h=y_sw+2*sw_h+90
 def switch(x,y,prop):
  tw,th,kd=112,56,46
  on='String.IsEqual(Window().Property(%s),on)'%prop;off='!%s'%on
  track=lambda c,col:p.image(x,y,tw,th,M+'pill_56.png',col,'<visible>%s</visible>'%c,border=28)
  knob=lambda c,kx:p.image(kx,y+(th-kd)//2,kd,kd,M+'avatar_s.png',p.WHITE,'<visible>%s</visible>'%c)
  return track(on,p.GREEN)+track(off,'FF39393D')+knob(on,x+tw-5-kd)+knob(off,x+5)
 head=(p.label(S,y_title,w,76,P('title'),'p_h3',p.WHITE,'center','<scroll>false</scroll>')+
  p.label(S,y_title+74,w,54,P('sub'),'p_foot',p.GREY,'center','<scroll>false</scroll>'))
 done=('<control type="button" id="%d"><left>%d</left><top>50</top><width>240</width><height>118</height><label>Done</label><font>p_btn</font>'
  '<textcolor>%s</textcolor><focusedcolor>FF64D2FF</focusedcolor><align>right</align><aligny>center</aligny><texturefocus /><texturenofocus /><onclick>Close</onclick></control>')%(BELL_DONE,W-S-240,p.ACCENT)
 sec=lambda y,text,cond='true':'<control type="group"><visible>%s</visible>'%cond+p.label(S+20,y,w,60,text,'p_cap',p.GREY,'left','<scroll>false</scroll>')+'</control>'
 def row(focused):
  return (p.image(150,rh-2,w-150,2,M+'white.png',p.SEP,'<visible>String.IsEmpty(ListItem.Property(last))</visible>')+   # no line under the last row
   p.label(10,18,120,64,'$INFO[ListItem.Property(day)]','p_h3',p.WHITE,'center','<scroll>false</scroll>')+
   p.label(10,76,120,40,'$INFO[ListItem.Property(month)]','p_cap',p.GREY,'center','<scroll>false</scroll>')+
   p.label(150,14,w-150-250,60,'$INFO[ListItem.Label]','p_foot_b',p.WHITE,'left','<scroll>false</scroll>')+
   p.label(150,70,w-150-250,50,'$INFO[ListItem.Property(sub)]','p_cap',p.GREY,'left','<scroll>false</scroll>')+
   p.surface(w-236,(rh-56)//2,210,56,'pill_56.png','3300A0FF',28,'<visible>String.IsEmpty(ListItem.Property(soon))</visible>')+
   p.surface(w-236,(rh-56)//2,210,56,'pill_56.png','3330D158',28,'<visible>!String.IsEmpty(ListItem.Property(soon))</visible>')+
   p.label(w-236,(rh-56)//2,210,56,'$INFO[ListItem.Property(chip)]','p_cap',p.ACCENT,'center','<scroll>false</scroll><visible>String.IsEmpty(ListItem.Property(soon))</visible>')+
   p.label(w-236,(rh-56)//2,210,56,'$INFO[ListItem.Property(chip)]','p_cap',p.GREEN,'center','<scroll>false</scroll><visible>!String.IsEmpty(ListItem.Property(soon))</visible>'))
 more='<visible>Container(%d).HasNext</visible>'%BELL_LIST
 lst=('<control type="group"><visible>%s</visible>'%has('rows')+p.image(S,y_list,w,lh+STRIP,M+'round.png',p.SURFACE2,border=32)+
  '<control type="list" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><orientation>vertical</orientation>'
  '<onup>%d</onup><ondown>%d</ondown><scrolltime tween="cubic" easing="out">300</scrolltime>'
  '<itemlayout height="%d">%s</itemlayout><focusedlayout height="%d">%s</focusedlayout></control>'%(BELL_LIST,S,y_list,w,lh,BELL_OUT if out else BELL_DONE,BELL_ALERT,rh,row(False),rh,row(True))+
  p.image(S,y_list+lh-FADE_H,w,FADE_H,M+'fade_tint.png',p.SURFACE2,more)+p.icon(S+(w-44)//2,y_list+lh,44,'chevron-down.png',p.GREY,more)+'</control>')
 wait=(p.image(S,y_list,w,WAIT_H,M+'round.png',p.SURFACE2,border=32)+
  p.image(S+30,y_list+(WAIT_H-120)//2,120,120,M+'round.png','29FFC93C',border=32)+p.icon(S+30+24,y_list+(WAIT_H-120)//2+24,72,'calendar.png',p.BELL_GOLD)+
  p.label(S+190,y_list+34,w-190-30,64,P('waittitle'),'p_foot_b',p.WHITE,'left','<scroll>false</scroll>')+
  p.textbox(S+190,y_list+104,w-190-30,170,P('waitbody'),'p_cap',p.GREY))
 def out_row(focused):
  return (p.image(30,orh-2,w-30,2,M+'white.png',p.SEP,'<visible>String.IsEmpty(ListItem.Property(last))</visible>')+
   p.label(30,12,w-30-230,58,'$INFO[ListItem.Label]','p_foot_b',p.WHITE,'left','<scroll>false</scroll>')+
   p.label(30,64,w-30-230,46,'$INFO[ListItem.Property(sub)]','p_cap',p.GREY,'left','<scroll>false</scroll>')+
   p.surface(w-200,(orh-60)//2,176,60,'pill_56.png',p.WHITE,30)+
   p.image(w-200+26,(orh-60)//2+17,26,26,M+'play.png','FF000000')+
   p.label(w-200+60,(orh-60)//2,110,60,'Watch','p_cap','FF000000','left','<scroll>false</scroll>'))
 out_list=(p.image(S,y_out,w,out_h,M+'round.png',p.SURFACE2,border=32)+
  '<control type="list" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><orientation>vertical</orientation>'
  '<onup>%d</onup><ondown>%d</ondown><scrolltime tween="cubic" easing="out">300</scrolltime>'
  '<itemlayout height="%d">%s</itemlayout><focusedlayout height="%d">%s</focusedlayout></control>'%(BELL_OUT,S,y_out,w,out_h,BELL_DONE,BELL_LIST if mode=='list' else BELL_ALERT,orh,out_row(False),orh,out_row(True)))
 def switch_row(i,y,ident,prop,title,detail,up,down):
  return (p.image(S,y,w,sw_h,M+'round.png',p.SURFACE2,border=32,extra='') if False else '')+(
   '<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label></label>'
   '<texturefocus /><texturenofocus /><onup>%d</onup><ondown>%d</ondown><onclick>noop</onclick></control>')%(ident,S,y,w,sw_h,up,down)+(
   p.label(S+30,y+18,w-230,60,title,'p_foot_b',p.WHITE,'left','<scroll>false</scroll>')+
   p.label(S+30,y+80,w-230,56,detail,'p_cap',p.GREY,'left','<scroll>false</scroll>')+switch(S+w-48-112,y+(sw_h-56)//2,prop))
 track_card=p.image(S,y_sw,w,2*sw_h,M+'round.png',p.SURFACE2,border=32)
 switch_rows=(switch_row(0,y_sw,BELL_ALERT,'alert','Alert me','We will tell you when a date or episode appears' if waiting else 'A notification when an episode comes out',(BELL_LIST if mode=='list' else BELL_OUT if out else BELL_DONE),BELL_AUTO)+
       p.image(S+30,y_sw+sw_h-1,w-30,2,M+'white.png',p.SEP)+
       switch_row(1,y_sw+sw_h,BELL_AUTO,'auto','Add to downloads automatically','New episodes download when they are out',BELL_ALERT,BELL_ALERT))
 body=head+done+(sec(y_out_head+10,'OUT NOW')+out_list if out else '')+(sec(y_list_head+10,'COMING UP',has('rows')) if mode=='list' else sec(y_list_head+10,'COMING UP') if waiting else '')+(wait if waiting else lst if mode=='list' else '')+sec(y_track,'TRACK THIS SHOW')+track_card+switch_rows
 return _sheet(p,bell_name(mode,out,n_rows),'The bell: %s (%d rows), %d out'%(mode,n_rows,out),BELL_ALERT,h,body)

# Build 192 (quick wins): Kodi's toasts and volume bar as iOS banners instead of Fuse's corner pill. The controls'
# Info (Custom_1193) is the episode card of board 08 (info_card). Kodi fills 400/401/402 (icon, heading, text) and
# moves 933 (volume); they stay, hidden, and the banner reads their labels.
NOTIFY='DialogNotification.xml';VOLUME='DialogVolumeBar.xml';INFO_WAIT='Custom_1193_VideoOSDInfo.xml'
def banner(marker,x,y,w,h,inner,extra=''):
 media='special://skin/extras/portrait/'
 return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- %s: iOS banner -->\n<window type="dialog"><zorder>1000</zorder>%s<controls>'
  '<control type="group"><left>%s</left><top>%d</top><width>%d</width><height>%d</height>'
  '<animation effect="slide" start="0,-%d" end="0,0" time="260" tween="cubic" easing="out">WindowOpen</animation>'
  '<animation effect="fade" start="0" end="100" time="200">WindowOpen</animation>'
  '<animation effect="slide" start="0,0" end="0,-%d" time="220" tween="cubic" easing="in">WindowClose</animation>'
  '<animation effect="fade" start="100" end="0" time="200">WindowClose</animation>'
  '<control type="image"><left>0</left><top>0</top><width>%d</width><height>%d</height><texture border="%d" colordiffuse="F21C1C1E">%sgroup.png</texture></control>'
  '%s</control>%s</controls></window>\n')%(marker,'',x,y,w,h,y+h,y+h,w,h,min(70,h//2),media,inner,extra)
def notification_dialog(marker,x,y,w,big,small):
 h=170;icons='special://skin/extras/icons/';tile=110;tx=30+tile+30
 own='!String.StartsWith(Control.GetLabel(400),Default) + !String.IsEmpty(Control.GetLabel(400))'
 inner=('<control type="image"><left>30</left><top>30</top><width>%d</width><height>%d</height><texture colordiffuse="FF2C2C2E" border="28">special://skin/extras/portrait/tile100.png</texture></control>'%(tile,tile)+
  '<control type="image"><left>55</left><top>55</top><width>60</width><height>60</height><aspectratio>keep</aspectratio><texture colordiffuse="FFFFFFFF">%sbell.png</texture><visible>![%s]</visible></control>'%(icons,own)+
  '<control type="image"><left>30</left><top>30</top><width>%d</width><height>%d</height><aspectratio>keep</aspectratio><texture>$INFO[Control.GetLabel(400)]</texture><visible>%s</visible></control>'%(tile,tile,own)+
  '<control type="label"><left>%d</left><top>26</top><width>%d</width><height>60</height><font>%s</font><textcolor>FFFFFFFF</textcolor><aligny>center</aligny><label>$INFO[Control.GetLabel(401)]</label></control>'%(tx,w-tx-30,big)+
  '<control type="label"><left>%d</left><top>86</top><width>%d</width><height>60</height><font>%s</font><textcolor>FFAEAEB2</textcolor><aligny>center</aligny><scroll>true</scroll><label>$INFO[Control.GetLabel(402)]</label></control>'%(tx,w-tx-30,small))
 hidden=('<control type="image" id="400"><width>1</width><height>1</height><visible>false</visible></control>'
         '<control type="label" id="401"><width>1</width><height>1</height><visible>false</visible></control>'
         '<control type="label" id="402"><width>1</width><height>1</height><visible>false</visible></control>')
 return banner(marker,x,y,w,h,inner,hidden)
def quiet_updates(page):
 """A phone's banner without Kodi's own "Add-on updates available", which counts what the app brought as well: shown only while an add-on of the person waits. Windows has its own
 rule for its card (toasts.QUIET). Never on the window itself."""
 import addon_outdated
 quiet='String.IsEqual(Control.GetLabel(402),$LOCALIZE[24061]) + '+addon_outdated.ANY[1:]
 return page.replace('<controls><control type="group">','<controls><control type="group"><visible>!['+quiet+']</visible>',1)
TRAILER_LOOKS='!String.IsEmpty(Window(home).Property(KodiIOS.Trailer.Resolving))'      # also when its page is closed already: trailer_page.py clears it as soon as the look-up is over, after 30 s at the latest
def young_circle(page):
 """A phone's loading circle that is not two seconds old: a tap on it does nothing. The second of two quick taps on Play hit its tap-anywhere button (9851), the circle went, and back_shield
 took that for a Back: no film (Android run 53163454669). Later a tap closes it as before, and Back always does. The note clears itself: Kodi's own alarm, as the player's controls use it."""
 import busy_hold
 for line in ('Dialog.Close(busydialognocancel,true)','Dialog.Close(busydialog,true)'):
  if page.count('<onclick>%s</onclick>'%line)!=1:raise ValueError('the loading circle is closed by a tap in another way now')
  page=page.replace('<onclick>%s</onclick>'%line,'<onclick condition="String.IsEmpty(Window(home).Property(%s))">%s</onclick>'%(busy_hold.NEW,line))
 loads=''.join('<onload>%s</onload>'%line for line in ('CancelAlarm(%s,true)'%busy_hold.NEW,'SetProperty(%s,1,home)'%busy_hold.NEW,
  'AlarmClock(%s,ClearProperty(%s,home),00:%02d,silent)'%(busy_hold.NEW,busy_hold.NEW,busy_hold.TWICE)))
 if page.count('<window>')!=1:raise ValueError('the loading circle has no place for its note')
 return page.replace('<window>','<window>'+loads)
def trailer_back(page,p):
 """A phone's loading circle while a trailer is being looked up: only the trailer page's own Back answers, and it closes that page (KodiIOS.Trailer.Leave, trailer_page.py). Kodi's Back
 there stops the YouTube add-on by force, twice just before a crash (2026-12-28); a tap that only closed the circle let the next trailer start inside this one, which froze Kodi. On a PC
 held_back.py does this. The same with the page closed and the circle still turning: a tap there started the next trailer inside the first, and both ended (test Kodi, 2026-12-31).
 Android's Back and the two-finger swipe are Kodi's own Back: the button that has the keys takes it. Kodi goes on to its own Back unless the press also moves to another button
 (CGUIWindow.OnMove), hence two that hand it to each other. trailer_page.keep_back gives the first one the keys."""
 at=page.index('id="9851"');end=page.index('</control>',at)
 back=('<control type="button" id="9852"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label></label><texturefocus /><texturenofocus />'
  '<onclick>SetProperty(KodiIOS.Trailer.Leave,1,home)</onclick><onback>SetProperty(KodiIOS.Trailer.Leave,1,home)</onback><onback>9853</onback><visible>%s</visible></control>')%(84-p.NAV_TOUCH//2,164-p.NAV_TOUCH//2,p.NAV_TOUCH,p.NAV_TOUCH,TRAILER_LOOKS)
 back+=('<control type="button" id="9853"><left>-4000</left><top>-4000</top><width>10</width><height>10</height><label></label><texturefocus /><texturenofocus />'
  '<onclick>SetProperty(KodiIOS.Trailer.Leave,1,home)</onclick><onback>SetProperty(KodiIOS.Trailer.Leave,1,home)</onback><onback>9852</onback><visible>%s</visible></control>')%TRAILER_LOOKS
 return page[:end]+'<visible>![%s]</visible></control>'%TRAILER_LOOKS+back+page[end+len('</control>'):]
def volume_dialog(marker,x,y,w,font):
 h=120;icons='special://skin/extras/icons/';media='special://skin/extras/portrait/';bar=w-60-70-40-130
 inner=('<control type="image"><left>40</left><top>30</top><width>60</width><height>60</height><aspectratio>keep</aspectratio><texture colordiffuse="FFFFFFFF">%svolume-high.png</texture><visible>!Player.Muted</visible></control>'%icons+
  '<control type="image"><left>40</left><top>30</top><width>60</width><height>60</height><aspectratio>keep</aspectratio><texture colordiffuse="FFFF453A">%svolume-xmark.png</texture><visible>Player.Muted</visible></control>'%icons+
  '<control type="progress"><left>130</left><top>52</top><width>%d</width><height>16</height><info>Player.Volume</info>'
  '<texturebg border="8" colordiffuse="59FFFFFF">%spill_96.png</texturebg><midtexture border="8" colordiffuse="FFFFFFFF">%spill_96.png</midtexture>'
  '<lefttexture /><righttexture /><overlaytexture /></control>'%(bar,media,media)+
  '<control type="label"><left>%d</left><top>0</top><width>110</width><height>%d</height><font>%s</font><textcolor>FFFFFFFF</textcolor><align>right</align><aligny>center</aligny><label>$INFO[Control.GetLabel(933)]</label></control>'%(130+bar+10,h,font))
 hidden=('<control type="label" id="31"><width>1</width><height>1</height><visible>false</visible></control>'
         '<control type="progress" id="933"><width>1</width><height>1</height><visible>false</visible><info>Player.Volume</info></control>')
 return banner(marker,x,y,w,h,inner,hidden).replace('<zorder>1000</zorder>','<zorder>1001</zorder>',1)
def info_card():
 """1080i/Custom_1193_VideoOSDInfo.xml: Info in the video controls as an episode card (owner-approved board 08,
 docs/design/fuse-windows-mockups.html, roadmap U.6). It replaces Fuse's 1193, which only waited for TMDb Helper's
 details page and closed the controls. The card sits above the progress bar on the left, over the playing video:
 still, show, S·E, the episode title, the plot (four lines) and two tags (runtime, ends at). Everything comes from
 the playing item (library_play sets show, season, episode, plot and art: B.4); without metadata it shows what it
 has and a placeholder line, never an empty card. Kodi cannot blur, so the card is a flat 98 % opaque surface.
 Tap outside, the close button or Back closes it; the video keeps playing. Landscape canvas: 2.687 units/pt."""
 M='special://skin/extras/portrait/';I='special://skin/extras/icons/'
 left,bottom=150,795                      # the controls' left edge (player_osd.EDGE); 106 pt above the bottom
 pad=38;still_w,still_h=623,349;tx=pad+still_w+43;w=1505;close=118
 tw=w-tx-pad;meta_y=442;h=meta_y+56+pad;top=bottom-h
 episode='!String.IsEmpty(VideoPlayer.TVShowTitle)'
 has=lambda info:'!String.IsEmpty(%s)'%info
 def img(x,y,ww,hh,tex,color='FFFFFFFF',extra='',border='',diffuse=''):
  return ('<control type="image"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><texture%s%s colordiffuse="%s">%s</texture>%s</control>'
          %(x,y,ww,hh,' border="%s"'%border if border else '',' diffuse="%s"'%diffuse if diffuse else '',color,tex,extra))
 def lab(x,y,ww,hh,text,font,color='FFFFFFFF',extra=''):
  return ('<control type="label"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><font>%s</font><textcolor>%s</textcolor>'
          '<aligny>center</aligny><scroll>false</scroll><label>%s</label>%s</control>'%(x,y,ww,hh,font,color,text,extra))
 thumb,fanart='Player.Art(thumb)','Player.Art(fanart)'
 # A frame Kodi grabs from the file itself (image://video@...) is not a still: the placeholder shows instead.
 has=lambda info:'[!String.IsEmpty(%s)%s]'%(info,' + !String.StartsWith(%s,image://video@)'%info if info==thumb else '')
 still=(img(pad,pad,still_w,still_h,M+'white.png','FF1C1C1E',diffuse=M+'thumb_mask.png')+
  img(pad+(still_w-92)//2,pad+(still_h-92)//2,92,92,I+'film.png','4DEBEBF5','<aspectratio>keep</aspectratio><visible>!%s + !%s</visible>'%(has(thumb),has(fanart)))+
  '<control type="image"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><aspectratio>scale</aspectratio><fadetime>150</fadetime>'
  '<texture diffuse="%sthumb_mask.png" background="true">$INFO[%s]</texture><visible>%s</visible></control>'%(pad,pad,still_w,still_h,M,thumb,has(thumb))+
  '<control type="image"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><aspectratio>scale</aspectratio><fadetime>150</fadetime>'
  '<texture diffuse="%sthumb_mask.png" background="true">$INFO[%s]</texture><visible>!%s + %s</visible></control>'%(pad,pad,still_w,still_h,M,fanart,has(thumb),has(fanart)))
 grey='99EBEBF5'
 text=(lab(tx,44,tw-close,36,'[UPPERCASE]$INFO[VideoPlayer.TVShowTitle][/UPPERCASE]','font_midi_bold',grey,'<visible>%s</visible>'%episode)+
  lab(tx,44,tw-close,36,'[UPPERCASE]$INFO[VideoPlayer.Genre][/UPPERCASE]','font_midi_bold',grey,'<visible>!%s</visible>'%episode)+
  lab(tx,82,tw-close,44,'S$INFO[VideoPlayer.Season] · E$INFO[VideoPlayer.Episode]','font_head',grey,'<visible>%s</visible>'%episode)+
  lab(tx,82,tw-close,44,'$INFO[VideoPlayer.Year]','font_head',grey,'<visible>!%s</visible>'%episode)+
  lab(tx,128,tw,66,'$INFO[VideoPlayer.Title]','font_title_main')+
  # The plot is the playing item's, or (Continue started it) the Home property: one of the two is empty. Kodi cannot shrink text to fit, so the service
  # measures the plot once (info_fill.tier) and sets KodiIOS.PlotTier: 1 normal size, 2 smaller, 3 smaller and slowly scrolling when it is still longer.
  ''.join('<control type="textbox"><left>%d</left><top>200</top><width>%d</width><height>232</height><font>%s</font><textcolor>%s</textcolor>%s'
          '<label>$INFO[VideoPlayer.Plot]$INFO[Window(Home).Property(KodiIOS.Plot)]</label><visible>%s</visible></control>'
          %(tx,tw,font,grey,scroll,cond) for font,scroll,cond in (
   ('font_main','<autoscroll>false</autoscroll>','!String.IsEqual(Window(Home).Property(KodiIOS.PlotTier),2) + !String.IsEqual(Window(Home).Property(KodiIOS.PlotTier),3) + [%s | !String.IsEmpty(Window(Home).Property(KodiIOS.Plot))]'%has('VideoPlayer.Plot')),
   ('font_mini','<autoscroll>false</autoscroll>','String.IsEqual(Window(Home).Property(KodiIOS.PlotTier),2) + [%s | !String.IsEmpty(Window(Home).Property(KodiIOS.Plot))]'%has('VideoPlayer.Plot')),
   ('font_mini','<autoscroll delay="4000" time="2500" repeat="6000">true</autoscroll>','String.IsEqual(Window(Home).Property(KodiIOS.PlotTier),3) + [%s | !String.IsEmpty(Window(Home).Property(KodiIOS.Plot))]'%has('VideoPlayer.Plot'))))+
  lab(tx,200,tw,52,'No description for this video yet.','font_main',grey,'<visible>!%s + String.IsEmpty(Window(Home).Property(KodiIOS.Plot))</visible>'%has('VideoPlayer.Plot')))
 tag=lambda id,text,cond='':('<control type="button" id="%d"><width min="120">auto</width><height>56</height><textoffsetx>22</textoffsetx>'
  '<font>font_main_bold</font><textcolor>%s</textcolor><disabledcolor>%s</disabledcolor><align>center</align><aligny>center</aligny><label>%s</label>'
  '<texturefocus border="16" colordiffuse="40EBEBF5">%stag_line.png</texturefocus><texturenofocus border="16" colordiffuse="40EBEBF5">%stag_line.png</texturenofocus>'
  '<enable>false</enable>%s</control>'%(id,grey,grey,text,M,M,'<visible>%s</visible>'%cond if cond else ''))
 meta=('<control type="grouplist"><left>%d</left><top>%d</top><width>%d</width><height>56</height><orientation>horizontal</orientation><itemgap>21</itemgap>'%(pad,meta_y,w-2*pad)+
  tag(9601,'$INFO[Player.Duration(mins)] min',has('Player.Duration'))+tag(9602,'Ends at $INFO[Player.FinishTime]',has('Player.FinishTime'))+'</control>')
 card=('<control type="group"><left>%d</left><top>%d</top><width>%d</width><height>%d</height>'%(left,top,w,h)+
  '<animation effect="fade" start="0" end="100" time="200">WindowOpen</animation><animation effect="fade" start="100" end="0" time="150">WindowClose</animation>'
  '<animation effect="slide" start="0,24" end="0,0" time="240" tween="cubic" easing="out">WindowOpen</animation>'+
  img(0,0,w,h,M+'round_s.png','FA2C2C2E',border='26')+
  '<control type="button" id="9098"><width>%d</width><height>%d</height><texturefocus /><texturenofocus /><onfocus>SetFocus(9500)</onfocus></control>'%(w,h)+
  still+text+meta+close_button_1080(9500,w-close,0,'<onclick>Close</onclick>',close,92,circle=False)+'</control>')
 body=('<control type="button" id="9099"><left>0</left><top>0</top><width>100%</width><height>100%</height><texturefocus /><texturenofocus />'
  '<onclick>Close</onclick><onfocus>SetFocus(9500)</onfocus></control>'+
  # The controls fade back behind the card (board 08); the video keeps playing.
  '<control type="image"><left>0</left><top>0</top><width>100%%</width><height>100%%</height><texture colordiffuse="8C000000">%swhite.png</texture>'
  '<animation effect="fade" start="0" end="100" time="200">WindowOpen</animation><animation effect="fade" start="100" end="0" time="150">WindowClose</animation></control>'%M+card)
 return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- Kodi-iOS player controls: info card (board 08) -->\n'
         '<window type="dialog" id="1193"><zorder>3</zorder><defaultcontrol always="true">9500</defaultcontrol><controls>%s</controls></window>\n')%body

HANDMADE={'IOSPhoneReport.xml','IOSPhoneHosted.xml','IOSPhoneHostedSource.xml','IOSPhoneTools.xml','IOSPhoneSavedLinks.xml','IOSPhoneLinks.xml','IOSPhoneAllLinks.xml','IOSPhoneLink.xml','IOSPhoneZip.xml','IOSPhoneKept.xml',SEARCHING,SEASON_QUALITY,STREAM_QUALITY,WATCH_GET_XML,SEASON_READY,SEASON_EPISODES,SEASON_MENU,BELL_SHEET,BELL_WAITING,*(n for n,_,_,_ in BELL_VARIANTS),NOTIFY,VOLUME,'DialogConfirm.xml','DialogTextViewer.xml','DialogSettings.xml','AddonBrowser.xml','DialogAddonInfo.xml','FileBrowser.xml','EventLog.xml','SettingsSystemInfo.xml','FileManager.xml',BUSY}

SLIDER='DialogSlider.xml';TRACK_MENU_OPEN='KodiIOS.TrackMenu'
def slider_quiet(original):
 """Fuse's DialogSlider (Kodi's "Subtitle offset" / "Audio offset" / volume amplification popup) drawn as nothing while
 the Subtitles / Audio menu is open (owner, 2026-11-12 screenshot: the slider covered the video above the menu, whose
 Timing row already shows the value; tracks.py sets Window(Home).Property(KodiIOS.TrackMenu)). Everywhere else it is
 Fuse's slider unchanged. The controls keep their ids inside one wrapping group; no window <visible> (Kodi would open
 a dialog that has one by itself)."""
 import xml.etree.ElementTree as ET
 if not original or 'slider hidden under the track menu' in original:return original   # already done (the source is the live 1080i file)
 root=ET.fromstring(original);controls=root.find('controls')
 if controls is None:return original
 wrap=ET.Element('control',{'type':'group'})
 vis=ET.SubElement(wrap,'visible');vis.text='String.IsEmpty(Window(Home).Property(%s))'%TRACK_MENU_OPEN
 for child in list(controls):
  controls.remove(child);wrap.append(child)
 controls.append(wrap)
 return '<?xml version="1.0" encoding="UTF-8"?>\n<!-- Kodi-iOS player controls: slider hidden under the track menu -->\n'+ET.tostring(root,encoding='unicode')+'\n'

def _tools_phone():
 import tools_phone_page
 return tools_phone_page

def files(p,read):
 out={p.FOLDER+'/DialogConfirm.xml':confirm_dialog(p,read('DialogConfirm.xml')),
      p.FOLDER+'/DialogTextViewer.xml':text_viewer(p,read('DialogTextViewer.xml')),
      p.FOLDER+'/DialogSettings.xml':settings_dialog(p,read('DialogSettings.xml')),
      p.FOLDER+'/DialogAddonInfo.xml':_addon_info().window(p,read('DialogAddonInfo.xml')),
      p.FOLDER+'/FileBrowser.xml':file_browser(p,read('FileBrowser.xml')),
      p.FOLDER+'/EventLog.xml':event_log(p,read('EventLog.xml')),
      p.FOLDER+'/SettingsSystemInfo.xml':system_info(p,read('SettingsSystemInfo.xml')),
      p.FOLDER+'/FileManager.xml':file_manager(p,read('FileManager.xml')),
      p.FOLDER+'/'+_tools_phone().WINDOW:_tools_phone().page(p,foot_card),   # What happened lately, System information, File manager (board v1.5/mobile-24)
      p.FOLDER+'/source_progress.xml':umbrella_ready(p),
      '1080i/IOSPlayOnTV.xml':play_on_tv(),
      '1080i/'+UP_NEXT:up_next_card(),'1080i/'+STILL_WATCHING:still_watching_card(),   # DEC-101
      '1080i/'+TRACK_MENU:track_menu(),   # owner-approved Subtitles / Audio menus (tracks.py)
      '1080i/IOSAirPlayFlow.xml':_airplay_flow().page(close_button_1080),   # owner-approved Play on TV boards (2026-11-08)
      '1080i/IOSTVBanner.xml':_airplay_flow().banner_page(),   # ISSUE-345: Play on TV's progress banner (mockup C)
      '1080i/IOSTVCard.xml':_airplay_flow().card_page(),   # ISSUE-747: Play on TV's connecting card, shown once a TV is chosen (mockup board 2)
      p.FOLDER+'/'+BUSY:young_circle(trailer_back(busy_dialog(p.MARKER,'p_pill'),p)),
      p.FOLDER+'/'+SEARCHING:searching_card(p),   # boards 09 / season A, C
      p.FOLDER+'/'+STREAM_QUALITY:stream_quality_sheet(p),p.FOLDER+'/'+WATCH_GET_XML:watch_get_sheet(p),p.FOLDER+'/'+SEASON_QUALITY:season_quality_sheet(p),p.FOLDER+'/'+SEASON_READY:season_ready_sheet(p),   # Build Season B, D
      p.FOLDER+'/'+SEASON_EPISODES:season_episodes_sheet(p),   # Build Season F: every episode
      p.FOLDER+'/'+SEASON_MENU:season_menu_sheet(p),   # the season selector's menu
      **{p.FOLDER+'/'+n:bell_sheet(p,mode=m,out=o,rows=r) for n,m,o,r in BELL_VARIANTS},   # the bell: upcoming episodes and the two switches
      '1080i/'+BUSY:busy_dialog('Kodi-iOS player controls: busy pill','font_main_bold'),
      p.FOLDER+'/'+NOTIFY:quiet_updates(notification_dialog(p.MARKER,p.SIDE,150,p.WIDTH-2*p.SIDE,'p_foot_b','p_foot')),
      p.FOLDER+'/'+VOLUME:volume_dialog(p.MARKER,(p.WIDTH-640)//2,150,640,'p_foot_b'),
      # Landscape (video): centred at the top, clear of the island on either side.
      '1080i/'+NOTIFY:quiet_updates(notification_dialog('Kodi-iOS player controls: notification','(1920-1100)/2',40,1100,'font_main_bold','font_midi').replace('<left>(1920-1100)/2</left>','<centerleft>50%</centerleft>')),
      '1080i/'+VOLUME:volume_dialog('Kodi-iOS player controls: volume','x',40,700,'font_main_bold').replace('<left>x</left>','<centerleft>50%</centerleft>')}
 out['1080i/'+INFO_WAIT]=info_card()
 # DEC-039/042 V1: video controls › Picture (picture_osd.py, filled by picture_page.py).
 import importlib.util as _iu,os as _os
 _spec=_iu.spec_from_file_location('picture_osd',_os.path.join(_os.path.dirname(_os.path.abspath(__file__)),'picture_osd.py'))
 _po=_iu.module_from_spec(_spec);_spec.loader.exec_module(_po)
 out['1080i/'+_po.MENU]=_po.menu()
 slider=slider_quiet(read(SLIDER)) if read(SLIDER) else ''
 if slider:out['1080i/'+SLIDER]=slider
 out={k:v.encode() for k,v in out.items()}
 for name,data in textures(p).items():out['extras/portrait/'+name]=data
 import link_history_phone_page,saved_links_phone_page
 for name,xml in dict(link_history_phone_page.files(p),**{saved_links_phone_page.WINDOW:saved_links_phone_page.page(p,foot_card)}).items():out[p.FOLDER+'/'+name]=xml.encode()   # boards v1.5/mobile-19 and mobile-21
 for name,data in saved_links_phone_page.textures(p).items():out['extras/portrait/'+name]=data
 import hosted_phone_page
 out.update(hosted_phone_page.files(p))   # Free hosted files (board v1.5/mobile-20)
 import report_phone_page
 out.update(report_phone_page.files(p))   # Report a problem (board v1.5/mobile-13)
 import addons_phone_page
 out.update(addons_phone_page.files(p,read))   # Add-ons, Install from zip file, Pre-integrated, an add-on's settings (boards v1.5/mobile-22 and mobile-23)
 return out
