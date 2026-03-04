from .__init__ import *
from .events import Event
from .log import warn
from concurrent.futures import Executor
from typing import Protocol, runtime_checkable
import inspect


def nano(ns:float) -> float:
    """
    Returns the given nanoseconds in seconds
    
    :param float ns: The nanoseconds to convert

    :returns float: The nanoseconds in whole seconds
    """
    return ns / 1000000000

def micro(us:float) -> float:
    return us / 1000000

def milli(ms:float) -> float:
    return ms / 1000


@runtime_checkable
class TimedActionHandler(Protocol):
    def __call__(self, action: "TimedAction") -> None: ...
    
@runtime_checkable
class ActionHandler(Protocol):
    def __call__(self, *args, **kwargs) -> None: ...


class TimedAction:
    REPEAT_NONE = -1
    REPEAT_FOREVER = 0
    REPEAT_ONCE = 1
    __NEXT_ID = 0
    
    def __init__(self, action: TimedActionHandler | ActionHandler, interval: float, repeat=0, 
                run_immediately=False, name=None, executor: Executor=None, *args, **kwargs):
        self.__id = TimedAction.__NEXT_ID
        TimedAction.__NEXT_ID += 1
        self.__name = name if name else f"TimedAction{self.__id}"
        self.__action = action
        self.__executor = executor
        self.__interval = interval
        self.__repeat = repeat
        self.__run_count = 0
        if run_immediately:
            self.__last_run = 0.0
        else:
            self.__last_run = time.monotonic()
        self.__args = args
        self.__kwargs = kwargs
        self.__on_finished = Event("on_finished")
        self.__on_triggered = Event("on_triggered")
        self.__stamp_last_run()
    
    @property
    def id(self) -> int:
        """Get the unique ID of the action."""
        return self.__id
    
    @property
    def name(self) -> str:
        """Get the name of the action."""
        return self.__name
    
    @property
    def executor(self) -> Executor | None:
        """Get the executor used to run the action, or None if it runs on the calling thread."""
        return self.__executor
    @executor.setter
    def executor(self, value: Executor | None):
        """Set the executor used to run the action. If set to None, the action will run on the calling thread."""
        self.__executor = value
    
    @property
    def on_finished(self):
        """Event triggered when the action finishes running. Only applies to actions that do not run indefinitely."""
        return self.__on_finished
    
    @property
    def on_triggered(self):
        """Event triggered when the action is triggered to run."""
        return self.__on_triggered
    
    @property
    def is_expired(self) -> bool:
        """Check if the action has expired based on its repeat count."""
        return (self.__repeat == TimedAction.REPEAT_NONE and self.__run_count > 0) or (self.__repeat > 0 and self.__run_count >= self.__repeat)
    
    def __stamp_last_run(self):
        """Update the last run time to the current time."""
        self.__last_run = time.monotonic()

    def run_action(self, *args, **kwargs):
        """force the action to run immediately. will update the last run time."""
        # https://docs.python.org/3/library/inspect.html
        spec = inspect.getfullargspec(self.__action)
        
        if len(spec.args) > 1 and spec.annotations.get(spec.args[0], None) == TimedAction:
            # if the first argument is annotated as a TimedAction, pass self as the first argument
            args = (self, *(args if args else self.__args))
        else:
            args = args if args else self.__args

        kwargs = kwargs if kwargs else self.__kwargs
        
        if self.__executor is not None:
            self.__executor.submit(self.__action, *args, **kwargs)
        else:
            self.__action(*args, **kwargs)
        self.__stamp_last_run()
        self.__run_count += 1
        
        self.__on_triggered.emit(**(kwargs if kwargs else self.__kwargs)) 
        if self.__interval <= 0:
            self.__on_finished.emit(**(kwargs if kwargs else self.__kwargs)) 

    def set_interval(self, interval: float, reset_last_run: bool = False):
        """Set a new interval for the action."""
        self.__interval = interval
        if reset_last_run:
            self.__stamp_last_run()
            
    def set_repeat(self, repeat: int):
        """Set the repeat count for the action and resets the run count, which means the action will run again at least once"""
        if repeat < TimedAction.REPEAT_NONE:
            repeat = TimedAction.REPEAT_NONE
        self.__repeat = repeat
        self.__run_count = 0

    def update(self):
        """Update the action's last run time to the current time."""
        # if (self.__repeat == TimedAction.REPEAT_NONE and self.__run_count > 0) or (self.__repeat > 0 and self.__run_count >= self.__repeat):
        if self.is_expired:
            # if we have no repeat, or we have a repeat count and we've reached it, do not run the action
            warn(f"TimedAction[{self.__name}] is expired but still being updated.")
            return False
        
        # only update if we have a recurring interval, or if we have never run before
        if self.__interval > 0 or self.__last_run == 0.0:
            now = time.monotonic()
            if now - self.__last_run >= self.__interval:
                self.run_action()
                return True
        return False
    

class Stopwatch:
    def __init__(self, duration: float = 1.0, auto_start: bool = False, repeat: bool = False):
        self.__duration = duration
        self.__start_time = 0.0
        self.__end_time = 0.0
        self.__repeat = repeat
        self.__running = False
        self.__on_finished = Event("on_finished")
        
        if auto_start:
            self.start()

    @property
    def duration(self) -> float:
        """Get the duration of the stopwatch in seconds."""
        return self.__duration
    @duration.setter
    def duration(self, value: float):
        """Set the duration of the stopwatch in seconds."""
        if value < 0:
            raise ValueError("Duration must be a non-negative float.")
        self.__duration = value
        
    @property
    def elapsed(self):
        """Get the elapsed time in seconds, if the Stopwatch is running. 
        If it has finished, return the total duration.
        Otherwise, returns 0.0."""
        if self.__running:
            return time.monotonic() - self.__start_time
        elif self.__end_time > 0:
            return self.__end_time - self.__start_time if self.__end_time > 0 else 0.0
        else:
            return 0.0
        
    @property
    def on_finished(self) -> Event:
        """Event triggered when the stopwatch finishes."""
        return self.__on_finished
    
    @property
    def is_running(self) -> bool:
        """Check if the stopwatch is currently running."""
        return self.__running
    
    @property
    def is_finished(self) -> bool:
        """Check if the stopwatch has finished running."""
        return not self.__running and self.__end_time > 0.0 and self.elapsed >= self.__duration

    def start(self, now: float = None):
        """Start the stopwatch."""
        self.__start_time = now if now else time.monotonic()
        self.__end_time = 0.0
        self.__running = True

    def stop(self, now: float = None):
        """Stop the stopwatch."""
        if self.__running:
            self.__end_time = now if now else time.monotonic()
            self.__running = False
            
    def update(self, now: float = None) -> bool:
        """Update the stopwatch. If the duration has passed, stop it.
        If repeat is True, it will restart the stopwatch. 
        Returns True if the stopwatch elapsed on this update."""
        if self.__running:
            if now is None:
                now = time.monotonic()
            if self.__duration > 0 and now - self.__start_time >= self.__duration:
                self.stop(now)
                self.__on_finished.emit(stopwatch=self)
                if self.__repeat:
                    self.start(now)
                return True
        return False

    def elapsed(self, now: float = None) -> float:
        """Get the elapsed time in seconds."""
        if self.__running:
            return (now if now else time.monotonic()) - self.__start_time
        return self.__end_time - self.__start_time if self.__end_time > 0 else 0.0