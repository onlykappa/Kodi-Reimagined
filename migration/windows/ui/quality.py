"""Windows-only landscape quality picker (after Stream or Download of a movie or an episode).

The shared card (pages.stream_quality_sheet, boards G, J, K, DEC-102) is a phone card at the foot of a poster page.
Here it is the same card as the wide Stream / Download page (watch.py): poster at the left, the four quality boxes
in two rows at the right, Cancel, and the footer note. Keeps the shared contract: boxes 9801-9804 (4K, 1080p, 720p, SD),
Cancel 9811 (9813 while one is opening), outside tap 9812, and every window property stream_quality.props fills
(title, sub, poster, glow, head, hint, note, busy, busy_word, q.N.label/off/tag/kind/size/on/seeders/tone).
"""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
sys.path.insert(0, str(HERE))
import portrait as p
import watch

W, H = watch.W, watch.H
CARD_W, CARD_H, CARD_X, CARD_Y, PAD, POSTER = watch.CARD_W, watch.CARD_H, watch.CARD_X, watch.CARD_Y, watch.PAD, watch.POSTER
GREEN, DIM_OFF, DIM_BUSY, BLUE = 'FF30D158', 'A62C2C2E', 'B32C2C2E', 'FF0A84FF'
GAP, BOX_H = 20, 124
LOADER_DELAY = 1500


def prop(key):
    return '$INFO[Window().Property(%s)]' % key


def has(key):
    return '!String.IsEmpty(Window().Property(%s))' % key


def empty(key):
    return 'String.IsEmpty(Window().Property(%s))' % key


def is_(key, value):
    return 'String.IsEqual(Window().Property(%s),%s)' % (key, value)


def vis(cond):
    return '<visible>%s</visible>' % cond


def box(n, x, y, w, busy):
    q = 'q.%d.' % n
    best, on, off, seeds = is_(q + 'kind', 'best'), has(q + 'on'), has(q + 'off'), has(q + 'seeders')
    out = p.image(x, y, w, BOX_H, p.MEDIA + 'qc_box.png', p.SURFACE, border=62)
    out += p.image(x, y, w, BOX_H, p.MEDIA + 'qc_box.png', '2930D158', vis(best), border=62)
    out += p.image(x, y, w, BOX_H, p.MEDIA + 'qc_box_line.png', GREEN, vis(best), border=62)
    label = lambda top, text, font, color, cond: p.label(x, y + top, w, 44, text, font, color, 'center', '<scroll>false</scroll>' + vis(cond))
    if busy:
        out += label(12, '[B]%s[/B]' % prop(q + 'label'), 'wd_heading', p.WHITE, empty(q + 'on'))
        # The spinner and the name are one centred row, so the pair sits in the middle of the box whatever the name's width
        # (4K, 1080p, 720p, SD). The spinner takes its place at once and fades in after LOADER_DELAY, so the name never slides.
        out += ('<control type="grouplist"><left>%d</left><top>%d</top><width>%d</width><height>44</height><orientation>horizontal</orientation>'
                '<align>center</align><itemgap>14</itemgap><usecontrolcoords>true</usecontrolcoords>%s' % (x, y + 12, w, vis(on)) +
                '<control type="group"><width>40</width><height>44</height>'
                '<animation type="Visible" effect="fade" start="0" end="100" delay="%d" time="250">Visible</animation>' % LOADER_DELAY +
                '<control type="image"><left>0</left><top>2</top><width>40</width><height>40</height><texture colordiffuse="40FFFFFF">%sqc_track.png</texture></control>' % p.MEDIA +
                '<control type="image"><left>0</left><top>2</top><width>40</width><height>40</height><texture colordiffuse="%s">%sqc_arc.png</texture>'
                '<animation effect="rotate" end="-360" center="auto" time="900" tween="linear" loop="true" reversible="false" condition="true">Conditional</animation></control></control>' % (BLUE, p.MEDIA) +
                '<control type="label"><width>auto</width><height>44</height><font>wd_heading</font><textcolor>FFFFFFFF</textcolor><aligny>center</aligny><scroll>false</scroll>'
                '<label>[B]%s[/B]</label></control></control>' % prop(q + 'label'))
        out += label(66, prop(q + 'size'), 'wd_caption', p.GREY, empty(q + 'on'))
        out += label(66, prop('busy_word'), 'wd_caption', p.WHITE, on)
        out += p.image(x, y, w, BOX_H, p.MEDIA + 'qc_box.png', DIM_BUSY, vis(empty(q + 'on')), border=62)
    else:
        out += label(16, '[B]%s[/B]' % prop(q + 'label'), 'wd_heading', p.WHITE, empty(q + 'seeders'))
        out += label(68, prop(q + 'size'), 'wd_caption', p.GREY, empty(q + 'seeders'))
        out += label(6, '[B]%s[/B]' % prop(q + 'label'), 'wd_heading', p.WHITE, seeds)
        out += label(48, prop(q + 'size'), 'wd_caption', p.GREY, seeds)
        for tone, color in (('hi', GREEN), ('mid', 'FFFF9F0A'), ('lo', 'FFFF453A')):
            out += label(80, '[B]%s[/B]' % prop(q + 'seeders'), 'wd_caption', color, is_(q + 'tone', tone) + ' + ' + seeds)
        out += p.image(x, y, w, BOX_H, p.MEDIA + 'qc_box.png', DIM_OFF, vis(off), border=62)
        nav = {1: '<onright>9802</onright><ondown>9803</ondown><onup>9811</onup>', 2: '<onleft>9801</onleft><ondown>9804</ondown><onup>9811</onup>',
               3: '<onright>9804</onright><onup>9801</onup><ondown>9811</ondown>', 4: '<onleft>9803</onleft><onup>9802</onup><ondown>9811</ondown>'}[n]
        out += ('<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height>'
                '<texturefocus border="62" colordiffuse="3AFFFFFF">%sqc_box.png</texturefocus><texturenofocus />%s</control>' % (9800 + n, x, y, w, BOX_H, p.MEDIA, nav))
    pill = has(q + 'tag') + ' + ' + best
    out += (p.image(x + (w - 170) // 2, y - 20, 170, 40, p.MEDIA + 'qc_tag.png', GREEN, vis(pill), border=20) +
            p.label(x + (w - 170) // 2, y - 20, 170, 40, '[B]%s[/B]' % prop(q + 'tag'), 'wd_caption', 'FF000000', 'center', '<scroll>false</scroll>' + vis(pill)))
    return out


def card_state(busy):
    right = CARD_X + 2 * PAD + POSTER[0]
    inner_w = CARD_W - POSTER[0] - 3 * PAD
    bw = (inner_w - GAP) // 2
    grid_y = CARD_Y + PAD + 190
    boxes = ''.join(box(n, right + (n - 1) % 2 * (bw + GAP), grid_y + (n - 1) // 2 * (BOX_H + GAP), bw, busy) for n in (1, 2, 3, 4))
    cancel_y = grid_y + 2 * BOX_H + GAP + 22
    cancel_id = 9813 if busy else 9811
    cancel = p.pill_button(cancel_id, right, cancel_y, inner_w, 72, 'Cancel', [], 'glass', '', '<onup>9803</onup><ondown>9814</ondown>').replace('p_btn', 'wd_button')
    if busy:
        cancel = cancel.replace('FFFFFFFF', 'FFFF453A')
    note = '' if busy else p.label(right, CARD_Y + CARD_H - 78, inner_w, 30, prop('note'), 'wd_caption', p.GREY, 'left', '<scroll>false</scroll>')
    change = '' if busy else ('<control type="button" id="9814"><left>%d</left><top>%d</top><width>%d</width><height>36</height><texturefocus border="18" colordiffuse="1AFFFFFF">%sqc_btn.png</texturefocus><texturenofocus /><onup>9811</onup><visible>%s</visible></control>'
                             % (right, CARD_Y + CARD_H - 81, inner_w, p.MEDIA, has('save')))
    return '<control type="group">%s%s%s%s%s</control>' % (vis(has('busy') if busy else empty('busy')), boxes, cancel, note, change)


# Owner 2026-12-21 (3:2, 1280 canvas): the card sat near the top. screenshape.centre_dialog wraps a flat card, but this one holds groups placed by their children (no top of
# their own), so it was skipped. The card goes in a group centred on the canvas, as watch.hold_xml does; the backdrop, glow and outside tap stay full-canvas. No change on 16:9.
CENTRED = '<control type="group"><left>0</left><centertop>50%%</centertop><width>%d</width><height>%d</height>' % (W, H)


def centred(body):
    return CENTRED + body + '</control>'


def quality_xml():
    right = CARD_X + 2 * PAD + POSTER[0]
    inner_w = CARD_W - POSTER[0] - 3 * PAD
    glow = p.image(-300, -500, 2400, 2000, prop('glow'), 'FFFFFFFF', vis(has('glow')), '>stretch')
    poster = (p.image(CARD_X + PAD, CARD_Y + PAD, POSTER[0], POSTER[1], p.MEDIA + 'white.png', p.SURFACE2, diffuse=p.MEDIA + 'poster_mask.png') +
              p.image(CARD_X + PAD, CARD_Y + PAD, POSTER[0], POSTER[1], prop('poster'), 'FFFFFFFF', vis(has('poster')), '>scale', p.MEDIA + 'poster_mask.png', background=True))
    text = (p.label(right, CARD_Y + PAD - 6, inner_w, 50, '[B]%s[/B]' % prop('title'), 'wd_heading', p.WHITE, 'left', '<scroll>false</scroll>') +
            p.label(right, CARD_Y + PAD + 40, inner_w, 34, prop('sub'), 'wd_caption', p.GREY, 'left', '<scroll>false</scroll>') +
            p.label(right, CARD_Y + PAD + 84, inner_w, 40, '[B]%s[/B]' % prop('head'), 'wd_body', p.WHITE, 'left', '<scroll>false</scroll>') +
            p.label(right, CARD_Y + PAD + 120, inner_w, 34, prop('hint'), 'wd_caption', p.GREY, 'left', '<scroll>false</scroll>'))
    outside = '<control type="button" id="9812"><left>0</left><top>0</top><width>%d</width><height>%d</height><texturefocus /><texturenofocus /></control>' % (W, H)
    anim = '<animation effect="fade" start="100" end="0" time="160">WindowClose</animation>'
    body = (p.image(0, 0, W, H, p.MEDIA + 'white.png', 'FF000000') + glow + p.image(0, 0, W, H, p.MEDIA + 'white.png', '66000000') + outside +
            centred(p.image(CARD_X, CARD_Y, CARD_W, CARD_H, p.MEDIA + 'qc_card.png', 'F52C2C2E', border=96) + poster + text + card_state(False) + card_state(True)))
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<window type="dialog"><defaultcontrol always="true">9801</defaultcontrol><controls>'
            '<control type="group">%s%s</control></controls></window>\n') % (anim, body)


def install(skin):
    skin = Path(skin)
    target = skin / '1080i'
    if not target.is_dir():
        raise ValueError('Stage the generated application skin first')
    (target / 'IOSStreamQuality.xml').write_text(quality_xml(), encoding='utf-8')
    return ['IOSStreamQuality.xml']
