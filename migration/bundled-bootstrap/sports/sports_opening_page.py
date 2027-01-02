"""Approved Sports opening card (docs/design/sports-opening-options.html, owner: "i like this", 2026-11-21): the page behind dimmed, one centered card with the
game first: LIVE on its own line with the league tag under it, the two teams' crests (no circles) each with its short name on one line under it, the stage in
one line ("Opening your game") under one turning ring, "Source 2 of 4" only once a source failed, Cancel. The sliding bar and the clock went on 2026-12-04 (owner: the loader looked cheap). Native choices must remain above this window.

Properties (set by sports_opening.py): live ('1' when the game is on), tag, away.name / away.code / away.logo and home.* (the crest file; the team's code
shows until it is in), stage, sub, failed ('1' after every source failed: the bar and Cancel give way to one button, Back to Sports).
The earlier card (a 720-unit box with the matchup in grey over a hairline bar, floating over an un-dimmed page) is gone: owner, build 623, screenshot IMG_0541."""
import status_ui as u
import pages
from reimagined_words import t
WINDOW='IOSSportsOpening.xml'
CANCEL=9001
BACK=9003
CARD_W=900
PAD=54
INNER=CARD_W-2*PAD
AT=72                                  # the column between the teams ("at")
COLUMN=(INNER-AT)//2                   # each team's column: crest and name centered in it
LOGO=172                               # 64 pt
NAME_FIT=COLUMN-20                     # a short name is used only when it measures under this at its size; else the team's code (never cut, DEC-050)
NAME_FONT,NAME_SIZE='p_pill',40
SHADE='9E000000'                       # the page behind: black at 62 %
LIVE_RED='FFFF453A'
RING=84                                # the working ring (owner, 2026-12-04: one calm ring and one line, no bar)
MARK_W,MARK_GAP=84,18               # the three stage marks
BUTTON=118                             # 44 pt: the smallest hit area


def rows():
    """(name, height) of every row of the card, top to bottom; the card is as tall as they add up to."""
    return [('top',59),('live',44),('tag',40),('gap1',40),('logos',LOGO),('gap2',22),('names',52),('gap3',34),('ring',RING),('gap3b',14),('stage',54),('sub',48),('marks',22),('gap4',22),
            ('buttons',BUTTON),('bottom',54)]


def page(p):
    has=lambda key:u.has(key);P=u.P
    steps=rows()
    card_h=sum(h for _,h in steps)
    left=(p.WIDTH-CARD_W)//2
    top=(p.HEIGHT-card_h)//2
    ok,bad=u.neg(u.has('failed')),u.has('failed')
    y=top;at={}
    for name,h in steps:
        at[name]=y;y+=h
    x=left+PAD;cx=left+CARD_W//2
    body=p.image(0,0,p.WIDTH,p.HEIGHT,p.MEDIA+'white.png',SHADE)   # the page behind is dimmed
    body+=p.surface(left,top,CARD_W,card_h,'round_s.png',p.SURFACE,26)
    # Approved mockup (docs/design/sports-opening-loader-mockups.html): the top of the card is a band washed with each team's colour (away on the left, home on the right),
    # with a crisp lower edge; the part under it (the ring, the line, Cancel) is plain card grey. The glows stay inside the card, and the grey lower part is drawn over
    # whatever the glow texture spills below the band, so the band ends in a clean edge.
    band_h=at['names']+52+16-top
    glow_w=CARD_W*72//100      # a wide, soft wash from each side that fades before the middle
    for tint_key,gx in (('away.glow',left),('home.glow',left+CARD_W-glow_w)):
        body+=p.image(gx,top,glow_w,band_h+90,u.P(tint_key),p.WHITE,'<visible>%s</visible>'%has(tint_key),aspect='>stretch')
    body+=p.surface(left,top+band_h,CARD_W,card_h-band_h,'row_last.png',p.SURFACE,26)   # the lower part of the card, over any spill
    # LIVE, its dot and the tag under it, centered
    body+=('<control type="group"><visible>%s</visible>%s%s</control>')%(has('live'),
        p.image(cx-62,at['live']+11,22,22,p.MEDIA+'dot.png',LIVE_RED),u.text(p,cx-26,at['live'],130,44,'LIVE','p_foot_b',LIVE_RED,'left'))
    body+=u.text(p,x,at['tag'],INNER,40,P('tag'),'p_cap',p.GREY,'center')
    for side,colx in (('away',x),('home',x+COLUMN+AT)):
        key=side+'.'
        lx=colx+(COLUMN-LOGO)//2
        body+=p.image(lx,at['logos'],LOGO,LOGO,P(key+'logo'),p.WHITE,'<aspectratio>keep</aspectratio><visible>%s</visible>'%has(key+'logo'))
        body+='<control type="group"><visible>%s</visible>%s</control>'%(u.neg(has(key+'logo')),u.text(p,colx,at['logos'],COLUMN,LOGO,P(key+'code'),'p_h3',p.GREY,'center'))
        body+=u.text(p,colx,at['names'],COLUMN,52,P(key+'name'),NAME_FONT,p.WHITE,'center')
    body+=u.text(p,x+COLUMN,at['logos'],AT,LOGO,'at','p_sub',p.GREY,'center')
    body+=u.text(p,x,at['stage'],INNER,54,P('stage'),NAME_FONT,p.WHITE,'center')
    body+=u.text(p,x,at['sub'],INNER,48,P('sub'),'p_foot',p.GREY,'center')
    # Owner-approved 2026-12-06 (docs/design/streaming-first-run-open-mockups.html, screens 3 and 4): three stage marks under the line (finding, opening, starting); property `step` is 1, 2 or 3
    for n in range(3):
        mx=cx-(3*MARK_W+2*MARK_GAP)//2+n*(MARK_W+MARK_GAP)
        body+=p.image(mx,at['marks']+7,MARK_W,8,p.MEDIA+'white.png','33FFFFFF','<visible>%s</visible>'%ok)
        body+=p.image(mx,at['marks']+7,MARK_W,8,p.MEDIA+'white.png',p.WHITE,'<visible>%s + Integer.IsGreater(Window.Property(step),%d)</visible>'%(ok,n))
    # one ring that turns while the game opens (the same ring.png as the Searching card); a red '!' in its place once every source failed
    body+='<control type="group"><visible>%s</visible>%s</control>'%(ok,p.image(cx-RING//2,at['ring'],RING,RING,p.MEDIA+'ring.png','FF0A84FF',
        '<animation effect="rotate" end="-360" center="auto" time="1000" loop="true" reversible="false" condition="true">Conditional</animation>'))
    body+='<control type="group"><visible>%s</visible>%s%s</control>'%(bad,p.image(cx-RING//2,at['ring'],RING,RING,p.MEDIA+'dot.png',LIVE_RED),u.text(p,cx-RING//2,at['ring'],RING,RING,'!','p_h3',p.WHITE,'center'))
    cancel=(p.image(x,at['buttons'],INNER,BUTTON,p.MEDIA+'pill_%d.png'%BUTTON,'2EEBEBF5',border=BUTTON//2)+
            '<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label>Cancel</label><font>p_btn</font><textcolor>FFFFFFFF</textcolor>'
            '<focusedcolor>FFFFFFFF</focusedcolor><align>center</align><aligny>center</aligny><texturefocus /><texturenofocus /></control>'%(CANCEL,x,at['buttons'],INNER,BUTTON))
    body+='<control type="group"><visible>%s</visible>%s</control>'%(ok,cancel)   # a filled soft-grey capsule, as in the mockup (not an outline)
    body+='<control type="group"><visible>%s</visible>%s</control>'%(bad,p.pill_button(BACK,x,at['buttons'],INNER,BUTTON,t('Back to Sports'),[('','noop')],'primary'))
    return '<?xml version="1.0" encoding="UTF-8"?><window><defaultcontrol>9001</defaultcontrol><controls>%s</controls></window>'%body

def files(p):
    return {p.FOLDER+'/'+WINDOW:page(p).encode()}
