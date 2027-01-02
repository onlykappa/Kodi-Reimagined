"""A broken JSON text is a ValueError again, in every add-on, until Kodi is closed.

Kodi runs each script in a Python of its own inside one program. The part of json written in C keeps its error class once for the whole program (Python 3.8, the PC's Kodi): the class of
whichever script met a cut text first. When that script ends, its Python is emptied, and from then on every cut text raises "NameError: name 'ValueError' is not defined" instead, which no
`except ValueError` catches (some 330 places in this app alone). Continue Watching stayed empty that way although its second copy was whole (laptop, 2026-12-31).
An empty text or one with something behind it goes another way and was always caught.

heal() gives that one class an __init__ that needs nothing of the Python it came from. Once is enough, whoever does it and whether the class is still alive or not."""


def heal():
    """-> True when the class was given its lasting __init__ now, False when it had it already or it could not be done. Never raises."""
    import json
    import types
    try:
        try:
            json.loads('{"')
            return False
        except ValueError as error:
            kind = type(error)
        except NameError as error:      # its Python is gone already
            trace = error.__traceback__
            while trace.tb_next is not None:
                trace = trace.tb_next
            kind = type(trace.tb_frame.f_locals['self'])
        made = kind.__init__
        if kind.__name__ != 'JSONDecodeError' or not isinstance(made, types.FunctionType) or '__name__' not in made.__globals__:
            return False
        kind.__init__ = types.FunctionType(made.__code__, {'ValueError': ValueError, '__builtins__': {}}, '__init__', made.__defaults__, made.__closure__)      # these names belong to no module: nobody empties them
        return True
    except Exception:      # noqa: BLE001 - as it was
        return False
