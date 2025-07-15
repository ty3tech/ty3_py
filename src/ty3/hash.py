from typing import Any
from .log import *


class Hashtable(dict):
    # adds a new value and throws if it already exists
    def add(self, name: str, value: Any) -> None:
        if name in self:
            throw(KeyError("key '%s' already exists" % name))
        else:
            self[name] = value
    
    def get(self, name: str) -> Any:
        return self[name]
    
    # adds a new value or updates an existing value
    def set(self, name: str, value: Any) -> None:
        self[name] = value
        
    def contains(self, name: str) -> bool:
        return name in self
        
    def __getattr__(self, name: str) -> Any:
        if name in self:
            return self[name]
        else:
            raise AttributeError("'PropertyDict' object has no attribute '%s'" % name)

    def __setattr__(self, name: str, value: Any) -> None:
        self[name] = value

    def __delattr__(self, name: str) -> None:
        if name in self:
            del self[name]
        else:
            raise AttributeError("'PropertyDict' object has no attribute '%s'" % name)