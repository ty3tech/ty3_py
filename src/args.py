import re
import sys
from .linq import *
from .log import *


def get_arg(index: int, default = None):
    if (index + 1 >= len(sys.argv)):
        log(f"arg[{index}] not found, using default: {default}")
        return default
    else:
        return sys.argv[index + 1]
    
def get_args(start: int = 0, end: int=None):
    if end is None:
        end = len(sys.argv)
    
    if start < 0:
        start = len(sys.argv) + start
    
    return sys.argv[start + 1:end]

def arg_count():
    return len(sys.argv) - 1

def get_entry_file_arg(default = None):
    return sys.argv[0] if len(sys.argv) > 0 else default

def parse_arg(name: str, default = None):
    arg = first(sys.argv, lambda v: v.startswith(name))
    if (arg):
        arg = arg.split("=")[-1]
    if arg:
        return arg
    else:
        log(f"arg['{name}'] not found, using default: {default}")
        return default

def bool_arg(name: str):
    return len(sys.argv) > 1 and any(sys.argv, lambda v: v == name)


def parse_tokens(line: str, sep: list[str] = [" "]) -> list[str]:
    tokens = []
    token = ""
    in_str = False
    
    for c in line:
        if c in sep and not in_str:
            if token:
                tokens.append(token)
                token = ""
        elif c == "\"":
            if token:
                tokens.append(token)
                token = ""
                in_str = False
            else:
                in_str = True
        else:
            token += c
    
    if token != "":
        tokens.append(token)
    
    return tokens
        