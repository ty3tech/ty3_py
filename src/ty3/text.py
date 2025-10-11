from .__init__ import *

def is_null_or_empty(value: str | list):
    if isinstance(value, str):
        return value is None or len(value) < 1
    elif isinstance(value, list):
        return len(value) < 1
    return True

def is_lower(value: str):
    return value.islower()

def is_upper(value: str):
    return value.isupper()