import sys
import time



def module_exists(module_name):
    try:
        return sys.modules.get(module_name) is not None
    except ImportError:
        return False


def opt_module(module_name):
    try:
        return __import__(module_name)
    except ImportError:
        return None


def is_null_or_empty(value):
    if value is None:
        return True
    elif isinstance(value, str):
        return len(value) < 1
    elif isinstance(value, list):
        return len(value) < 1
    elif isinstance(value, dict):
        return len(value) < 1
    elif isinstance(value, set):
        return len(value) < 1
    elif isinstance(value, tuple):
        return len(value) < 1
    else:
        return False


def is_lower(value: str):
    return value.islower()

def is_upper(value: str):
    return value.isupper()


def now() -> float:
    """Get the current time in seconds using a monotonic clock."""
    return time.time()