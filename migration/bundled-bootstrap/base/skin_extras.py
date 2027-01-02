"""Files of ours that only the package can bring into the skin: an app that updates gets them too.

The skin on a phone is copied once and never again, so that what a person changed in it stays. The upright pages need no copy, the app draws them itself (portrait.py). The pages
of a tablet held sideways do: they came only to a new install (found 2027-01-01). The package therefore carries a list of them (LIST, written by scripts/tablet_package.py), and its
checksum in the seed's own list, where every start reads it anyway.

- The same checksum as on the phone: one small file is read, nothing else.
- Another one: what is missing or still as we brought it is written; a file the person changed stays, and so does everything that is on no list of ours.
- What an earlier list brought and the new one no longer names is taken away, again not what was changed. An empty list takes all of it away; a package without a list changes nothing.
- HOME goes first and comes last: a tablet turns only when it is there. A start that is cut off leaves the tablet upright, and the next one finishes."""
import hashlib
import json
from pathlib import Path

LIST = 'extras/tablet-files.json'           # {path in the skin: sha256}
UNDER_WAY = LIST + '.under-way'             # {path: [every sha256 of ours that may lie there]}, as long as the work is not finished
HOME = 'tablet/Home.xml'
NEVER = ('portrait', '1080i')               # drawn on the phone


def sha(data):
    return hashlib.sha256(data).hexdigest()


def checked(files):
    for name in files:
        parts = name.split('/')
        if '\\' in name or ':' in name or len(parts) < 2 or parts[0] in NEVER or any(part in ('', '.', '..') for part in parts) or name in (LIST, UNDER_WAY):
            raise ValueError('Not a file for this list: ' + name)
    return files


def write_list(skin, names):
    """For the builder, when these files are finished -> the list's checksum."""
    skin = Path(skin)
    data = (json.dumps(checked({name: sha((skin / name).read_bytes()) for name in sorted(names)}), indent=0) + '\n').encode()
    (skin / LIST).parent.mkdir(parents=True, exist_ok=True)
    (skin / LIST).write_bytes(data)
    return sha(data)


def _read(path):
    try:
        return path.read_bytes()
    except OSError:
        return None


def _write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    beside = path.with_name(path.name + '.own-tmp')
    beside.write_bytes(data)
    import file_lock      # waits out somebody who reads the file just then; here, not above: as in bootstrap.py
    file_lock.replace(str(beside), str(path))


def _known(data):
    """A list that was cut off or damaged names nothing."""
    try:
        found = json.loads(data)
        return checked(found) if isinstance(found, dict) else {}
    except (TypeError, ValueError):
        return {}


def bring(read, skin, wanted):
    """read(path) -> bytes out of the package. wanted: the checksum of its list, None for a package without one. -> what was done, or None when there was nothing to do."""
    if wanted is None:
        return None
    skin = Path(skin)
    have = _read(skin / LIST)
    if have is not None and sha(have) == wanted:
        return None
    data = read(LIST)
    if sha(data) != wanted:
        raise ValueError('The list of our files in the package is not the one that was built')
    new = checked(json.loads(data))
    ours = {name: set(sums) for name, sums in _known(_read(skin / UNDER_WAY)).items()}
    for known in (_known(have), new):
        for name, one in known.items():
            ours.setdefault(name, set()).add(one)
    _write(skin / UNDER_WAY, json.dumps({name: sorted(sums) for name, sums in ours.items()}).encode())
    done = {'written': 0, 'taken away': 0, 'left as the person has it': 0}

    def place(name):
        path = skin / name
        if any(one.is_symlink() for one in (path, *path.parents) if skin in one.parents):
            raise ValueError('Symlink refused')
        return path

    def own(path, name):
        """None: no file there. True: as we brought it. False: changed."""
        found = _read(path)
        return None if found is None else sha(found) in ours[name]
    home = place(HOME)
    if HOME in ours and own(home, HOME):
        home.unlink()
    for name in sorted(ours, key=lambda one: one == HOME):
        path = place(name)
        found = _read(path)
        if name not in new:
            if found is not None and sha(found) in ours[name]:
                path.unlink()
                done['taken away'] += 1
            elif found is not None:
                done['left as the person has it'] += 1
        elif found is None or sha(found) in ours[name] and sha(found) != new[name]:
            fresh = read(name)
            if sha(fresh) != new[name]:
                raise ValueError('Not as it was built: ' + name)
            _write(path, fresh)
            done['written'] += 1
        elif sha(found) != new[name]:
            done['left as the person has it'] += 1
    _write(skin / LIST, data)
    (skin / UNDER_WAY).unlink()
    return done
