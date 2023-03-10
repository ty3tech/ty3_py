import sys
import json
from os import path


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

