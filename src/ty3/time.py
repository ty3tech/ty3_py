import time
from .events import Event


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



class TimedAction:
    def __init__(self, action: callable, interval: float, *args, **kwargs):
        self.__action = action
        self.__interval = interval
        self.__last_run = 0.0
        self.__args = args
        self.__kwargs = kwargs
        self.__on_finished = Event("on_finished")
        self.__on_triggered = Event("on_triggered")
        self.__stamp_last_run()
    
    @property
    def on_finished(self):
        """Event triggered when the action finishes running. Only applies to actions that do not run indefinitely."""
        return self.__on_finished
    
    @property
    def on_triggered(self):
        """Event triggered when the action is triggered to run."""
        return self.__on_triggered
    
    def __stamp_last_run(self):
        """Update the last run time to the current time."""
        self.__last_run = time.monotonic()

    def run(self, *args, **kwargs):
        """force the action to run immediately. will update the last run time."""
        self.__action(*(args if args else self.__args), **(kwargs if kwargs else self.__kwargs))
        self.__stamp_last_run()
        
        self.__on_triggered.emit(**(kwargs if kwargs else self.__kwargs)) 
        if self.__interval <= 0:
            self.__on_finished.emit(**(kwargs if kwargs else self.__kwargs)) 


    def set_interval(self, interval: float, reset_last_run: bool = False):
        """Set a new interval for the action."""
        self.__interval = interval
        if reset_last_run:
            self.__stamp_last_run()

    def update(self):
        """Update the action's last run time to the current time."""
        # only update if we have a recurring interval, or if we have never run before
        if self.__interval > 0 or self.__last_run == 0.0:
            now = time.monotonic()
            if now - self.__last_run >= self.__interval:
                self.run()
                return True
        return False