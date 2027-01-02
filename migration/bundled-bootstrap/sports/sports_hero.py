"""The two teams at the top of the game page and of its Info / Standings page (owner mockups pages 6 and 8): each team's colour glows behind its
crest, the short name and the record under it, and between them either the start time ("5:15 PM", "Today · in 2 h 10 min") or, in a live game,
"● LIVE", the score and the clock. Shared by sports_game_page.py and sports_game_facts_page.py; sports_game.py fills the properties."""
import status_ui as u

CREST, NAME_LINE = 230, 57
EVENT_LOGO = 250            # an event with no teams (ISSUE-508): its league's logo, centred, in the place of the two crests
TEAM_FORMS = range(1, 4)    # lines the short team names take (a long one wraps, never cut)


def hero_height(lines):
    return 180 + CREST + 40 + NAME_LINE * lines + 60 + 70


def textures(p):
    """A soft round glow (white, fading to nothing): the page tints it with each team's colour."""
    size = 256

    def pixel(x, y):
        d = (((x + .5) / size - .5) ** 2 + ((y + .5) / size - .5) ** 2) ** .5 * 2
        return (255, 255, 255, int(255 * max(0.0, 1 - d) ** 1.1))
    return {'sports_glow.png': p.png(size, size, pixel)}


def glow(p, x, height, side):
    """One team's glow: a picture with the colour in its pixels (sports_glow_file), drawn only while its path property is set, so it can never show white."""
    return p.image(x, -40, 1000, height + 80, u.P(side + '.glow'), p.WHITE, '<visible>' + u.has(side + '.glow') + '</visible>', aspect='>stretch')


def event_height(lines):
    return 190 + EVENT_LOGO + 34 + NAME_LINE * lines + 51 + 16 + 94 + 51 + 80


def event_hero(p):
    """A race or tournament (owner mockup, approved 2026-11-28): the league's logo large and centred where the two crests go, the event's name, the start time
    and, under it, when. Same page, buttons and cards as a team game."""
    out = ''
    for lines in TEAM_FORMS:
        height = event_height(lines)
        x = (p.WIDTH - EVENT_LOGO) // 2
        name_y = 190 + EVENT_LOGO + 34
        card = glow(p, 40, height, 'away')
        card += u.text(p, p.SIDE, 134, 972, 56, u.P('league'), 'p_foot_b', p.GREY, 'center')
        card += p.image(x, 190, EVENT_LOGO, EVENT_LOGO, p.MEDIA + 'avatar_s.png', p.SURFACE2, '<visible>' + u.neg(u.has('away.crest')) + '</visible>')
        card += p.image(x, 190, EVENT_LOGO, EVENT_LOGO, u.P('away.crest'), extra='<visible>' + u.has('away.crest') + '</visible>', aspect='>keep', background=True)
        card += p.textbox(p.SIDE, name_y, 972, NAME_LINE * lines, u.P('away.name'), 'p_h3').replace('<autoscroll>', '<align>center</align><autoscroll>')
        card += u.text(p, p.SIDE, name_y + NAME_LINE * lines, 972, 51, u.P('event.sub'), 'p_foot', p.GREY, 'center')   # the circuit or the course
        card += u.text(p, 190, name_y + NAME_LINE * lines + 67, 700, 94, u.P('clock'), 'p_title', align='center')
        card += u.text(p, 190, name_y + NAME_LINE * lines + 169, 700, 51, u.P('when'), 'p_foot', p.GREY, 'center')
        out += u.group(p, height, card, 'String.IsEqual(Window().Property(hero.lines),%d) + String.IsEqual(Window().Property(event),true)' % lines)
    return out


def hero(p):
    out = ''
    for lines in TEAM_FORMS:
        height = hero_height(lines)
        card = glow(p, -300, height, 'away')
        card += glow(p, 380, height, 'home')
        card += u.text(p, p.SIDE, 134, 972, 56, u.P('league'), 'p_foot_b', p.GREY, 'center')
        for side, x in (('away', 90), ('home', 760)):
            side_xml = p.image(x, 200, CREST, CREST, p.MEDIA + 'avatar_s.png', p.SURFACE2, '<visible>' + u.neg(u.has(side + '.crest')) + '</visible>')
            side_xml += p.image(x, 200, CREST, CREST, u.P(side + '.crest'), extra='<visible>' + u.has(side + '.crest') + '</visible>', aspect='>keep', background=True)
            side_xml += u.text(p, x, 200, CREST, CREST, u.P(side + '.code'), 'p_pill', align='center').replace(
                '</control>', '<visible>' + u.neg(u.has(side + '.crest')) + '</visible></control>')
            side_xml += p.textbox(x - 40, 450, CREST + 80, NAME_LINE * lines, u.P(side + '.name'), 'p_h3').replace('<autoscroll>', '<align>center</align><autoscroll>')
            side_xml += u.text(p, x - 40, 450 + NAME_LINE * lines + 6, CREST + 80, 51, u.P(side + '.record'), 'p_foot', p.GREY, 'center')
            # A tournament or a race weekend has a title and no opponent: only the first side is drawn.
            card += '<control type="group"><visible>%s</visible>%s</control>' % (u.has('home.name') if side == 'home' else 'true', side_xml)
        card += u.text(p, 325, 214, 430, 50, '[B]● LIVE[/B]', 'p_foot_b', 'FFFF453A', 'center').replace(
            '</control>', '<visible>' + u.has('game.live') + '</visible></control>')
        card += u.text(p, 325, 270, 430, 94, u.P('clock'), 'p_title', align='center')
        card += u.text(p, 310, 372, 460, 51, u.P('when'), 'p_foot', p.GREY, 'center')
        out += u.group(p, height, card, 'String.IsEqual(Window().Property(hero.lines),%d) + !String.IsEqual(Window().Property(event),true)' % lines)
    return out + event_hero(p)
