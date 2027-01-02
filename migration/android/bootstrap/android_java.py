"""Android's Java from Kodi's Python, without Java code of our own: through JNI by ctypes. libkodi.so gives the thread's JNIEnv, and what follows are numbers in its
table of functions (Java's JNI specification, chapter 4). The calls with a list of values (the ones ending in A) are used, never the ones with "...", which ctypes cannot
call safely on every processor.

android_notices.py and the rig's door.py use it; tried on Android 11 and 14 (2026-12-31). A mistake in here ends Kodi."""
import ctypes
import re

POINTER, INT, LONG, BOOL = ctypes.c_void_p, ctypes.c_int32, ctypes.c_int64, ctypes.c_uint8
FIND_CLASS, OCCURRED, CLEAR, PUSH, POP, NEW, CLASS_OF, METHOD, STATIC_METHOD, STATIC_OBJECT = 6, 15, 17, 19, 20, 30, 31, 33, 113, 116
NEW_TEXT, TEXT, TEXT_DONE, NEW_LONGS, SET_LONGS, CHECK = 167, 169, 170, 180, 212, 228
KEEP, LET_GO, FIELD, INT_FIELD, STATIC_VOID, STATIC_FIELD, STATIC_THING, LENGTH, ITEM = 21, 22, 94, 100, 143, 144, 145, 171, 173
CALLS = {'L': (36, POINTER), '[': (36, POINTER), 'Z': (39, BOOL), 'I': (51, INT), 'J': (54, LONG), 'V': (63, None)}      # by what the method gives back


class Value(ctypes.Union):
    _fields_ = [('j', LONG), ('l', POINTER)]


def kodis_env():
    try:
        library = ctypes.CDLL('libkodi.so')
    except OSError:
        with open('/proc/self/maps') as maps:
            library = ctypes.CDLL(re.search(r'/\S*libkodi\.so', maps.read())[0])
    ask = library['_Z11xbmc_jnienvv']
    ask.restype, ask.argtypes = POINTER, []
    return ask()


def plain(text):
    """Text as Java's own table takes it: no zero and nothing past 65535 (an emoji), which some Androids answer by ending the app."""
    return ''.join(c for c in text if c != '\0' and c < '\ud800' or '\udfff' < c <= '\uffff').encode('utf-8')


class Java:
    def __init__(self, env):
        self.env = env
        self.table = ctypes.cast(env, ctypes.POINTER(ctypes.POINTER(POINTER)))[0]

    def raw(self, number, gives, *args):
        """args: (type, value) pairs."""
        return ctypes.CFUNCTYPE(gives, POINTER, *(kind for kind, _ in args))(self.table[number])(self.env, *(value for _, value in args))

    def checked(self, number, gives, *args):
        answer = self.raw(number, gives, *args)
        if self.raw(CHECK, BOOL):       # nothing else may be asked while an error of Java's is open
            error = self.raw(OCCURRED, POINTER)
            self.raw(CLEAR, None)
            raise RuntimeError(self.text(self.call(error, 'toString', '()Ljava/lang/String;')) or 'Java said no')
        return answer

    def values(self, args):
        out = (Value * max(1, len(args)))()
        for at, value in enumerate(args):
            if isinstance(value, str):
                out[at].l = self.checked(NEW_TEXT, POINTER, (ctypes.c_char_p, plain(value)))
            elif isinstance(value, Thing):
                out[at].l = value.at
            else:
                out[at].j = value
        return out

    def class_of(self, name):
        return self.checked(FIND_CLASS, POINTER, (ctypes.c_char_p, name.encode()))

    def method(self, number, owner, name, signature):
        return self.checked(number, POINTER, (POINTER, owner), (ctypes.c_char_p, name.encode()), (ctypes.c_char_p, signature.encode()))

    def new(self, name, signature='()V', *args):
        kind = self.class_of(name)
        return Thing(self.checked(NEW, POINTER, (POINTER, kind), (POINTER, self.method(METHOD, kind, '<init>', signature)), (POINTER, ctypes.addressof(self.keep(args)))))

    def static(self, name, method, signature, *args):
        kind = self.class_of(name)
        return Thing(self.checked(STATIC_OBJECT, POINTER, (POINTER, kind), (POINTER, self.method(STATIC_METHOD, kind, method, signature)), (POINTER, ctypes.addressof(self.keep(args)))))

    def static_do(self, name, method, signature, *args):
        kind = self.class_of(name)
        self.checked(STATIC_VOID, None, (POINTER, kind), (POINTER, self.method(STATIC_METHOD, kind, method, signature)), (POINTER, ctypes.addressof(self.keep(args))))

    def static_thing(self, kind, name, signature):
        """A static field that holds a thing. kind: a class (a Thing)."""
        return Thing(self.checked(STATIC_THING, POINTER, (POINTER, kind.at), (POINTER, self.method(STATIC_FIELD, kind.at, name, signature))))

    def number(self, thing, name):
        """A field that holds a number (int)."""
        return self.checked(INT_FIELD, INT, (POINTER, thing.at), (POINTER, self.method(FIELD, self.raw(CLASS_OF, POINTER, (POINTER, thing.at)), name, 'I')))

    def items(self, array):
        return [Thing(self.checked(ITEM, POINTER, (POINTER, array.at), (INT, at))) for at in range(self.checked(LENGTH, INT, (POINTER, array.at)))]

    def hold(self, thing):
        """The same thing, not given back at the end: let_go must follow some day."""
        return Thing(self.raw(KEEP, POINTER, (POINTER, thing.at)))

    def let_go(self, thing):
        self.raw(LET_GO, None, (POINTER, thing.at))

    def call(self, thing, name, signature, *args):
        at = thing.at if isinstance(thing, Thing) else thing
        number, gives = CALLS[signature[signature.index(')') + 1]]
        answer = self.checked(number, gives, (POINTER, at), (POINTER, self.method(METHOD, self.raw(CLASS_OF, POINTER, (POINTER, at)), name, signature)),
                              (POINTER, ctypes.addressof(self.keep(args))))
        return Thing(answer) if gives is POINTER else answer

    def keep(self, args):
        self.kept = self.values(args)      # must live until the call is over
        return self.kept

    def text(self, thing):
        if not thing.at:
            return ''
        letters = self.checked(TEXT, POINTER, (POINTER, thing.at), (POINTER, None))
        try:
            return ctypes.string_at(letters).decode('utf-8', 'replace')
        finally:
            self.raw(TEXT_DONE, None, (POINTER, thing.at), (POINTER, letters))

    def longs(self, *numbers):
        array = Thing(self.checked(NEW_LONGS, POINTER, (INT, len(numbers))))
        self.checked(SET_LONGS, None, (POINTER, array.at), (INT, 0), (INT, len(numbers)), (POINTER, ctypes.addressof(self.keep(numbers))))
        return array

    def __enter__(self):
        if self.raw(PUSH, INT, (INT, 64)):      # what Java lends is given back at the end
            self.raw(CLEAR, None)
            raise RuntimeError('no room in Java')
        return self

    def __exit__(self, *_):
        self.raw(POP, POINTER, (POINTER, None))


class Thing:
    """Something of Java's."""
    def __init__(self, at):
        self.at = at


def application(java):
    return java.static('android/app/ActivityThread', 'currentApplication', '()Landroid/app/Application;')
