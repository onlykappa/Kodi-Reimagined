"""How many requests the free sites got from this Kodi, per source and hour, out of its own log (Sir, 2026-12-31: respect every limit, and no address of ours may get blocked by testing).

    python scripts/site_requests.py kodi.log [kodi.old.log ...]

Counted: every search for hosted files (an open page's, a Play's, a check's), by its line "hosted: asked in all: ...". Not counted: what Kodi reads of a film itself, the index reader's
three reads, and the one read per quality with which a Play looks whether its page's files still open. 'addon' is the lists of Sootio and 111477, 'addon files' the checks of what they name."""
import datetime
import re
import sys

LINE = re.compile(r'^\ufeff?(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d).*hosted: asked in all: (.*)')
PART = re.compile(r'([\w ]+?) (\d+)(?:, |$)')


def searches(lines):
    """[(when, {source: requests})] in the order of time."""
    found = []
    for line in lines:
        said = LINE.match(line.rstrip())
        if said:
            found.append((datetime.datetime.strptime(said.group(1), '%Y-%m-%d %H:%M:%S'), {name: int(count) for name, count in PART.findall(said.group(2))}))
    return sorted(found, key=lambda one: one[0])


def busiest(found):
    """{source: (the most requests within any sixty minutes, when those began)}, and under 'searches' how many searches."""
    out, hour = {}, datetime.timedelta(hours=1)
    for number, (began, _) in enumerate(found):
        total = {'searches': 0}
        for when, counts in found[number:]:
            if when - began >= hour:
                break
            total['searches'] += 1
            for name, count in counts.items():
                total[name] = total.get(name, 0) + count
        for name, count in total.items():
            if count > out.get(name, (0, None))[0]:
                out[name] = (count, began)
    return out


def main(paths):
    lines = []
    for path in paths:
        with open(path, encoding='utf-8', errors='replace') as handle:
            lines.extend(handle)
    found = searches(lines)
    if not found:
        return 'no search for hosted files in this log'
    return '\n'.join(['%d searches, %s to %s; the most within sixty minutes:' % (len(found), found[0][0], found[-1][0])] +
                     ['  %-12s %4d  from %s' % (name, count, began.strftime('%H:%M')) for name, (count, began) in sorted(busiest(found).items())])


if __name__ == '__main__':
    print(main(sys.argv[1:]))
