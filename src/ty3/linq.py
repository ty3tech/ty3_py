


class LinqError(Exception):
    pass


def first(enumerable, predicate = None):
    if enumerable is None:
        raise LinqError("Enumerable cannot be None")
    elif not hasattr(enumerable, '__iter__'):
        raise LinqError("The provided enumerable is not iterable")
    else:
        for i in enumerable:
            if not predicate or predicate(i):
                return i
    
    return None

def last(enumerable, predicate = None):
    i = len(enumerable) - 1
    while i >= 0:
        if not predicate or predicate(enumerable[i]):
            return enumerable[i]
        else:
            i -= 1
    return None

def where(enumerable, predicate):
    r = []
    for i in enumerable:
        if predicate(i):
            r.append(i)
    return r

def any(enumerable, predicate = None):
    for i in enumerable:
        if not predicate or predicate(i):
            return True
    return False

def extend(enumerable, *values):
    enumerable.extend(values)
    return enumerable

def select(enumerable, selector):
    r = []
    for i in enumerable:
        r.append(selector(i))
    return r

def flatten(enumerable) -> list:
    r = []
    for i in enumerable:
        if isinstance(i, list) or isinstance(i, tuple) or isinstance(i, set) or \
            isinstance(i, dict) or isinstance(i, range) or isinstance(i, enumerate) or \
            isinstance(i, filter) or isinstance(i, map) or isinstance(i, zip):
            r.extend(flatten(i))
        else:
            r.append(i)
    return r

def foreach(enumerable, action):
    if not hasattr(enumerable, '__iter__'):
        raise TypeError("The provided enumerable is not iterable")
    if hasattr(enumerable, 'items'):
        for key, value in enumerable.items():
            action(key, value)
    else:
        for item in enumerable:
            action(item)