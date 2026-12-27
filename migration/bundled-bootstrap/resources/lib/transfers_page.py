"""The Transfers page (Version 1.1, owner-approved board docs/design/transfers-page-mockups.html), phone layout; the Windows layout is migration/windows/ui/transferspage.py with the same
ids and window properties, so transfers.py fills both.

Running tab: the job that matters (the one tapped, else the fastest) in a top card: where it goes and where it comes from, the speed, percent, size done of total, time left,
peak, a live graph of about the last two minutes, a progress bar, Pause and Cancel (Pause only where it can really pause). Under it every other running job has a row with its own
progress bar in its destination's colour (a tap moves it to the top card), then Queued (with Start now where a job can be moved first). History tab: what finished, failed or was
cancelled, with Play or Retry. The window properties are listed in transfers.page_state and transfers.history_properties."""
import status_ui as u
from reimagined_words import t
WINDOW='IOSTransfers.xml'
BACK,LIST,BAR,OTHER=9001,9300,9711,9720
TAB_RUN,TAB_HIST,PAUSE,CANCEL=9003,9004,9712,9713
HISTORY=TAB_HIST                   # the History tab (it was a link to a separate window before Version 1.1)
OTHER_BAR,START,HACT=9730,9740,9750          # + n: a row's bar, a queued row's Start now, a History row's Play / Retry
OTHERS,DONE,NEXT,HISTS,HIT=6,3,5,8,118
WIN_PLOT=(1150,26,480,210)           # the Windows layout's graph (transferspage.py): x, y, width, height
PLOT=(38,430,817,300)              # inside the card: x, y, plot width, plot height (the axis numbers sit to its right)
RUN='!String.IsEqual(Window().Property(tab),history)'
HIST='String.IsEqual(Window().Property(tab),history)'
RED='FFFF6961'
CARD_H=990


def _all(*conds):return ' + '.join(c for c in conds if c)


def _button(ident,x,y,w,h,extra=''):
    return ('<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label></label>'
            '<texturefocus /><texturenofocus />%s</control>')%(ident,x,y,w,h,extra)


def _capsule(p,ident,x,w,label,colour,cond,slide=0,slide_cond=''):
    """A 96-high capsule with a 118-high touch area; shown while `cond` holds. When `slide_cond` holds it moves `slide` to the left (Cancel takes Pause's place)."""
    body=p.image(x,11,w,96,p.MEDIA+'pill_96.png',u.SURF2,'',border=48)+u.text(p,x,11,w,96,label,'p_foot_b',colour,'center')+_button(ident,x,0,w,HIT)
    move='<animation type="conditional" condition="%s" effect="slide" start="0,0" end="-%d,0" time="0">Conditional</animation>'%(slide_cond,slide) if slide else ''
    return '<control type="group"><visible>%s</visible>%s%s</control>'%(cond,move,body)


def tabs(p):
    """Running | History: a two-part switch, the chosen part white with black text."""
    S,w=p.SIDE,p.WIDTH-2*p.SIDE
    half=(w-12)//2
    out=''
    for i,(name,on) in enumerate(((t('Running'),RUN),(t('History'),HIST))):
        x=S+i*(half+12)
        off=u.neg(on)
        out+=p.image(x,0,half,97,p.MEDIA+'pill_96.png',p.WHITE,'<visible>%s</visible>'%on,border=48)
        out+=p.image(x,0,half,97,p.MEDIA+'pill_96.png',u.SURF2,'<visible>%s</visible>'%off,border=48)
        out+='<control type="group"><visible>%s</visible>%s</control>'%(on,u.text(p,x,0,half,97,name,'p_pill','FF000000','center'))
        out+='<control type="group"><visible>%s</visible>%s</control>'%(off,u.text(p,x,0,half,97,name,'p_pill',p.WHITE,'center'))
    nav={TAB_RUN:'<onup>%d</onup><onright>%d</onright><ondown>%d</ondown>'%(BACK,TAB_HIST,LIST),
         TAB_HIST:'<onup>%d</onup><onleft>%d</onleft><ondown>%d</ondown>'%(BACK,TAB_RUN,LIST)}
    for i,ident in enumerate((TAB_RUN,TAB_HIST)):out+=_button(ident,S+i*(half+12),-10,half,118,nav[ident])
    return '<control type="group"><top>365</top><width>%d</width><height>97</height>%s</control>'%(p.WIDTH,out)


def top_card(p):
    S,w=p.SIDE,p.WIDTH-2*p.SIDE
    P=u.P
    px,py,pw,ph=PLOT
    c=u.card(p,S,0,w,CARD_H)
    c+=p.surface(S+38,38,132,132,'r27.png',P('tint'),27)
    c+=u.text(p,S+200,34,w-200-38-190,64,P('title'),'p_h3')
    c+=u.text(p,S+w-38-190,34,190,64,P('size.chip'),'p_foot',p.ACCENT,'right')
    c+=u.text(p,S+200,98,w-238,48,P('dest.line'),'p_foot',p.GREY)
    c+=u.text(p,S+200,148,w-238,36,P('step'),'p_cap',p.GREY)
    c+=('<control type="grouplist"><left>%d</left><top>200</top><width>%d</width><height>110</height><orientation>horizontal</orientation>'
        '<itemgap>16</itemgap><usecontrolcoords>true</usecontrolcoords>'%(S+38,w-76)+
        '<control type="label"><width>auto</width><scroll>false</scroll><height>110</height><font>p_large</font><textcolor>%s</textcolor><label>%s</label></control>'%(p.WHITE,P('number'))+
        '<control type="label"><width>auto</width><scroll>false</scroll><height>90</height><top>20</top><font>p_h3</font><textcolor>%s</textcolor><aligny>bottom</aligny><label>%s</label></control>'%(p.GREY,P('units'))+
        '</control>')
    # percent, size done of total, time left, peak (a value over its small caption)
    x=S+38
    for value,title,cw in (('pct.text','done',170),('done.text','downloaded',380),('left.text','left',220),('peak','peak',0)):
        cw=cw or (w-76-(170+380+220))
        c+=u.text(p,x,324,cw,46,P(value),'p_foot_b')+u.text(p,x,372,cw,36,title.upper(),'p_cap',p.GREY)
        x+=cw
    has_graph=u.has('graph')
    c+=p.image(S+px,py,pw,ph,P('graph'),p.WHITE,'<visible>%s</visible>'%has_graph,'>stretch')
    axis=''.join(u.text(p,S+px+pw+12,py+round(ph*g)-20,w-px-pw-50,40,P('axis%d'%i),'p_cap',p.GREY) for i,g in enumerate((.25,.5,.75)))
    axis+=u.text(p,S+px,py+ph+8,400,40,P('from'),'p_cap',p.GREY)+u.text(p,S+px+pw-300,py+ph+8,300,40,'now','p_cap',p.GREY,'right')
    c+='<control type="group"><visible>%s</visible>%s</control>'%(has_graph,axis)
    c+=u.text(p,S+px,py,pw,ph,P('wait'),'p_sub',p.GREY,'center').replace('<scroll>false</scroll>','<aligny>center</aligny><scroll>false</scroll><visible>%s</visible>'%u.neg(has_graph),1)
    c+=u.id_bar(p,BAR,S+38,py+ph+80,w-76,16,P('tint'),texture='pill16.png',border=8)
    pause_on,cancel_on=u.has('can.pause'),u.has('can.cancel')
    half=(w-76-24)//2
    buttons=_capsule(p,PAUSE,S+38,half,P('pause.label'),p.WHITE,pause_on)
    buttons+=_capsule(p,CANCEL,S+38+half+24,half,t('Cancel'),RED,cancel_on,half+24,u.neg(pause_on))   # no Pause (Premiumize cloud cannot pause): Cancel moves into its place
    c+='<control type="group"><top>%d</top>%s</control>'%(py+ph+120,buttons)
    return '<control type="group"><width>%d</width><height>%d</height><visible>%s</visible>%s</control>'%(p.WIDTH,CARD_H,_all(RUN,u.has('title')),c)


def empty_card(p):
    S,w=p.SIDE,p.WIDTH-2*p.SIDE
    P=u.P
    body=(u.card(p,S,0,w,300)+u.text(p,S+38,60,w-76,70,P('empty.title'),'p_h3',p.WHITE,'center')+
          u.paragraph(p,S+38,140,w-76,120,P('empty.text'),'p_foot',align='center'))
    return '<control type="group"><width>%d</width><height>320</height><visible>%s</visible>%s</control>'%(p.WIDTH,_all(RUN,u.neg(u.has('title'))),body)


def header(p,title,cond):
    return u.group(p,99,u.text(p,p.SIDE+10,0,p.WIDTH-2*p.SIDE-20,62,title,'p_pill',p.GREY),cond)


def other_row(p,n):
    S,w=p.SIDE,p.WIDTH-2*p.SIDE
    P=u.P
    k='other.%d.'%n
    b=u.row_back(p,k,w,190)+p.surface(S+30,47,96,96,'r21.png',P(k+'tint'),21)
    b+=u.text(p,S+150,18,w-150-230,60,P(k+'title'),'p_body')+u.text(p,S+150,80,w-150-40,44,P(k+'sub'),'p_foot',p.GREY)
    b+=u.text(p,S+w-210,18,170,58,P(k+'pct'),'p_foot_b',p.WHITE,'right')
    b+=u.id_bar(p,OTHER_BAR+n,S+150,140,w-150-40,12,P(k+'tint'),texture='pill11.png',border=6)
    b+=_button(OTHER+n,S,0,w,190)
    return u.group(p,190,b,_all(RUN,u.has(k+'title')))


def queued_row(p,n):
    S,w=p.SIDE,p.WIDTH-2*p.SIDE
    P=u.P
    k='next.%d.'%n
    b=u.row_back(p,k,w,160)+u.text(p,S+38,26,w-76-300,60,P(k+'title'),'p_body')+u.text(p,S+38,86,w-76-300,44,P(k+'line'),'p_foot',p.GREY)
    b+='<control type="group"><visible>%s</visible>%s</control>'%(u.has(k+'start'),u.link(p,START+n,S+w-38-300,21,300,HIT,t('Start now'),font='p_foot_b'))
    return u.group(p,160,b,_all(RUN,u.has(k+'title')))


def history_row(p,n):
    S,w=p.SIDE,p.WIDTH-2*p.SIDE
    P=u.P
    k='hist.%d.'%n
    head=u.group(p,99,u.text(p,S+10,0,w-20,62,P(k+'head'),'p_pill',p.GREY),_all(HIST,u.has(k+'head')))
    b=u.row_back(p,k,w,200)+p.surface(S+30,52,96,96,'r21.png',P(k+'tint'),21)
    b+=u.text(p,S+150,18,w-150-250,60,P(k+'title'),'p_body')+u.text(p,S+150,80,w-150-250,44,P(k+'sub'),'p_foot',p.GREY)
    b+='<control type="group"><visible>String.IsEqual(Window().Property(%stone),ok)</visible>%s</control>'%(k,u.text(p,S+w-250,18,210,50,P(k+'status'),'p_foot_b',p.GREEN,'right'))
    b+='<control type="group"><visible>!String.IsEqual(Window().Property(%stone),ok)</visible>%s</control>'%(k,u.text(p,S+w-250,18,210,50,P(k+'status'),'p_foot_b',RED,'right'))
    b+='<control type="group"><visible>%s</visible>%s</control>'%(u.has(k+'act'),u.link(p,HACT+n,S+w-38-210,74,210,HIT,'$INFO[Window().Property(%sact)]'%k,font='p_foot_b'))
    return head+u.group(p,200,b,_all(HIST,u.has(k+'title')))


def page(p):
    S,W,w=p.SIDE,p.WIDTH,p.WIDTH-2*p.SIDE
    P=u.P
    head=p.backdrop()+p.nav_button(BACK,S,36,'chevron-left.png',t('Close'),'<ondown>%d</ondown>'%TAB_RUN)
    head+=u.text(p,S,160,w,110,t('Transfers'),'p_large')+u.text(p,S,268,w,56,P('headline'),'p_sub',p.GREY)
    rows=top_card(p)+empty_card(p)
    rows+=header(p,'ALSO RUNNING',_all(RUN,u.has('other.1.title')))+''.join(other_row(p,n) for n in range(1,OTHERS+1))
    rows+=header(p,'QUEUED',_all(RUN,u.has('next.1.title')))+''.join(queued_row(p,n) for n in range(1,NEXT+1))
    rows+=''.join(history_row(p,n) for n in range(1,HISTS+1))
    rows+=u.group(p,320,u.card(p,S,0,w,260)+u.text(p,S+38,90,w-76,70,P('hist.empty'),'p_sub',p.GREY,'center'),_all(HIST,u.has('hist.empty')))
    listing=('<control type="grouplist" id="%d"><top>490</top><width>%d</width><bottom>0</bottom><orientation>vertical</orientation>'
             '<usecontrolcoords>true</usecontrolcoords><onup>%d</onup>%s</control>')%(LIST,W,TAB_RUN,rows)
    return '<?xml version="1.0" encoding="UTF-8"?>\n<!-- Version 1.1: approved Transfers board (docs/design/transfers-page-mockups.html) -->\n<window><defaultcontrol always="true">9001</defaultcontrol><controls>'+head+tabs(p)+listing+'</controls></window>'


def files(p):return {p.FOLDER+'/'+WINDOW:page(p).encode()}
