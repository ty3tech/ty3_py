try:
    from typing import Callable, Optional, Literal
except ImportError:
    pass

import traceback


def _log():
    # imported lazily: log imports events, which imports this module
    from . import log
    return log
import asyncio as aio
from asyncio.futures import Future


ATTR_BUILTIN = ['__DIR_BUILTIN__', '__class__', '__init__', '__module__', 
                       '__name__', '__qualname__', '__bases__', '__dict__', 'make',
                       "__str__", "__eq__", "__add__"]
        

def is_method(val) -> bool:
    return val.__class__.__name__ == "bound_method"

def get_attrs(obj, skip_methods: bool = True, ignore: Optional[list[str]] = None, 
              replace: Optional[dict[str, Callable[[str, object], object]]] = None, 
              public_only = False) -> list[tuple[str, object]]:
    attrs: list[tuple[str, object]] = []
    ignore = ATTR_BUILTIN + ignore if ignore else []
    val = None
    for attr_name in dir(obj):
        if attr_name in ignore:
            continue
        elif public_only and attr_name.startswith("_"):
            continue
        else:
            attr = getattr(obj, attr_name)
            
            if skip_methods and is_method(attr):
                continue
            elif replace and attr_name in replace:
                val = replace[attr_name](attr_name, attr)
            else:
                val = attr
                    
            attrs.append((attr_name, val))
            
    return attrs


def describe(obj, skip_methods: bool = True, auto_print: bool = True, ignore: Optional[list[str]] = None, 
             replace: Optional[dict[str, Callable[[str, object], object]]] = None, public_only = False) -> str:
    attrs = '    '.join(map(lambda attr: f'{attr[0]}: {attr[1]}\n', get_attrs(obj, skip_methods, ignore, replace, public_only)))
            
    desc = f"[DESC({obj.__class__.__name__})]:\n{attrs}[END({obj.__class__.__name__})]"
    # desc = f"[DESC( {obj.__class__.__name__}: {attrs} )]"
    if auto_print:
        print(desc)
    return desc
    
def clone(obj, init_args: Optional[tuple] = None, ignore: Optional[list[str]] = None, 
          replace: Optional[dict[str, Callable[[str, object], object]]] = None):
    if init_args:
        clone = type(obj)(*init_args)
    else:
        clone = type(obj)()
        
    attrs = get_attrs(obj, True, ignore, replace)
    
    for attr in attrs:
        setattr(clone, attr[0], attr[1])
    
    return clone

def print_obj_val(obj, val):
    return f"{__print_obj(obj, val)}.{__print_val(val, obj)}"

def __print_obj(mem1, mem2):
    mem1 = mem1 if mem1 else mem2
    if mem1:
        if is_method(mem1):
            return mem1.__name__
        elif isinstance(mem1, type):
            return mem1.__name__
        else:
            return mem1.__class__.__name__
        
def __print_val(mem1, mem2):
    mem1 = mem1 if mem1 else mem2
    if mem1:
        if is_method(mem1):
            return mem1.__name__
        elif isinstance(mem1, type):
            return mem1.__name__
        else:
            return str(mem1)

class UnimplementedError(Exception):
    def __init__(self, obj, val):
        super().__init__(f"{self._symbol_type} {print_obj_val(obj, val)} is not implemented")
    
    @property
    def _symbol_type(self):
        return "Method"
            

class InterfaceError(UnimplementedError):
    def __init__(self, type_or_obj, member):
        super().__init__(type_or_obj, member)

    def _symbol_type(self):
        return "Interface member"
    
    
class EnumError(Exception):
    def __init__(self, enum_member):
        super().__init__(f"Enum member {enum_member} is not implemented")
            
            
class ValidationError(Exception):
    def __init__(self, message: Optional[str], fields: Optional[list[tuple[str, object]]] = None):
        msg = message if message else """sumary_line"""
        
        if fields:
            msg += "\n"
            for v in fields:
                msg += f"'{v[0]}': invalid value: {v[1]}\n"
                
        super().__init__(msg)
        
        
class InvalidOpError(Exception):
    def __init__(self, msg: str):
        super().__init__(f"INVALID OPERATION: {msg}")


class Enum:
    __DIR_BUILTIN__ = ['make']
    
    def __init__(self):
        self.id = None
        self.name = None
    
    @classmethod
    def make(cls, proto: Optional[type] = None):
        proto = proto if proto else cls
        i = 0
        for attr in dir(proto):
            if attr not in ATTR_BUILTIN + Enum.__DIR_BUILTIN__:
                # print(f"creating enum {proto.__name__}.{attr}")
                enum = proto()
                setattr(enum, "name", attr)
                setattr(enum, "id", i)
                setattr(proto, attr, enum)
                i += 1
        
    def __str__(self):
        return f"{self.__class__.__name__}.{self.name}[{self.id}]"
    
    
class IDisposable:
    __DIR_BUILTIN__ = ['_is_disposed']

    def __new__(cls, *args, **kwargs):
        obj = super().__new__(cls)
        # obj.__init__(*args, **kwargs)
        if not hasattr(obj, "_is_disposed"):
            _log().warn(f"class {cls.__name__} does not call IDisposable.__init__")
            obj._is_disposed = False
        return obj
    
    def __init__(self):
        self._is_disposed = False
        
    def __enter__(self):
        return self
            
    def __del__(self):
        self.dispose()
        
    def __exit__(self, ex_type, ex, trace):
        if ex:
            print(f"ERROR in {self.__class__.__name__}.__exit__: {ex_type}: {ex}")
            if trace:
                print(trace)
            # raise ex
        return self.dispose()
        
    def dispose(self):
        try:
            if not self._is_disposed:
                if not self._on_dispose():
                    self._is_disposed = True
        except Exception as ex:
            _log().error(f"Error disposing object of type: {self.__class__.__name__}", ex)
        
    def _on_dispose(self):
        """Cleans up any resources used by the object, or manually recycles it.

        Returns:
            bool: Return true to keep the object alive/non-disposed
        """
        return False
    

class IAsyncDisposable(IDisposable):
    __DIR_BUILTIN__ = ['_is_async_disposed']

    def __new__(cls, *args, **kwargs):
        obj = super().__new__(cls)
        # obj.__init__(*args, **kwargs)
        if not hasattr(obj, "_is_async_disposed"):
            _log().warn(f"class {cls.__name__} does not call IAsyncDisposable.__init__")
            obj._is_async_disposed = False
        return obj
    
    def __init__(self):
        self._is_async_disposed = False
        
    async def _on_dispose_async(self) -> bool:
        return False
    
    async def __aenter__(self):
        return self

    async def __aexit__(self, ex_type, ex, trace):
        if ex:
            print(f"ERROR in {self.__class__.__name__}.__aexit__: {ex_type}: {ex}")
            if trace:
                print(trace)
                
        return await self._on_dispose_async()
        
    def _on_dispose(self):
        if not super()._on_dispose():
            if not self._is_async_disposed:
                _log().warn("running _on_dispose_async in synchronous context")
                task = aio.run_coroutine_threadsafe(self._on_dispose_async(), aio.get_event_loop())
                task.result(timeout=2)
    
    async def dispose_async(self):
        try:
            if not self._is_async_disposed:
                if not await self._on_dispose_async():
                    self._is_async_disposed = True
        except Exception as ex:
            _log().error(f"Error disposing object of type: {self.__class__.__name__}", ex)
        return self._is_async_disposed
        
    

class IDescribable:
    __DIR_BUILTIN__ = ["_desc_skip_methods", "_desc_public_only"]

    @property
    def _desc_skip_methods(self) -> bool:
        return True
    
    @property
    def _desc_public_only(self) -> bool:
        return False
    
    def _desc_ignore(self) -> list[str]:
        return IDescribable.__DIR_BUILTIN__
    
    def _desc_replace(self) -> Optional[dict[str, Callable[[str, object], object]]]:
        return None
    
    def describe(self, auto_print = False) -> str:
        return describe(self, self._desc_skip_methods, auto_print, self._desc_ignore(), self._desc_replace(), self._desc_public_only)
    
    def __str__(self) -> str:
        return self.describe(auto_print=False)
    
    
class IClonable:
    def _clone_ignore(self) -> Optional[list[str]]:
        return None
    
    def _clone_replace(self) -> Optional[dict[str, Callable[[str, object], object]]]:
        return None
    
    def _clone_init_args(self) -> Optional[tuple]:
        return None
    
    def clone(self):
        return clone(self, self._clone_init_args(), self._clone_ignore(), self._clone_replace())



class AutoEnum(Enum):
    def __new__(cls, *args):      # this is the only change from above
        value = len(cls.__members__) + 1
        obj = object.__new__(cls)
        obj._value_ = value
        return obj
    
    
def print_ex(ex: BaseException | None, print_inner: bool = True):
    __print_ex(ex, print_inner, 0)
        
def __print_ex(ex: BaseException | None, print_inner: bool, depth: int):
    if ex is not None:
        print(f'EXCEPTION({ex.__class__}):: {ex}')
        print('----STACK TRACE----')
        traceback.print_exc() 
        
        if print_inner:
            # TODO: Inner exceptions is __cause__? __context__?
            __print_ex(ex.__cause__, print_inner, depth + 1)

    
    
    
