"""The Transfers page (Version 1.1, owner-approved board docs/design/transfers-page-mockups.html), phone layout; the Windows layout is migration/windows/ui/transferspage.py with the same
ids and window properties, so transfers.py fills both.

Running tab: the job that matters (the one tapped, else the fastest) in a top card: where it goes and where it comes from, the speed, percent, size done of total, time left,
peak, a live graph of about the last two minutes, a progress bar, Pause and Cancel (Pause only where it can really pause). Under it every other running job has a row with its own
progress bar in its destination's colour (a tap moves it to the top card), then Queued (with Start now where a job can be moved first). History tab: what finished, failed or was
cancelled, with Play or Retry. The window properties are listed in transfers.page_state and transfers.history_properties.

On a phone also the states of boards v1.5/mobile-15 (owner-approved 2026-12-28) and mobile-15b (phone full, 2026-12-30): paused by you, waiting for a connection, carried on after a restart, no room, failed. phone() below
makes their words from the job; a property nobody sets draws nothing."""
import status_ui as u
from reimagined_words import t
WINDOW='IOSTransfers.xml'
BACK,LIST,BAR,OTHER=9001,9300,9711,9720
TAB_RUN,TAB_HIST,PAUSE,CANCEL=9003,9004,9712,9713
WHERE=9714                         # Where downloads go: between Try again and Cancel while there is no room (phone only)
HISTORY=TAB_HIST                   # the History tab (it was a link to a separate window before Version 1.1)
OTHER_BAR,START,HACT=9730,9740,9750          # + n: a row's bar, a queued row's Start now, a History row's Play / Retry
OTHERS,DONE,NEXT,HISTS,HIT=6,3,5,8,118
HIST_BAR=(9760,9770,9780)           # + n: a History row's bar when it is done, was stopped, failed (phone only; hist_bars)
WIN_PLOT=(1150,26,480,210)           # the Windows layout's graph (transferspage.py): x, y, width, height
PLOT=(38,430,817,300)              # inside the card: x, y, plot width, plot height (the axis numbers sit to its right)
RUN='!String.IsEqual(Window().Property(tab),history)'
HIST='String.IsEqual(Window().Property(tab),history)'
RED='FFFF6961'
CARD_H=990
FULL=(440,475,560)                  # the phone is full (mobile-15b): the bar, what it needs, the first of three buttons
FULL_H=FULL[2]+3*HIT-11+38          # its card then: as much room under the last button as beside it
WHERE_W=734                         # the line that says where the film goes and where it comes from
SUB_W=(596,640,782)                 # a History row's second line: beside a long word for Retry or Play (German, Spanish, French), a short one, and with no button
CLOUD="Premiumize cloud \u00b7 couldn't finish"      # English, the same for every device and too long here: this page says it without 'cloud', as phone_strings.json does in the other languages
STATE_W,FAILED_W=210,284            # a History row's word; the second when 'Failed' is a long word (German). The title gets the rest
TONES=(('gy','FFC7C7CC'),('am',u.ORANGE),('gn','FF30D158'),('rd','FFFF453A'))      # a chip's and the top box's colour
CHIP_W=tuple(range(100,421,16))      # the widths a pill can have
BOX_H,BOX_LINE,BOX_LINES=170,44,4       # the box with one line of text, what each further line adds, the most it takes
BOX_TEXT=780                        # its lines are counted for this width; the text has 792


def _job_words(job):
    """(chip words, chip tone) of one job, ('','') when its line says enough."""
    if job.get('failed'):return t('Failed'),'rd'
    if job.get('hold')=='room':return t('No room'),'am'
    if job.get('hold')=='connection':return t('Waiting for a connection'),'am'
    if job.get('state')=='paused_by_you':return t('Paused by you'),'gy'
    if job.get('carried') and job.get('state') in ('running','slowed'):return t('Carried on'),'gn'
    return '',''


def _lines(text):
    import notifications_skin
    return max(1,notifications_skin.lines_in(text,35,BOX_TEXT,BOX_LINES+1))


def _fits(why,then):
    """Both sentences; only a system's own error can be longer than the box, and then it is the one that ends in an ellipsis."""
    words,text=why.split(),' '.join(x for x in (why,then) if x)
    while _lines(text)>BOX_LINES and len(words)>1:
        words.pop()
        text=' '.join(x for x in (' '.join(words)+'\u2026',then) if x)
    return text


def _box(jobs,opened):
    """The box above the jobs: (tone, title, sentence). What needs you first; 'Picked up' only when `opened` says the page has not shown it yet."""
    full=next((j for j in jobs if j.get('hold')=='room'),None)
    if full:return 'am',t('Not enough room on this phone'),t('The download is paused, not stopped')
    bad=next((j for j in jobs if j.get('failed')),None)
    if bad:
        tried=int(bad.get('tried') or 0)
        why=str(bad.get('reason') or '').strip()
        why=why[:1].upper()+why[1:]+('' if not why or why[-1] in '.!?\u2026' else '.')      # in some languages it is the end of a longer sentence
        return 'rd',t('Download failed'),_fits(why,t('Kodi tried %d sources.')%tried if tried>1 else '')
    n=sum(1 for j in jobs if j.get('carried')) if opened else 0
    if n:return 'gn',t('Picked up where they stopped'),t('%d downloads carried on after Kodi was opened again')%n if n>1 else t('1 download carried on after Kodi was opened again')
    return '','',''


def phone(job,others=(),opened=False):
    """The window properties only a phone draws (board mobile-15). `job`: the top card's job or None, `others`: the rows under it, both from the status model. Besides what the model has
    today a job may say: hold ('room' | 'connection'), needs (bytes to free), carried (went on after a restart), failed with reason, tried (sources) and kept (its half file is here).
    Never says that a download goes on while Kodi is closed: nothing here can know that."""
    job=job or {}
    out={k:'' for k in ('chip','chip.tone','big','note','needs','can.where','cancel.label','box.tone','box.title','box.text','box.lines')}
    if job:out.update(_where(job))
    import notifications_skin
    out['act.long']='true' if max(notifications_skin.text_width(t(x),35,True) for x in ('Retry','Play'))>784-SUB_W[1]-8 else ''
    out['failed.long']='true' if notifications_skin.text_width(t('Failed'),35,True)>STATE_W-10 else ''
    _pill(out,'chip',*_job_words(job))
    pct=int(float(job.get('pct') or 0))
    room,failed=job.get('hold')=='room',bool(job.get('failed'))
    if room or failed or job.get('state')=='paused_by_you':
        out['big']=t('Failed') if failed else t('Paused')
        out['tint']=RED if failed else u.ORANGE
    if room:
        import transfer_rows
        need=transfer_rows.total_text(job.get('needs'))
        out['needs']=t('Needs about %s more.')%need if need else ''
        out['note']=' '.join(x for x in (t('Free some space, then press Try again.'),t('It goes on from %d%%.')%pct if pct else '',t('Cancel deletes the part that was saved.') if float(job.get('sent') or 0)>0 else '') if x)
        out.update({'pause.label':t('Try again'),'can.where':'true','can.pause':'true','can.cancel':'true'})
    elif failed:
        out['note']=t('Try again starts from the same place and asks the sources again. Remove deletes the part that was saved.') if job.get('kept') else t('Try again asks the sources again.')
        out.update({'pause.label':t('Try again'),'can.pause':'true','can.cancel':'true','cancel.label':t('Remove')})
    elif job.get('state')=='paused_by_you' and job.get('kind')=='down' and float(job.get('sent') or 0)>0:out['note']=t('Goes on from here')
    for n in range(1,OTHERS+1):
        j=others[n-1] if n<=len(others) else {}
        _pill(out,'other.%d.chip'%n,*_job_words(j))
        out['other.%d.poster'%n]=str(j.get('poster') or '')
    out['box.tone'],out['box.title'],out['box.text']=_box([job]+list(others),opened)
    out['box.lines']=str(_lines(out['box.text'])) if out['box.title'] else ''
    return out


def _where(job):
    """{'dest.line': ...} when 'Saving to This iPhone \u00b7 from Real-Debrid' is too long in this language: the place and the service alone, so the service's name is never cut."""
    import notifications_skin,transfer_rows
    shown=transfer_rows.describe(job)
    if not shown['service'] or notifications_skin.text_width(shown['where'],35)<=WHERE_W-10:return {}
    return {'dest.line':shown['dest_name']+t(' \u00b7 from %s')%shown['service']}


def _all(*conds):return ' + '.join(c for c in conds if c)


def _button(ident,x,y,w,h,extra=''):
    return ('<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label></label>'
            '<texturefocus /><texturenofocus />%s</control>')%(ident,x,y,w,h,extra)


def _seen(cond,body):return '<control type="group"><visible>%s</visible>%s</control>'%(cond,body)


def _tone(key,tone):return 'String.IsEqual(Window().Property(%s.tone),%s)'%(key,tone)


def _pill(out,key,words,tone):
    """A pill's properties: its words, its tone, the colour behind them and the width that holds them (one of CHIP_W)."""
    import notifications_skin
    need=notifications_skin.text_width(words,30)+36
    out.update({key:words,key+'.tone':tone,key+'.back':'2E'+dict(TONES)[tone][2:] if tone else '',key+'.w':str(next((w for w in CHIP_W if w>=need),CHIP_W[-1])) if words else ''})


def _chip(p,key,x,y,w,align='left',tones=TONES):
    """A job's state as a small pill, as wide as its words. Kodi widens only a button with its words, and a button is a touch area here; so the fitting picture stands behind a plain label."""
    out=''.join(_seen('String.IsEqual(Window().Property(%s.w),%d)'%(key,wide),p.surface(x if align=='left' else x+w-wide,y,wide,48,'r21.png',u.P(key+'.back'),21)) for wide in CHIP_W if wide<=w)
    out+=''.join(_seen(_tone(key,tone),u.text(p,x+18,y,w-36,48,u.P(key),'p_cap',ink,align)) for tone,ink in tones)
    return _seen(_all(u.has(key),'['+' | '.join(_tone(key,tone) for tone,_ in tones)+']'),out)


def _poster(p,key,x,y,w,h,mask):
    """The film's picture over the coloured square; nothing while there is none."""
    return _seen(u.has(key),p.image(x,y,w,h,p.MEDIA+'white.png',p.SURFACE2,diffuse=p.MEDIA+mask)+p.image(x,y,w,h,u.P(key),p.WHITE,'','>scale',p.MEDIA+mask,background=True))


def box(p):
    """Board mobile-15, screens 3 to 5: what happened, in one box above the jobs. As tall as its text (box.lines), the mark in the middle of its height."""
    return ''.join(_box_of(p,n) for n in range(1,BOX_LINES+1))


def _box_of(p,lines):
    S,w,more=p.SIDE,p.WIDTH-2*p.SIDE,(lines-1)*BOX_LINE
    body=u.card(p,S,0,w,BOX_H-30+more)
    mark=''
    for tone,ink in TONES[1:]:
        mark+=_seen(_tone('box',tone),p.surface(S+30,25,90,90,'r27.png','2E'+ink[2:],27)+(u.glyph(p,S+53,48,44,'check.png',ink) if tone=='gn' else u.text(p,S+30,25,90,90,'!','p_h3',ink,'center')))
    body+=u.text(p,S+150,18,w-180,56,u.P('box.title'),'p_pill')
    body+='<control type="group"><top>%d</top>%s</control>'%(more//2,mark)
    body+=u.paragraph(p,S+150,76,w-180,48+more+6,u.P('box.text'),'p_foot')
    return u.group(p,BOX_H+more,body,_all(RUN,u.has('box.title'),'String.IsEqual(Window().Property(box.lines),%d)'%lines))


def _capsule(p,ident,x,w,label,colour,cond,slide=0,slide_cond='',strong='',other='',full=None):
    """A 96-high capsule with a 118-high touch area; shown while `cond` holds. When `slide_cond` holds it moves `slide` to the left (Cancel takes Pause's place).
    `strong`: blue while it holds (the one thing to do). `other`: a property whose words stand there instead when it has any.
    `full`: (right, down, percent) for a full phone (mobile-15b): the touch area moves there and gets that much wider; its capsule is drawn by top_card, not here."""
    body=p.image(x,11,w,96,p.MEDIA+'pill_96.png',u.SURF2,'',border=48)
    if strong:body+=p.image(x,11,w,96,p.MEDIA+'pill_96.png',p.ACCENT,'<visible>%s</visible>'%strong,border=48)
    words=u.text(p,x,11,w,96,label,'p_foot_b',colour,'center')
    body+=_seen(u.neg(u.has(other)),words)+_seen(u.has(other),u.text(p,x,11,w,96,u.P(other),'p_foot_b',colour,'center')) if other else words
    button=_button(ident,x,0,w,HIT,'' if not full else '<animation type="conditional" condition="%s" effect="zoom" start="100" end="%.3f,100" center="auto" time="0">Conditional</animation>'%(u.has('can.where'),full[2]))
    if full:
        body=_seen(u.neg(u.has('can.where')),body)
        button='<control type="group"><animation type="conditional" condition="%s" effect="slide" start="0,0" end="%d,%d" time="0">Conditional</animation>%s</control>'%((u.has('can.where'),)+full[:2]+(button,))
    body+=button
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
    c=_seen(u.neg(u.has('can.where')),u.card(p,S,0,w,CARD_H))+_seen(u.has('can.where'),u.card(p,S,0,w,FULL_H))
    c+=_seen(u.neg(u.has('poster')),p.surface(S+38,38,132,132,'r27.png',P('tint'),27))
    c+=_poster(p,'poster',S+50,30,108,161,'poster16.png')
    c+=u.text(p,S+200,34,w-200-38-190,64,P('title'),'p_h3')
    c+=u.text(p,S+w-38-190,34,190,64,P('size.chip'),'p_foot',p.ACCENT,'right')
    c+=u.text(p,S+200,98,WHERE_W,48,P('dest.line'),'p_foot',p.GREY)
    c+=_seen(u.neg(u.has('chip')),u.text(p,S+200,148,w-238,36,P('step'),'p_cap',p.GREY))+_chip(p,'chip',S+200,146,w-238)
    c+=_seen(u.has('big'),p.label(S+38,200,w-76,110,P('big'),'p_large',p.WHITE,'left',u.NOS))
    c+=('<control type="grouplist"><visible>'+u.neg(u.has('big'))+'</visible><left>%d</left><top>200</top><width>%d</width><height>110</height><orientation>horizontal</orientation>'
        '<itemgap>16</itemgap><usecontrolcoords>true</usecontrolcoords>'%(S+38,w-76)+
        '<control type="label"><width>auto</width><scroll>false</scroll><height>110</height><font>p_large</font><textcolor>%s</textcolor><label>%s</label></control>'%(p.WHITE,P('number'))+
        '<control type="label"><width>auto</width><scroll>false</scroll><height>90</height><top>20</top><font>p_h3</font><textcolor>%s</textcolor><aligny>bottom</aligny><label>%s</label></control>'%(p.GREY,P('units'))+
        '</control>')
    # percent, size done of total, time left, peak (a value over its small caption)
    x=S+38
    for value,title,cw in (('pct.text','done',160),('done.text','downloaded',340),('left.text','left',215),('peak','peak',0)):
        cw=cw or (w-76-(160+340+215))
        c+=u.text(p,x,324,cw,46,P(value),'p_foot_b')+u.text(p,x,372,cw,36,title.upper(),'p_cap',p.GREY)
        x+=cw
    full=u.has('can.where')
    has_graph=_all(u.has('graph'),u.neg(u.has('note')))
    c+=p.image(S+px,py,pw,ph,P('graph'),p.WHITE,'<visible>%s</visible>'%has_graph,'>stretch')
    axis=''.join(u.text(p,S+px+pw+12,py+round(ph*g)-20,w-px-pw-50,40,P('axis%d'%i),'p_cap',p.GREY) for i,g in enumerate((.25,.5,.75)))
    axis+=u.text(p,S+px,py+ph+8,400,40,P('from'),'p_cap',p.GREY)+u.text(p,S+px+pw-300,py+ph+8,300,40,'now','p_cap',p.GREY,'right')
    c+='<control type="group"><visible>%s</visible>%s</control>'%(has_graph,axis)
    c+=u.text(p,S+px,py,pw,ph,P('wait'),'p_sub',p.GREY,'center').replace('<scroll>false</scroll>','<aligny>center</aligny><scroll>false</scroll><visible>%s</visible>'%_all(u.neg(u.has('graph')),u.neg(u.has('note'))),1)
    c+=_seen(_all(u.has('note'),u.neg(full)),u.paragraph(p,S+px+20,py+90,w-76-40,160,P('note'),'p_sub',align='center'))
    # Phone full: no graph, so the bar moves up and the three buttons stand under each other.
    c+=('<control type="group"><animation type="conditional" condition="%s" effect="slide" start="0,0" end="0,-%d" time="0">Conditional</animation>%s</control>'
        %(full,py+ph+80-FULL[0],u.id_bar(p,BAR,S+38,py+ph+80,w-76,16,P('tint'),texture='pill16.png',border=8)))
    c+=_seen(full,u.text(p,S+38,FULL[1],w-76,48,P('needs'),'p_foot',p.GREY))
    pause_on,cancel_on=u.has('can.pause'),u.has('can.cancel')
    half=(w-76-24)//2
    # One control for each button in every state, so a press always finds the right one. On a full phone Try again and Cancel move into a stack with Where downloads go between them.
    y,wide,aside=py+ph+120,(w-76)*100/half,(half+24)//2
    buttons=_capsule(p,PAUSE,S+38,half,P('pause.label'),p.WHITE,pause_on,strong=u.has('big'),full=(aside,FULL[2]-y,wide))
    buttons+=_capsule(p,CANCEL,S+38+half+24,half,t('Cancel'),RED,cancel_on,half+24,u.neg(pause_on),other='cancel.label',full=(-aside,FULL[2]+2*HIT-y,wide))   # no Pause (Premiumize cloud cannot pause): Cancel moves into its place
    c+=_seen(full,''.join(p.image(S+38,FULL[2]+i*HIT+11,w-76,96,p.MEDIA+'pill_96.png',p.ACCENT if not i else u.SURF2,'',border=48)+u.text(p,S+38,FULL[2]+i*HIT+11,w-76,96,label,'p_foot_b',ink,'center')
                          for i,(label,ink) in enumerate(((P('pause.label'),p.WHITE),(t('Where downloads go'),p.WHITE),(t('Cancel'),RED)))))
    c+='<control type="group"><top>%d</top>%s</control>'%(y,buttons)+_seen(full,_button(WHERE,S+38,FULL[2]+HIT,w-76,HIT))
    return '<control type="group"><width>%d</width><height>%d</height><visible>%s</visible>%s</control>'%(p.WIDTH,CARD_H,_all(RUN,u.has('title')),c)


def full_note(p):
    """Board mobile-15b: what to do, in small words under the card of a download that has no room. That card ends higher than its place in the list."""
    return u.group(p,190,u.paragraph(p,p.SIDE+20,FULL_H+20-CARD_H,p.WIDTH-2*p.SIDE-40,170,u.P('note'),'p_foot'),_all(RUN,u.has('title'),u.has('can.where')))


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
    b+=_poster(p,k+'poster',S+30,23,96,144,'poster16.png')
    b+=u.text(p,S+150,18,w-150-230,60,P(k+'title'),'p_body')
    # Carried on stands beside the row's words; every other state is said by the pill alone (the words would say the same).
    b+=_seen(u.neg(u.has(k+'chip')),u.text(p,S+150,80,w-150-40,44,P(k+'sub'),'p_foot',p.GREY))+_seen(_tone(k+'chip','gn'),u.text(p,S+150,80,w-150-310,44,P(k+'sub'),'p_foot',p.GREY))
    b+=_chip(p,k+'chip',S+150,79,w-190,tones=[x for x in TONES if x[0]!='gn'])+_chip(p,k+'chip',S+w-300,79,260,align='right',tones=[x for x in TONES if x[0]=='gn'])
    b+=u.text(p,S+w-210,18,170,58,P(k+'pct'),'p_foot_b',p.WHITE,'right')
    b+=u.id_bar(p,OTHER_BAR+n,S+150,140,w-150-40,12,P(k+'tint'),texture='pill11.png',border=6)
    b+=_button(OTHER+n,S,0,w,190)
    return u.group(p,190,b,_all(RUN,u.has(k+'title')))


def queued_row(p,n):
    S,w=p.SIDE,p.WIDTH-2*p.SIDE
    P=u.P
    k='next.%d.'%n
    b=u.row_back(p,k,w,160)+u.text(p,S+38,26,w-76-230,60,P(k+'title'),'p_body')+u.text(p,S+38,86,w-76-230,44,P(k+'line'),'p_foot',p.GREY)
    b+='<control type="group"><visible>%s</visible>%s</control>'%(u.has(k+'start'),u.link(p,START+n,S+w-38-300,21,300,HIT,t('Start now'),font='p_foot_b'))
    return u.group(p,160,b,_all(RUN,u.has(k+'title')))


def _went(p,k,x,y,w):
    """How far a finished, stopped or failed transfer came (screen 6): green, orange, red. Nothing where no percent is known.
    Kodi does not read a bar's percent from a window property (rig, 2026-12-30: it stayed empty), so the page sets it: hist_bars."""
    pct='Window().Property(%spct)'%k
    out=''
    for first,ink,cond in zip(HIST_BAR,(p.GREEN,u.ORANGE,RED),(_done(k),_all(u.neg(_done(k)),_stopped(k)),_all(u.neg(_done(k)),u.neg(_stopped(k))))):
        out+=_seen(cond,u.id_bar(p,first+int(k.split('.')[1]),x,y,w,11,ink,texture='pill11.png',border=6))
    return _seen(_all(u.has(k+'pct'),'!String.IsEqual(%s,0)'%pct),out)


def hist_bars(props):
    """[(control, percent)] of the History rows' bars, for the page to set after its properties."""
    return [(first+n,float(props.get('hist.%d.pct'%n) or 0)) for first in HIST_BAR for n in range(1,HISTS+1)]


def _done(k):return 'String.IsEqual(Window().Property(%stone),ok)'%k
def _stopped(k):return 'String.IsEqual(Window().Property(%sstopped),true)'%k      # by a person: grey, not red. Never by its word: the page is made once, for every language


def history_row(p,n):
    S,w=p.SIDE,p.WIDTH-2*p.SIDE
    P=u.P
    k='hist.%d.'%n
    head=u.group(p,99,u.text(p,S+10,0,w-20,62,P(k+'head'),'p_pill',p.GREY),_all(HIST,u.has(k+'head')))
    b=u.row_back(p,k,w,200)+p.surface(S+30,52,96,96,'r21.png',P(k+'tint'),21)+_poster(p,k+'poster',S+30,28,96,144,'poster16.png')
    failed=_all(u.neg(_done(k)),u.neg(_stopped(k)))
    long=_all(failed,u.has('failed.long'))
    for cond,word in ((u.neg(long),STATE_W),(long,FAILED_W)):b+=_seen(cond,u.text(p,S+150,18,w-150-40-word,60,P(k+'title'),'p_body'))
    act,long=u.has(k+'act'),u.has('act.long')
    cloud='String.StartsWith(Window().Property(%ssub),%s)'%(k,CLOUD)
    for cond,wide in ((_all(act,long),SUB_W[0]),(_all(act,u.neg(long),u.neg(cloud)),SUB_W[1]),(u.neg(act),SUB_W[2])):b+=_seen(cond,u.text(p,S+150,80,wide,44,P(k+'sub'),'p_foot',p.GREY))
    b+=_seen(_all(act,u.neg(long),cloud),u.text(p,S+150,80,SUB_W[1],44,CLOUD.replace(' cloud','')+' at $INFO[Window().Property(%spct)]%%'%k,'p_foot',p.GREY))
    for ink,cond,word in ((p.GREEN,_done(k),STATE_W),(p.GREY,_all(u.neg(_done(k)),_stopped(k)),STATE_W),(RED,failed,FAILED_W)):
        b+=_seen(cond,u.text(p,S+w-40-word,18,word,50,P(k+'status'),'p_foot_b',ink,'right'))
    b+=_went(p,k,S+150,146,w-150-290)
    b+='<control type="group"><visible>%s</visible>%s</control>'%(u.has(k+'act'),u.link(p,HACT+n,S+w-38-210,74,210,HIT,'$INFO[Window().Property(%sact)]'%k,font='p_foot_b'))
    return head+u.group(p,200,b,_all(HIST,u.has(k+'title')))


def page(p):
    S,W,w=p.SIDE,p.WIDTH,p.WIDTH-2*p.SIDE
    P=u.P
    head=p.backdrop()+p.nav_button(BACK,S,36,'chevron-left.png',t('Close'),'<ondown>%d</ondown>'%TAB_RUN)
    head+=u.text(p,S,160,w,110,t('Transfers'),'p_large')+u.text(p,S,268,w,56,P('headline'),'p_sub',p.GREY)
    rows=box(p)+top_card(p)+full_note(p)+empty_card(p)
    rows+=header(p,'ALSO RUNNING',_all(RUN,u.has('other.1.title')))+''.join(other_row(p,n) for n in range(1,OTHERS+1))
    rows+=header(p,'QUEUED',_all(RUN,u.has('next.1.title')))+''.join(queued_row(p,n) for n in range(1,NEXT+1))
    rows+=''.join(history_row(p,n) for n in range(1,HISTS+1))
    rows+=u.group(p,320,u.card(p,S,0,w,260)+u.text(p,S+38,90,w-76,70,P('hist.empty'),'p_sub',p.GREY,'center'),_all(HIST,u.has('hist.empty')))
    listing=('<control type="grouplist" id="%d"><top>490</top><width>%d</width><bottom>0</bottom><orientation>vertical</orientation>'
             '<usecontrolcoords>true</usecontrolcoords><onup>%d</onup>%s</control>')%(LIST,W,TAB_RUN,rows)
    return '<?xml version="1.0" encoding="UTF-8"?>\n<!-- Version 1.1: approved Transfers board (docs/design/transfers-page-mockups.html) -->\n<window><defaultcontrol always="true">9001</defaultcontrol><controls>'+head+tabs(p)+listing+'</controls></window>'


def files(p):return {p.FOLDER+'/'+WINDOW:page(p).encode()}
