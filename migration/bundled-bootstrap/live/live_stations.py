"""Local station websites by market (data only). A station is offered only when the person's area names its market; its live stream is read from its own web page at run time
(live_providers.station_urls). Streams are not verified here: a station whose page shows none is simply not listed. Each entry: call-sign stem (also what the stream address must
contain), name, network, website."""
# market: (other names for it, ((call, name, network, site), ...))
MARKETS = {
    'seattle': (('tacoma', 'everett', 'bellevue'), (('king', 'KING 5', 'NBC', 'king5.com'), ('komo', 'KOMO 4', 'ABC', 'komonews.com'), ('kiro', 'KIRO 7', 'CBS', 'kiro7.com'), ('kcpq', 'Q13 FOX', 'FOX', 'q13fox.com'),)),
    'portland': (('vancouver wa',), (('kgw', 'KGW 8', 'NBC', 'kgw.com'), ('katu', 'KATU 2', 'ABC', 'katu.com'), ('koin', 'KOIN 6', 'CBS', 'koin.com'), ('kptv', 'FOX 12', 'FOX', 'kptv.com'),)),
    'new york': (('nyc', 'new york city', 'manhattan', 'brooklyn', 'queens', 'bronx'), (('wabc', 'WABC 7', 'ABC', 'abc7ny.com'), ('wnbc', 'WNBC 4', 'NBC', 'nbcnewyork.com'), ('wcbs', 'WCBS 2', 'CBS', 'cbsnews.com/newyork'), ('wnyw', 'FOX 5', 'FOX', 'fox5ny.com'), ('wpix', 'PIX11', 'CW', 'pix11.com'),)),
    'los angeles': (('la', 'hollywood'), (('kabc', 'KABC 7', 'ABC', 'abc7.com'), ('knbc', 'KNBC 4', 'NBC', 'nbclosangeles.com'), ('kcbs', 'KCBS 2', 'CBS', 'cbsnews.com/losangeles'), ('kttv', 'FOX 11', 'FOX', 'foxla.com'), ('ktla', 'KTLA 5', 'CW', 'ktla.com'),)),
    'chicago': ((), (('wls', 'WLS 7', 'ABC', 'abc7chicago.com'), ('wmaq', 'NBC 5', 'NBC', 'nbcchicago.com'), ('wbbm', 'WBBM 2', 'CBS', 'cbsnews.com/chicago'), ('wfld', 'FOX 32', 'FOX', 'fox32chicago.com'), ('wgn', 'WGN 9', 'CW', 'wgntv.com'),)),
    'houston': ((), (('ktrk', 'ABC13', 'ABC', 'abc13.com'), ('kprc', 'KPRC 2', 'NBC', 'click2houston.com'), ('khou', 'KHOU 11', 'CBS', 'khou.com'), ('kriv', 'FOX 26', 'FOX', 'fox26houston.com'),)),
    'dallas': (('fort worth', 'dfw', 'arlington tx'), (('wfaa', 'WFAA 8', 'ABC', 'wfaa.com'), ('kxas', 'NBC 5', 'NBC', 'nbcdfw.com'), ('ktvt', 'CBS 11', 'CBS', 'cbsnews.com/texas'), ('kdfw', 'FOX 4', 'FOX', 'fox4news.com'),)),
    'san antonio': ((), (('ksat', 'KSAT 12', 'ABC', 'ksat.com'), ('kens', 'KENS 5', 'CBS', 'kens5.com'), ('woai', 'News 4 San Antonio', 'NBC', 'news4sanantonio.com'), ('kabb', 'FOX San Antonio', 'FOX', 'foxsanantonio.com'),)),
    'austin': ((), (('kvue', 'KVUE 24', 'ABC', 'kvue.com'), ('kxan', 'KXAN 36', 'NBC', 'kxan.com'), ('keye', 'CBS Austin', 'CBS', 'cbsaustin.com'), ('ktbc', 'FOX 7', 'FOX', 'fox7austin.com'),)),
    'denver': (('aurora co', 'boulder'), (('kusa', '9NEWS', 'NBC', '9news.com'), ('kmgh', 'Denver7', 'ABC', 'denver7.com'), ('kcnc', 'CBS Colorado', 'CBS', 'cbsnews.com/colorado'), ('kdvr', 'FOX31', 'FOX', 'kdvr.com'),)),
    'phoenix': (('mesa', 'scottsdale', 'tempe'), (('kpnx', '12News', 'NBC', '12news.com'), ('knxv', 'ABC15', 'ABC', 'abc15.com'), ('ktvk', 'azfamily 3TV', 'CBS', 'azfamily.com'), ('ksaz', 'FOX 10', 'FOX', 'fox10phoenix.com'),)),
    'las vegas': (('henderson nv',), (('ktnv', 'KTNV 13', 'ABC', 'ktnv.com'), ('ksnv', 'News 3 LV', 'NBC', 'news3lv.com'), ('klas', '8 News NOW', 'CBS', '8newsnow.com'), ('kvvu', 'FOX5 Vegas', 'FOX', 'fox5vegas.com'),)),
    'salt lake city': (('slc', 'provo', 'ogden'), (('ksl', 'KSL 5', 'NBC', 'ksl.com'), ('kutv', 'KUTV 2', 'CBS', 'kutv.com'), ('kstu', 'FOX 13', 'FOX', 'fox13now.com'), ('ktvx', 'ABC4', 'ABC', 'abc4.com'),)),
    'san francisco': (('bay area', 'oakland', 'san jose', 'sf'), (('kgo', 'ABC7 News', 'ABC', 'abc7news.com'), ('kntv', 'NBC Bay Area', 'NBC', 'nbcbayarea.com'), ('kpix', 'KPIX 5', 'CBS', 'cbsnews.com/sanfrancisco'), ('ktvu', 'KTVU FOX 2', 'FOX', 'ktvu.com'),)),
    'san diego': ((), (('kgtv', '10News', 'ABC', '10news.com'), ('knsd', 'NBC 7', 'NBC', 'nbcsandiego.com'), ('kfmb', 'CBS 8', 'CBS', 'cbs8.com'), ('kswb', 'FOX 5', 'FOX', 'fox5sandiego.com'),)),
    'sacramento': (('stockton',), (('kcra', 'KCRA 3', 'NBC', 'kcra.com'), ('kxtv', 'News10', 'ABC', 'news10.com'), ('kovr', 'CBS13', 'CBS', 'cbsnews.com/sacramento'), ('ktxl', 'FOX40', 'FOX', 'fox40.com'),)),
    'atlanta': (('atl',), (('wxia', '11Alive', 'NBC', '11alive.com'), ('wsb', 'WSB-TV 2', 'ABC', 'wsbtv.com'), ('wgcl', 'Atlanta News First', 'CBS', 'atlantanewsfirst.com'), ('waga', 'FOX 5', 'FOX', 'fox5atlanta.com'),)),
    'miami': (('fort lauderdale', 'south florida'), (('wsvn', '7News', 'FOX', 'wsvn.com'), ('wplg', 'Local 10', 'ABC', 'local10.com'), ('wtvj', 'NBC 6', 'NBC', 'nbcmiami.com'), ('wfor', 'CBS Miami', 'CBS', 'cbsnews.com/miami'),)),
    'tampa': (('st petersburg', 'clearwater'), (('wfla', 'WFLA 8', 'NBC', 'wfla.com'), ('wtsp', '10 Tampa Bay', 'CBS', 'wtsp.com'), ('wfts', 'ABC Action News', 'ABC', 'abcactionnews.com'), ('wtvt', 'FOX 13', 'FOX', 'fox13news.com'),)),
    'orlando': (('kissimmee',), (('wesh', 'WESH 2', 'NBC', 'wesh.com'), ('wftv', 'Channel 9', 'ABC', 'wftv.com'), ('wkmg', 'News 6', 'CBS', 'clickorlando.com'), ('wofl', 'FOX 35', 'FOX', 'fox35orlando.com'),)),
    'boston': (('cambridge ma',), (('wcvb', 'WCVB 5', 'ABC', 'wcvb.com'), ('whdh', '7News', 'NBC', 'whdh.com'), ('wbz', 'CBS Boston', 'CBS', 'cbsnews.com/boston'), ('wfxt', 'Boston 25', 'FOX', 'boston25news.com'),)),
    'washington': (('washington dc', 'dc', 'arlington va'), (('wusa', 'WUSA9', 'CBS', 'wusa9.com'), ('wjla', 'ABC7', 'ABC', 'wjla.com'), ('wrc', 'NBC4', 'NBC', 'nbcwashington.com'), ('wttg', 'FOX 5 DC', 'FOX', 'fox5dc.com'),)),
    'philadelphia': (('philly',), (('wpvi', '6abc', 'ABC', '6abc.com'), ('wcau', 'NBC10', 'NBC', 'nbcphiladelphia.com'), ('kyw', 'CBS Philadelphia', 'CBS', 'cbsnews.com/philadelphia'), ('wtxf', 'FOX 29', 'FOX', 'fox29.com'),)),
    'detroit': (('dearborn',), (('wxyz', 'WXYZ 7', 'ABC', 'wxyz.com'), ('wdiv', 'Local 4', 'NBC', 'clickondetroit.com'), ('wjbk', 'FOX 2', 'FOX', 'fox2detroit.com'),)),
    'minneapolis': (('st paul', 'twin cities'), (('kstp', 'KSTP 5', 'ABC', 'kstp.com'), ('kare', 'KARE 11', 'NBC', 'kare11.com'), ('wcco', 'WCCO', 'CBS', 'cbsnews.com/minnesota'), ('kmsp', 'FOX 9', 'FOX', 'fox9.com'),)),
    'st louis': (('saint louis',), (('ksdk', 'KSDK 5', 'NBC', 'ksdk.com'), ('kmov', 'KMOV 4', 'CBS', 'kmov.com'), ('ktvi', 'FOX 2', 'FOX', 'fox2now.com'),)),
    'pittsburgh': ((), (('wpxi', 'WPXI 11', 'NBC', 'wpxi.com'), ('kdka', 'KDKA', 'CBS', 'cbsnews.com/pittsburgh'), ('wtae', 'WTAE 4', 'ABC', 'wtae.com'),)),
    'cleveland': ((), (('wews', 'News 5', 'ABC', 'news5cleveland.com'), ('wkyc', 'WKYC 3', 'NBC', 'wkyc.com'), ('woio', 'Cleveland 19', 'CBS', 'cleveland19.com'), ('wjw', 'FOX 8', 'FOX', 'fox8.com'),)),
    'baltimore': ((), (('wbal', 'WBAL 11', 'NBC', 'wbaltv.com'), ('wjz', 'WJZ', 'CBS', 'cbsnews.com/baltimore'), ('wmar', 'WMAR 2', 'ABC', 'wmar2news.com'), ('wbff', 'FOX 45', 'FOX', 'foxbaltimore.com'),)),
    'kansas city': ((), (('kmbc', 'KMBC 9', 'ABC', 'kmbc.com'), ('kshb', 'KSHB 41', 'NBC', 'kshb.com'), ('kctv', 'KCTV5', 'CBS', 'kctv5.com'), ('wdaf', 'FOX 4', 'FOX', 'fox4kc.com'),)),
    'indianapolis': (('indy',), (('wthr', 'WTHR 13', 'NBC', 'wthr.com'), ('wish', 'WISH 8', 'CBS', 'wishtv.com'), ('wrtv', 'RTV6', 'ABC', 'wrtv.com'), ('wxin', 'FOX 59', 'FOX', 'fox59.com'),)),
    'columbus': (('columbus oh',), (('wbns', '10TV', 'CBS', '10tv.com'), ('wsyx', 'ABC 6', 'ABC', 'abc6onyourside.com'), ('wcmh', 'NBC4', 'NBC', 'nbc4i.com'),)),
    'new orleans': (('nola',), (('wwl', 'WWL 4', 'CBS', 'wwltv.com'), ('wdsu', 'WDSU 6', 'NBC', 'wdsu.com'), ('wvue', 'FOX 8', 'FOX', 'fox8live.com'),)),
    'oklahoma city': (('okc',), (('koco', 'KOCO 5', 'ABC', 'koco.com'), ('kwtv', 'News 9', 'CBS', 'news9.com'), ('kfor', 'KFOR 4', 'NBC', 'kfor.com'), ('kokh', 'FOX 25', 'FOX', 'okcfox.com'),)),
    'raleigh': (('durham', 'cary'), (('wral', 'WRAL 5', 'NBC', 'wral.com'), ('wtvd', 'ABC11', 'ABC', 'abc11.com'), ('wncn', 'CBS 17', 'CBS', 'cbs17.com'), ('wraz', 'FOX 50', 'FOX', 'fox50.com'),)),
    'cincinnati': ((), (('wcpo', 'WCPO 9', 'ABC', 'wcpo.com'), ('wlwt', 'WLWT 5', 'NBC', 'wlwt.com'), ('wkrc', 'Local 12', 'CBS', 'local12.com'), ('wxix', 'FOX19', 'FOX', 'fox19.com'),)),
    'milwaukee': ((), (('wisn', 'WISN 12', 'ABC', 'wisn.com'), ('wtmj', 'TMJ4', 'NBC', 'tmj4.com'), ('wdjt', 'CBS 58', 'CBS', 'cbs58.com'), ('witi', 'FOX6', 'FOX', 'fox6now.com'),)),
    'louisville': ((), (('wave', 'WAVE 3', 'NBC', 'wave3.com'), ('whas', 'WHAS11', 'ABC', 'whas11.com'), ('wlky', 'WLKY', 'CBS', 'wlky.com'),)),
    'memphis': ((), (('wmc', 'Action News 5', 'NBC', 'actionnews5.com'), ('wreg', 'WREG', 'CBS', 'wreg.com'),)),
    'albuquerque': (('santa fe',), (('koat', 'KOAT 7', 'ABC', 'koat.com'), ('krqe', 'KRQE 13', 'CBS', 'krqe.com'), ('kob', 'KOB 4', 'NBC', 'kob.com'),)),
    'boise': ((), (('ktvb', 'KTVB 7', 'NBC', 'ktvb.com'), ('kivi', 'KIVI 6', 'ABC', 'kivitv.com'), ('kboi', 'CBS 2', 'CBS', 'cbs2idaho.com'),)),
    'buffalo': ((), (('wgrz', 'WGRZ 2', 'NBC', 'wgrz.com'), ('wivb', 'News 4', 'CBS', 'wivb.com'), ('wkbw', 'WKBW 7', 'ABC', 'wkbw.com'),)),
    'honolulu': (('oahu',), (('khon', 'KHON 2', 'FOX', 'khon2.com'), ('kitv', 'KITV 4', 'ABC', 'kitv.com'), ('khnl', 'Hawaii News Now', 'NBC', 'hawaiinewsnow.com'),)),
    'charlotte': ((), (('wsoc', 'WSOC 9', 'ABC', 'wsoctv.com'), ('wbtv', 'WBTV 3', 'CBS', 'wbtv.com'), ('wcnc', 'WCNC 36', 'NBC', 'wcnc.com'), ('wjzy', 'FOX 46', 'FOX', 'fox46.com'),)),
    'nashville': ((), (('wsmv', 'WSMV 4', 'NBC', 'wsmv.com'), ('wkrn', 'WKRN 2', 'ABC', 'wkrn.com'), ('wtvf', 'NewsChannel 5', 'CBS', 'newschannel5.com'), ('wztv', 'FOX 17', 'FOX', 'fox17.com'),)),
    'spokane': (('inland northwest',), (('krem', 'KREM 2', 'CBS', 'krem.com'), ('kxly', 'KXLY 4', 'ABC', 'kxly.com'), ('khq', 'KHQ 6', 'NBC', 'khq.com'),)),
}
# Streams checked by hand (2026-12-09): used when the page cannot be read; a different page than the site's front page where the stream is not on it.
SEEDS = {
    'krem': 'https://video.tegnaone.com/krem/live/v1/master/f9c1bf9ffd6ac86b6173a7c169ff6e3f4efbd693/KREM-Production/live/index.m3u8',
    'kxly': 'https://amg01499-morganmurphymed-kxly-ono-o7lbm.amagi.tv/playlist/amg01499-morganmurphymed-kxly-ono/playlist.m3u8',
    'khq': 'https://amg02326-amg02326c1-amagitv-us-9853.playouts.now.amagi.tv/playlist/amg02326-cowles-khq-amagitvus/playlist.m3u8',
}
PAGES = {'khq': 'https://www.khq.com/live/'}

# Logos checked by hand (2026-12-10, each address answers and draws on a dark tile). A station's own page often names only a 16 px icon, an .ico Kodi cannot draw, or a
# cropped banner, so a market's checked logo wins over what the page names; every other market still uses the page's largest touch icon.
LOGOS = {
    'krem': 'https://www.krem.com/assets/shared-images/logos/krem.png',
    'kxly': 'https://bloximages.newyork1.vip.townnews.com/kxly.com/content/tncms/custom/image/38113d50-603e-11ed-a31e-f38c773c2bba.jpg?resize=600%2C315',
    'khq': 'https://bloximages.newyork1.vip.townnews.com/khq.com/content/tncms/custom/image/25213ec8-88d5-11ee-bbe6-a7582bd2bf06.jpg?resize=600%2C264',
}


def logo_for(name):
    """The checked logo of a channel whose name carries a call sign of LOGOS (KXLY 4 News Now, KHQ NonStop Local), else ''."""
    import re
    words = set(re.findall(r'[a-z0-9]+', (name or '').lower()))
    for call, url in LOGOS.items():
        if call in words:
            return url
    return ''
