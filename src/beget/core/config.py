import os
import sys
import json
from os import path
import dotenv
from .fs import *
from math import nan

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



class Envars(dotenv.Dotenv):
    def __init__(self, path=None):
        if path:
            super().__init__(path)
        else:
            # TODO: try looking in known locations for .env file?
            # super().__init__(f"/.env")
            raise Exception("No .env file found")
        
        # for key in self:
        #     if not key in os.environ:
        #         log("adding venv var: {key}={self[key]} to os.environ")
        #         os.environ[key] = self[key]
        #     else:
        #         log(f".env var {key} already in os.environ")

    def has_key(self, key: str):
        return key in self.keys()
    
    def get_str(self, key: str, default: str = None):
        return self.get(key, default)
    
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
        
    def get_file(self, key: str, default: PathType = None):
        try:
            val = self.get(key)
            if val:
                return path(val)
            return path(default)
        except Exception:
            return path(default)
