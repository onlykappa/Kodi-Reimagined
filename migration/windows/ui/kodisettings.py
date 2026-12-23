"""Windows-only: the look of Kodi's own settings windows (approved boards 1-6 and 12 of migration/windows/mockups/kodi-settings-windows-proposed.html).

settingscat.py already puts the categories along the top as chips. This adds what the boards show on top of that: a plain black page (no Fuse gradient), the settings panel as one
rounded dark card, on/off settings drawn as switches, and rows a little lower. The edits are on Fuse's own XML, each one asserted to match exactly once, so a skin update that moves
the text fails loudly instead of being skipped. Ids, actions and values are Kodi's.
"""
from pathlib import Path

PORTRAIT = 'special://skin/extras/portrait/'
BLACK = ('    <control type="image">\n      <left>-1000</left><top>-1000</top><width>4000</width><height>4000</height>\n'
         '      <texture colordiffuse="FF000000">%swhite.png</texture>\n    </control>\n' % PORTRAIT)
BACKGROUND = '    <include>Background</include>\n'
SWITCH = ('              <radiowidth>112</radiowidth>\n              <radioheight>50</radioheight>\n'
          '              <textureradioonnofocus colordiffuse="FFFFFFFF">%stoggle_on.png</textureradioonnofocus>\n'
          '              <textureradiooffnofocus colordiffuse="FFFFFFFF">%stoggle_off.png</textureradiooffnofocus>\n'
          '              <textureradioonfocus colordiffuse="FFFFFFFF">%stoggle_on.png</textureradioonfocus>\n'
          '              <textureradiooffocus colordiffuse="FFFFFFFF">%stoggle_off.png</textureradiooffocus>\n'
          '              <textureradioondisabled colordiffuse="66FFFFFF">%stoggle_on.png</textureradioondisabled>\n'
          '              <textureradiooffdisabled colordiffuse="66FFFFFF">%stoggle_off.png</textureradiooffdisabled>\n') % ((PORTRAIT,) * 6)
SWITCH = SWITCH.replace('textureradiooffocus', 'textureradioofffocus')


# Every radio button in Fuse (settings rows, Skin settings, add-on settings, dialogs) becomes a switch: the defaults and the dialog variant.
DEFAULT_RADIO = (
    '        <radiowidth>86</radiowidth>\n        <radioheight>28</radioheight>\n        <texturenofocus/>\n'
    '        <textureradioondisabled colordiffuse="main_fg_12">buttons/check-on.png</textureradioondisabled>\n'
    '        <textureradiooffdisabled colordiffuse="main_fg_12">buttons/check-off.png</textureradiooffdisabled>\n'
    '        <textureradioonfocus colordiffuse="$VAR[ColorSelected]">buttons/check-on.png</textureradioonfocus>\n'
    '        <textureradioofffocus colordiffuse="$VAR[ColorSelected]">buttons/check-off.png</textureradioofffocus>\n'
    '        <textureradioonnofocus colordiffuse="main_fg_70">buttons/check-on.png</textureradioonnofocus>\n'
    '        <textureradiooffnofocus colordiffuse="main_fg_70">buttons/check-off.png</textureradiooffnofocus>\n')
DEFAULT_SWITCH = (
    '        <radiowidth>112</radiowidth>\n        <radioheight>50</radioheight>\n        <texturenofocus/>\n'
    '        <textureradioondisabled colordiffuse="66FFFFFF">%stoggle_on.png</textureradioondisabled>\n'
    '        <textureradiooffdisabled colordiffuse="66FFFFFF">%stoggle_off.png</textureradiooffdisabled>\n'
    '        <textureradioonfocus colordiffuse="FFFFFFFF">%stoggle_on.png</textureradioonfocus>\n'
    '        <textureradioofffocus colordiffuse="FFFFFFFF">%stoggle_off.png</textureradioofffocus>\n'
    '        <textureradioonnofocus colordiffuse="FFFFFFFF">%stoggle_on.png</textureradioonnofocus>\n'
    '        <textureradiooffnofocus colordiffuse="FFFFFFFF">%stoggle_off.png</textureradiooffnofocus>\n') % ((PORTRAIT,) * 6)
DIALOG_RADIO = (
    '        <textureradioondisabled colordiffuse="$VAR[Color_DialogBorder]">buttons/check-on.png</textureradioondisabled>\n'
    '        <textureradiooffdisabled colordiffuse="$VAR[Color_DialogBorder]">buttons/check-off.png</textureradiooffdisabled>\n'
    '        <textureradioonnofocus colordiffuse="dialog_fg_70">buttons/check-on.png</textureradioonnofocus>\n'
    '        <textureradiooffnofocus colordiffuse="dialog_fg_70">buttons/check-off.png</textureradiooffnofocus>\n')
DIALOG_SWITCH = (
    '        <textureradioondisabled colordiffuse="66FFFFFF">%stoggle_on.png</textureradioondisabled>\n'
    '        <textureradiooffdisabled colordiffuse="66FFFFFF">%stoggle_off.png</textureradiooffdisabled>\n'
    '        <textureradioonnofocus colordiffuse="FFFFFFFF">%stoggle_on.png</textureradioonnofocus>\n'
    '        <textureradiooffnofocus colordiffuse="FFFFFFFF">%stoggle_off.png</textureradiooffnofocus>\n') % ((PORTRAIT,) * 4)


EDITS = {
    # PC #105: a muted volume bar stayed on screen for ten minutes (Kodi keeps the dialog open while muted by design), covering the tab bar. The banner fades out
    # 2.5 s after it is muted (or at the lowest volume), whatever Kodi does with the dialog behind it.
    'DialogVolumeBar.xml': [('<animation effect="fade" start="100" end="0" time="200">WindowClose</animation>',
                             '<animation effect="fade" start="100" end="0" time="200">WindowClose</animation>'
                             '<animation effect="fade" start="100" end="0" delay="2500" time="300" condition="Player.Muted | String.StartsWith(Player.Volume,-60)">Conditional</animation>')],
    # Yes/No, OK, progress and three-answer questions: kodiconfirm.py draws them.
    'Includes_Dimensions.xml': [
        ('    <include name="Dimension_DialogConfirm">\n        <centerleft>50%</centerleft>\n        <centertop>50%</centertop>\n        <height>600</height>\n        <width>1280</width>',
         '    <include name="Dimension_DialogConfirm">\n        <centerleft>50%</centerleft>\n        <centertop>50%</centertop>\n        <height>520</height>\n        <width>900</width>'),
    ],
    # Dialogs never take the blurred artwork of the page behind them (a purple tint from TMDb Helper's default blur); they use the flat card.
    'Includes_Expressions.xml': [('<expression name="Exp_DialogTheme_IsAdaptive">[$EXP[Exp_TMDbHelper_IsBlur] + Skin.String(Background.DialogImage,Adaptive)]</expression>',
                                  '<expression name="Exp_DialogTheme_IsAdaptive">false</expression>')],
    'Includes_Defaults.xml': [(DEFAULT_RADIO, DEFAULT_SWITCH), (DIALOG_RADIO, DIALOG_SWITCH)],
    'SettingsCategory.xml': [
        (BACKGROUND, BLACK),
    ],
    'SkinSettings.xml': [(BACKGROUND, BLACK)],
    'SettingsProfile.xml': [(BACKGROUND, BLACK)],
    'Includes_Settings.xml': [
        ('            <onright>60</onright>\n            <pagecontrol>60</pagecontrol>\n            <top>20</top>\n            <left>20</left>\n            <right>20</right>\n            <bottom>20</bottom>',
         '            <onright>60</onright>\n            <pagecontrol>60</pagecontrol>\n            <top>20</top>\n            <left>20</left>\n            <right>52</right>\n            <bottom>20</bottom>'),
        ('            <texture border="20" colordiffuse="main_fg_12">common/dialog.png</texture>',
         '            <texture border="72" colordiffuse="FF1C1C1E">%sgroup.png</texture>' % PORTRAIT),
    ],
}


def _edit(text, old, new, where):
    assert text.count(old) == 1, 'Fuse text for %s not found exactly once' % where
    return text.replace(old, new, 1)


def _dialog_plate(text):
    """Every dialog background choice (Blue, Purple, Pink ...) becomes the flat dark grey one: dialogs sit on a plain card like the boards, not on a tinted gradient."""
    import re
    start = text.index('<variable name="Image_SimpleDialogBackground">')
    end = text.index('</variable>', start)
    block = re.sub(r'dialogs/\w+_blur\.png', 'dialogs/coal_blur.png', text[start:end])
    assert block != text[start:end], 'Fuse dialog backgrounds not found'
    return text[:start] + block + text[end:]


def install(skin):
    base = Path(skin) / '1080i'
    done = []
    for name, edits in EDITS.items():
        path = base / name
        text = path.read_text(encoding='utf-8')
        if 'Windows look' in text:
            continue
        for old, new in edits:
            text = _edit(text, old, new, '%s: %s' % (name, old.strip()[:40]))
        head, sep, rest = text.partition('\n') if text.startswith('<?xml') else ('', '', text)
        path.write_text(head + sep + '<!-- Windows look -->\n' + rest, encoding='utf-8')
        done.append(name)
    images = base / 'Includes_Images.xml'
    text = images.read_text(encoding='utf-8')
    if 'Windows look' not in text:
        text = _dialog_plate(text)
        head, sep, rest = text.partition('\n') if text.startswith('<?xml') else ('', '', text)
        images.write_text(head + sep + '<!-- Windows look -->\n' + rest, encoding='utf-8')
        done.append('Includes_Images.xml')
    return done
