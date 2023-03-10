from enum import Enum
import traceback
from typing import Callable


class InterfaceError(Exception):
    ### An abstract method on an interface or class is not implemented.
    def __init__(self, unimplemented_function: Callable = None):
        super().__init__(f'Method TODO.{unimplemented_function.__name__} is not implemented')


class AutoEnum(Enum):
    def __new__(cls, *args):      # this is the only change from above
        value = len(cls.__members__) + 1
        obj = object.__new__(cls)
        obj._value_ = value
        return obj
    
    
def print_ex(ex: BaseException, print_inner: bool = True):
    __print_ex(ex, print_inner, 0)
        
def __print_ex(ex: BaseException, print_inner: bool, depth: int):
    if ex is not None:
        print(f'EXCEPTION({ex.__class__}):: {ex}')
        print('----STACK TRACE----')
        traceback.print_exc() 
        
        if print_inner:
            # TODO: Inner exceptions is __cause__? __context__?
            __print_ex(ex.__cause__, print_inner, ++depth)
    