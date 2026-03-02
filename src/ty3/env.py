

import os
from .__init__ import *
from .fs import PathType, PathNode, path
from math import nan
import dotenv
import json
from pathlib import Path


class AppSettings(dict):
    def __init__(self, *arg, **kw):
        super().__init__(*arg, **kw)
        
    def get(self, key: str, default = None):
        if key in self:
            return self[key]
        else:
            return default

    def load_json_file(self, path: str):
        with open(path, encoding="utf8") as f:
            self.update(json.loads(f.read()))
            f.close()



class Envars(dict[str, str]):
    def __init__(self, env_path: PathType=None, add_to_os_env=True, overwrite_os_env=True, allow_empty=False, auto_set_default_env=False):
        if is_null_or_empty(env_path):
            if allow_empty:
                self.__path = None
            else:
                env_path = ".env"

        if env_path:
            self.__path = path(env_path)
            
            if self.__path.exists:
                config = dotenv.dotenv_values(self.__path.absolute)
                super().__init__(config)
            else:
                # TODO: try looking in known locations for .env file?
                raise Exception("No .env file found at path: " + str(self.__path))
            
            if add_to_os_env:
                for key in self:
                    if overwrite_os_env or not key in os.environ:
                        os.environ[key] = self[key]
        
        if auto_set_default_env:
            env_set(self)
            
    @property
    def path(self) -> Path | None:
        return self.__path
    
    def has_key(self, key: str):
        return key in self.keys()
    
    def get_str(self, key: str, default: str = None):
        return self.get(key, default)
    
    def get_int(self, key: str, default: int = -1, base: int = None):
        int_str = self.get_str(key)
        
        if int_str is None:
            return default
        
        try:
            return int(int_str, base if base is not None else 0) # use base 0 to auto-detect base from string prefix (e.g. "0x" for hex)
        except:
            if base is None:
                # if no base is provided, try common bases (2, 8, 16) in case the number is represented as a string with a prefix (e.g. "0x" for hex)
                # skip base 10 since that is the default for int() and would have already been tried in the first attempt
                bases = [2, 8, 10, 16]
                
                for b in bases:
                    try:
                        return int(int_str, b)
                    except:
                        continue
                    
        # if all attempts fail, return the default value
        return default
        
    def get_enum(self, key: str, enum_type, default = None):
        try:
            enum_name = self.get_str(key)
            if enum_name:
                attr = getattr(enum_type, enum_name, None)
                
                if attr is not None:
                    return attr
                else:
                    # TODO: look through enum to match on value??
                    return default
            else:
                return default
        except Exception as ex:
            return default
    
    def get_bool(self, key: str, default: bool = None):
        try:
            val = self.get_str(key, str(default))
            if val.lower() in ["true", "yes", "on", "1", "y"]:
                return True
            elif val.lower() in ["false", "no", "off", "0", "n"]:
                return False
            else:
                return default
        except Exception:
            return default
        
    def get_float(self, key: str, default: float = nan):
        try:
            return float(self.get_str(key, str(default)))
        except Exception:
            return default
        
    def get_file(self, key: str, default: str | Path = None):
        try:
            val = self.get_str(key)
            file_path: Path = None
            if val:
                file_path = Path(val)

            if file_path and file_path.exists():
                return open(file_path, encoding="utf8")
            elif default is not None:
                if isinstance(default, str):
                    file_path = Path(default)
                else:
                    file_path = default
                    
                if file_path and file_path.exists():
                    return open(file_path, encoding="utf8")
        except Exception:
            pass # fall through to trying the default below
        
        try:
            if default is not None:
                if isinstance(default, str):
                    file_path = Path(default)
                else:
                    file_path = default
                    
                if file_path and file_path.exists():
                    return open(file_path, encoding="utf8")
        except Exception:
            pass
        
        return None




ENV_DEFAULT_KEY = "__default_env__"
ENV_TABLE: dict[str, Envars] = {}


def env_get(path: str | Path = None) -> Envars | None:
    global ENV_TABLE
    
    if is_null_or_empty(path):
        env_path = None
    else:
        env_path: Path = Path(path) if isinstance(path, str) else path

    if env_path is not None:
        if env_path.absolute() in ENV_TABLE:
            return ENV_TABLE[str(env_path.absolute())]
        elif env_path.exists():
            env = Envars(path=env_path)
            if env_set(env):
                return env
            else:
                raise ValueError(f"Failed to set environment for path: {env_path}")
    elif ENV_DEFAULT_KEY in ENV_TABLE:
        # if no path is given, return the default environment if it exists
        return ENV_TABLE[ENV_DEFAULT_KEY]
    
    # no env file found or path is none... init an empty Envars so that calling code
    # doesn't have to always check for None
    if env_set(Envars(None, allow_empty=True), overwrite=False):
        return ENV_TABLE.get(ENV_DEFAULT_KEY)
    else:
        raise ValueError("Failed to set default environment")
    
    return None

def env_set(env: Envars, overwrite = True) -> bool:
    global ENV_TABLE
    
    if env.path is None:
        name = ENV_DEFAULT_KEY
    else:
        name = str(env.path.absolute())
    
    if name is None:
        raise ValueError("Cannot set environment with a None path")
    else:
        if overwrite or not name in ENV_TABLE:
            ENV_TABLE[name] = env
            return True
    return False