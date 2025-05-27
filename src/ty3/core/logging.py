import json
from beget.core.types import AutoEnum, InterfaceError, print_ex


class INotificationService:
    def notify(self, payload: dict):
        raise NotImplementedError()
    
    
class LogSeverities(AutoEnum):
    DEBUG = ()
    INFO = ()
    NOTICE = ()
    WARN = ()
    ERROR = ()
    CRITICAL = ()

    
class ILogWriter(INotificationService):
    def __init__(self, source = None, min_sev: LogSeverities = LogSeverities.INFO):
        self.source: object = source or self
        self.min_sev: LogSeverities = min_sev
        
    def debug(self, msg_or_ex, ex: Exception = None, source: object = None, *args, **kwargs):
        self.write(LogSeverities.DEBUG, msg_or_ex, ex = ex, source = source or self.source or self, *args, **kwargs)
    
    def info(self, msg_or_ex, ex: Exception = None, source: object = None, *args, **kwargs):
        self.write(LogSeverities.INFO, msg_or_ex, ex = ex, source = source or self.source or self, *args, **kwargs)
        
    def notice(self, msg_or_ex, ex: Exception = None, source: object = None, *args, **kwargs):
        self.write(LogSeverities.NOTICE, msg_or_ex, ex = ex, source = source or self.source or self, *args, **kwargs)
        
    def warn(self, msg_or_ex, ex: Exception = None, source: object = None, *args, **kwargs):
        self.write(LogSeverities.WARN, msg_or_ex, ex = ex, source = source or self.source or self, *args, **kwargs)
        
    def error(self, msg_or_ex, ex: Exception = None, source: object = None, *args, **kwargs):
        self.write(LogSeverities.ERROR, msg_or_ex, ex = ex, source = source or self.source or self, *args, **kwargs)
        
    def critical(self, msg_or_ex, ex: Exception = None, source: object = None, *args, **kwargs):
        self.write(LogSeverities.CRITICAL, msg_or_ex, ex = ex, source = source or self.source or self, *args, **kwargs)
        
    def notify(self, payload: dict):
        self.write(LogSeverities.DEBUG, json.dumps(payload))
        
    def write(self, sev: LogSeverities, msg_or_ex: object, ex: Exception = None, source: object = None, *args, **kwargs):
        try:
            if self.min_sev.value is None or sev.value >= self.min_sev.value:
                if not isinstance(source, str):
                    source = (source or self.source or self).__class__
                    
                if isinstance(msg_or_ex, str):
                    self._write(source, sev, msg_or_ex, ex, *args, **kwargs)
                elif isinstance(msg_or_ex, Exception):
                    self._write(source, sev, msg_or_ex.message, ex or msg_or_ex, *args, **kwargs)
                elif isinstance(ex, Exception):
                    self._write(source, sev, ex.message, ex, *args, **kwargs)
                else:
                    raise ValueError(f'Must provide a message string or exception')
        except BaseException as logEx:
            print(f'An unhanled exception occured while calling {self.__class__}.write:: {logEx}')
        
    def _write(self, source: str, sev: LogSeverities, msg: str, ex: Exception = None, *args, **kwargs):
        raise InterfaceError()
    
    
class ConsoleLogWriter(ILogWriter):
    def __init__(self, source = None, min_sev: LogSeverities = LogSeverities.INFO, print_inner_ex: bool = True):
        super().__init__(source, min_sev)
        self.print_inner_ex = print_inner_ex

    def _write(self, source: str, sev: LogSeverities, msg: str, ex: Exception = None, *args, **kwargs):
      print(f'[{source}]->{sev}:: {msg}') 
      
      print_ex(ex, self.print_inner_ex)