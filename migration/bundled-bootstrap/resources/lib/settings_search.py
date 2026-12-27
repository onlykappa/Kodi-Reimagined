"""Search Settings, the index: every setting the search can find, as (label, breadcrumb, action). Page rows come from
settings_page.py, and every visible setting in Kodi's own settings.xml (special://xbmc/system/settings/settings.xml).
The matching is settings_find.py; the page is settings_search.py at the add-on root."""
import xml.etree.ElementTree as ET
import settings_find
from reimagined_words import t

KODI_SETTINGS='special://xbmc/system/settings/settings.xml'
# Kodi settings section id -> the window that shows it (the same windows the Settings rows open).
SECTIONS={'system':'systemsettings','player':'playersettings','media':'mediasettings','interface':'interfacesettings',
          'services':'servicesettings'}   # no PVR & Live TV or Games: not in the app (owner, 2026-11-12)
HIDDEN_LEVEL=4   # Kodi's internal settings, never shown in its own pages

def page_entries(settings_page):
 """[(label, section, actions)] for every row of Settings, Customisation and Library."""
 out=[(r[1],'Settings',r[2]) for group in settings_page.ROOT for r in group]
 out+=[(r[1],settings_find.crumb('Customisation',title),r[2]) for title,rows,_ in settings_page.CUSTOM for r in rows]
 out+=[(r[1],settings_find.crumb('Library',title),r[2]) for title,rows,_ in settings_page.LIBRARY for r in rows]
 import os
 out+=settings_page.reimagined_entries(os.name=='nt')   # Streaming, Providers, Where downloads go and the rest, in their new place (Reimagined settings)
 out+=account_entries(settings_page)
 return out

def account_entries(settings_page):
 """[(label, breadcrumb, action)] for the Watch history services on the Accounts page (board docs/design/simkl-mockups.html): Watch history, Trakt, Simkl and the Simkl page's own switches.
 Simkl's page sends a person who is not signed in to the Simkl sign-in, so one action serves both."""
 import simkl_page_ui
 accounts=settings_page.accounts
 where=settings_find.crumb('Accounts',t(accounts.SECTIONS[accounts.WATCH]))
 out=[('Watch history','Accounts',settings_page.ACCOUNTS),('Trakt',where,settings_page.ACCOUNTS),('Simkl',where,accounts.SIMKL_PAGE)]
 out+=[(title,settings_find.crumb('Accounts','Simkl'),accounts.SIMKL_PAGE) for _,title,_,_,_ in simkl_page_ui.SWITCHES]
 return out

def kodi_entries(xml_text,localize):
 """[(label, 'Section › Category', action)] for each visible setting in Kodi's settings.xml; localize(id) -> text."""
 try:root=ET.fromstring(xml_text)
 except ET.ParseError:return []
 def text(node):
  value=node.get('label','')
  try:value=localize(int(value)) if value.isdigit() else value
  except Exception:value=''
  return ' '.join(str(value or '').split())
 out=[]
 for section in root.findall('section'):
  window=SECTIONS.get(section.get('id'))
  if not window:continue
  for category in section.findall('category'):
   where=settings_find.crumb(text(section),text(category))
   # Our own page for the category (settings_category.py), never Kodi's own window with its pills (owner, 2026-11-30); a setting's result opens the page on that row.
   action=lambda setting='',section_id=section.get('id'),category_id=category.get('id'):'RunScript(service.kodi.ios.bootstrap,settings_category,%s,%s%s)'%(section_id,category_id,','+setting if setting else '')
   out.append((text(category),text(section),action()))
   for setting in category.iter('setting'):
    level=setting.findtext('level')
    if level and level.strip().isdigit() and int(level)>=HIDDEN_LEVEL:continue
    label=text(setting)
    if label:out.append((label,where,action(setting.get('id') or '')))
 return out
