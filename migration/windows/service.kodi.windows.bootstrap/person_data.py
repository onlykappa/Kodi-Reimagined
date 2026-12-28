"""What the person page shows (board person-01, approved by Sir 2026-12-26), from one answer of TMDb. No Kodi here.

Facts, story and every title come with one request (the person with their combined credits). A show's credit does not say how high in the cast the part was, so the shows
that could be in the top three are asked for that, side by side. Python 3.8."""
from concurrent.futures import ThreadPoolExecutor
import re

IMAGE = 'https://image.tmdb.org/t/p/'
TALK = {10763, 10767}                         # News and Talk
SELF = re.compile(r'^\s*(self|himself|herself|themselves|themself)\b', re.I)
NAMES = 5                                     # a part among the first five names of the cast
LOOKED = 8                                    # shows asked for their cast list, the best voted first
STORY_LINES, STORY_W, STORY_SIZE = 4, 1336, 27
# Inter Regular, hundredths of the type size, space to ~ ; so "Read more" is there only when the story really is longer.
WIDTHS = (28,29,47,63,64,98,64,30,36,36,50,66,29,46,29,36,63,63,63,63,63,63,63,63,63,63,29,30,66,66,66,51,97,69,65,73,72,60,59,75,74,27,57,67,56,90,75,76,64,76,64,64,65,74,69,98,68,
          68,63,36,36,36,47,46,32,56,61,57,61,58,37,61,59,24,24,55,24,88,59,60,61,61,38,53,33,59,56,82,55,56,55,43,33,43,66)


def width(text, size):
    return sum(WIDTHS[ord(c) - 32] if 32 <= ord(c) < 127 else 62 for c in text) * size / 100.0


def lines(text, size=STORY_SIZE, room=STORY_W):
    """How many lines the text takes in a box `room` wide."""
    count = 0
    for part in str(text or '').split('\n'):
        at = 0.0
        count += 1
        for word in part.split(' '):
            w = width(word, size)
            if at and at + width(' ', size) + w > room:
                count, at = count + 1, w
            else:
                at += (width(' ', size) if at else 0) + w
    return count


def day(text):
    found = re.match(r'^(\d{4})-(\d\d)-(\d\d)$', str(text or ''))
    return tuple(int(x) for x in found.groups()) if found else None


def age(born, at):
    return at[0] - born[0] - ((at[1], at[2]) < (born[1], born[2]))


def facts(role, data, today, say, month):
    """'Actor · Born March 7, 1956 (age 70) · Los Angeles, California'; what is not known is left out."""
    written = lambda d: say('{month} {day}, {year}').format(month=month(d[1]), day=d[2], year=d[0])
    born, died = day(data.get('birthday')), day(data.get('deathday'))
    out = [role]
    if born and died:
        out.append(say('%s to %s') % (written(born), written(died)))
    elif born:
        out.append(say('Born %s (age %d)') % (written(born), age(born, today)))
    out.append(re.sub(r',\s*(USA|U\.S\.A?\.?|United States)\s*$', '', str(data.get('place_of_birth') or '').strip()))
    return '  \u00b7  '.join(x for x in out if x)


def title(row):
    """One credit as the page uses it."""
    show = row.get('media_type') == 'tv'
    date = str(row.get('first_air_date' if show else 'release_date') or '')
    return {'kind': 'tv' if show else 'movie', 'id': row.get('id'), 'title': row.get('name' if show else 'title') or row.get('original_name' if show else 'original_title') or '',
            'date': date, 'year': date[:4], 'part': row.get('character') or row.get('job') or '', 'votes': int(row.get('vote_count') or 0), 'order': row.get('order'),
            'plain': not (SELF.match(str(row.get('character') or '')) or TALK & set(row.get('genre_ids') or ())),
            'poster': IMAGE + 'w342' + row['poster_path'] if row.get('poster_path') else '', 'fanart': IMAGE + 'w780' + row['backdrop_path'] if row.get('backdrop_path') else ''}


def titles(data, crew):
    """Every title once, newest first; one with no date yet comes last. An actor's parts, or what someone of the crew worked on (the other list when that one is empty)."""
    credits = data.get('combined_credits') or {}
    seen = {}
    for row in credits.get('crew' if crew else 'cast') or credits.get('cast' if crew else 'crew') or []:
        if row.get('id') and row.get('media_type') in ('movie', 'tv'):
            one = title(row)
            old = seen.get((one['kind'], one['id']))
            if one['title'] and (old is None or (not old['plain'] and one['plain'])):
                seen[one['kind'], one['id']] = one
    return sorted(seen.values(), key=lambda x: (x['date'] != '', x['date'], x['votes']), reverse=True)


def best(rows, crew, cast_order):
    """The three they are best known for: parts among the first five names (cast_order(id) says it for a show; for crew, what they worked on), the most votes first, films and
    shows together. Talk shows and "as themselves" are left out."""
    rows = sorted((r for r in rows if r['plain'] and r['votes']), key=lambda r: -r['votes'])
    if crew:
        return rows[:3]
    shows = [r for r in rows if r['kind'] == 'tv'][:LOOKED]
    if shows:
        with ThreadPoolExecutor(max_workers=4) as pool:
            places = dict(zip((r['id'] for r in shows), pool.map(cast_order, [r['id'] for r in shows])))
    else:
        places = {}
    high = lambda r: (places.get(r['id']) if r['kind'] == 'tv' else r['order'])
    return [r for r in rows if high(r) is not None and high(r) < NAMES][:3]


def cast_place(answer, person):
    """The person's place in a show's cast list (0 is the first name), or None."""
    for row in answer.get('cast') or []:
        if str(row.get('id')) == str(person):
            return row.get('order')
    return None


def logo(answer, language):
    """The title's own lettering: in the app's language, else English, else one without words."""
    logos = [x for x in answer.get('logos') or [] if str(x.get('file_path') or '').lower().endswith('.png')]
    for code in (language, 'en', None):
        for one in logos:
            if one.get('iso_639_1') == code:
                return IMAGE + 'w500' + one['file_path']
    return ''


def layout(rows, top):
    """Which rows the page has: with three titles or fewer only one, and no top three."""
    if len(rows) <= 3:
        return {'worked': rows, 'best': [], 'films': [], 'shows': []}
    return {'worked': [], 'best': top, 'films': [r for r in rows if r['kind'] == 'movie'], 'shows': [r for r in rows if r['kind'] == 'tv']}


def number(*texts):
    """The first TMDb number in what the row gave: a plain number, or the tmdb_id of an address."""
    for text in texts:
        found = re.match(r'^\d+$', str(text or '').strip()) or re.search(r'tmdb_id=(\d+)', str(text or ''))
        if found:
            return found.group(found.lastindex or 0)
    return ''
