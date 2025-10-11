import os
import sys
import json
from os import path
from .fs import *
from math import nan
from pathlib import Path
from .env import Envars, env_set, env_get



class AppSettings(dict):
    def __init__(self, *arg, **kw):
        super().__init__(*arg, **kw)
        
    def get(self, key: str, default = None):
        if key in self:
            return self[key]
        else:
            return default

    def load_json_file(self, path: str):
        f = open(path)
        self.update(json.loads(f.read()))
        f.close()



class EnvConfig(Envars):
    def __init__(self, path: PathType=None, add_to_env=True, allow_empty=False, auto_set_default_env=True):
        if path:
            super().__init__(path)
        else:
            # TODO: try looking in known locations for .env file?
            # super().__init__(f"/.env")
            if not allow_empty:
                raise Exception("No .env file found")
        
        if add_to_env:
            for key in self:
                if not key in os.environ:
                    log("adding venv var: {key}={self[key]} to os.environ")
                    os.environ[key] = self[key]
        
        if auto_set_default_env and env_get() == None:
            env_set(self)
            

    def has_key(self, key: str):
        return key in self.keys()
    
    def get_str(self, key: str, default: str = None):
        return self.get(key, default)
    
    def get_enum(self, key: str, enum_type, default = None):
        try:
            info(f"looking for .env key: {key}")
            enum_name = self.get_str(key)
            if enum_name:
                info(f"getting value {enum_name} from enum {enum_type}")
                attr = enum_type.__getattribute__(enum_type, enum_name)
                
                if attr:
                    info(f"got enum value {enum_type}.{enum_name}={attr}")
                    return attr
                else:
                    # TODO: look through enum to match on value??
                    return default
            else:
                info(f"env config {key} does not exist")
                return default
        except Exception as ex:
            error(f"error getting enum member {key} from {enum_type}", ex)
            return default
    
    def get_int(self, key: str, default: int = -1):
        try:
            return int(self.get(key))
        except Exception:
            return default
    
    def get_bool(self, key: str, default: bool = None):
        try:
            val = self.get(key)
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
            return float(self.get(key))
        except Exception:
            return default
        
    def get_file(self, key: str, default: str | Path = None):
        try:
            val = self.get(key)
            if val:
                return path(val)
            return path(default)
        except Exception:
            return path(default)

