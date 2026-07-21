import traceback
import sys
import os
from typing import Iterable, Optional, Sized, TextIO, Union
from enum import Enum
from .__init__ import *
from .events import Event
import logging
if module_exists("click"):
    import click
else:
    click = None
if module_exists("systemd"):
    from systemd import journal
else:
    journal = None

PRINT_STACK_DEFAULT = True

class AnsiCodeBase:
    NONE = ""
    ESCAPE = "\033["
    ARG_SEPARATOR = ";"

    @staticmethod
    def combine(*codes) -> str:
        # Combine multiple ANSI codes into a single string
        return ';'.join(str(code) for code in codes)
    
    def __init__(self, content: str):
        self.content = content

    def print(self):
        # Return the ANSI escape code representation of the string
        return f"{self.ESCAPE}{self}{self.terminator}"
    
    def print_arg(self) -> str:
        # Return the string representation of the ANSI code for use as an argument
        return str(self)
    
    @property
    def terminator(self) -> str:
        return ""
    
    @property
    def is_empty(self) -> bool:
        return self.content is None or len(self.content) == 0
    
    def __str__(self) -> str:
        return self.content
    
    def __repr__(self) -> str:
        return f"AnsiCodeBase({self.content!r})"


class AnsiStyleBase(AnsiCodeBase):
    STYLE_TERMINATOR = "m"

    def __init__(self, content: str):
        super().__init__(content)

    def print(self):
        # Return the ANSI escape code representation of the string
        return f"{AnsiCodeBase.ESCAPE}{self}{AnsiStyleBase.STYLE_TERMINATOR}"
    
    @property
    def terminator(self) -> str:
        return AnsiStyleBase.STYLE_TERMINATOR

# https://gist.github.com/fnky/458719343aabd01cfb17a3a4f7296797
class AnsiTextMode(AnsiStyleBase):
    RESET = AnsiStyleBase('0')
    BOLD = AnsiStyleBase('1')
    DIM = AnsiStyleBase('2')
    ITALIC = AnsiStyleBase('3')
    UNDERLINE = AnsiStyleBase('4')
    BLINK_SLOW = AnsiStyleBase('5')
    BLINK_FAST = AnsiStyleBase('6')
    REVERSE = AnsiStyleBase('7')
    HIDDEN = AnsiStyleBase('8')
    STRIKETHROUGH = AnsiStyleBase('9')


class AnsiColorFG(AnsiStyleBase):
    RESET = AnsiStyleBase('0')
    BLACK = AnsiStyleBase('30')
    RED = AnsiStyleBase('31')
    GREEN = AnsiStyleBase('32')
    YELLOW = AnsiStyleBase('33')
    BLUE = AnsiStyleBase('34')
    MAGENTA = AnsiStyleBase('35')
    CYAN = AnsiStyleBase('36')
    WHITE = AnsiStyleBase('37')
    DEFAULT = AnsiStyleBase('39')
    BRIGHT_BLACK = AnsiStyleBase('90')
    BRIGHT_RED = AnsiStyleBase('91')
    BRIGHT_GREEN = AnsiStyleBase('92')
    BRIGHT_YELLOW = AnsiStyleBase('93')
    BRIGHT_BLUE = AnsiStyleBase('94')
    BRIGHT_MAGENTA = AnsiStyleBase('95')
    BRIGHT_CYAN = AnsiStyleBase('96')
    BRIGHT_WHITE = AnsiStyleBase('97')


class AnsiColorBG(AnsiStyleBase):
    RESET = AnsiStyleBase('0')
    BLACK = AnsiStyleBase('40')
    RED = AnsiStyleBase('41')
    GREEN = AnsiStyleBase('42')
    YELLOW = AnsiStyleBase('43')
    BLUE = AnsiStyleBase('44')
    MAGENTA = AnsiStyleBase('45')
    CYAN = AnsiStyleBase('46')
    WHITE = AnsiStyleBase('47')
    DEFAULT = AnsiStyleBase('49')
    BRIGHT_BLACK = AnsiStyleBase('100')
    BRIGHT_RED = AnsiStyleBase('101')
    BRIGHT_GREEN = AnsiStyleBase('102')
    BRIGHT_YELLOW = AnsiStyleBase('103')
    BRIGHT_BLUE = AnsiStyleBase('104')
    BRIGHT_MAGENTA = AnsiStyleBase('105')
    BRIGHT_CYAN = AnsiStyleBase('106')
    BRIGHT_WHITE = AnsiStyleBase('107')


class AnsiFGColor256(AnsiStyleBase):
    def __init__(self, code: int | str):
        if isinstance(code, str):
            try:
                fg = int(code)
            except ValueError:
                raise ValueError(f"Foreground color code must be an integer in the range 0-255, got: {code}")
        elif isinstance(code, int):
            fg = code
        else:
            raise ValueError(f"Foreground color code must be an integer in the range 0-255, got: {code}")

        if not (0 <= fg <= 255):
            raise ValueError("Foreground color code must be in the range 0-255")
        super().__init__(f"38;5;{fg}")


class AnsiBGColor256(AnsiStyleBase):
    def __init__(self, code: int | str):
        if isinstance(code, str):
            try:
                bg = int(code)
            except ValueError:
                raise ValueError(f"Background color code must be an integer in the range 0-255, got: {code}")
        elif isinstance(code, int):
            bg = code
        else:
            raise ValueError(f"Background color code must be an integer in the range 0-255, got: {code}")

        if not (0 <= bg <= 255):
            raise ValueError("Background color code must be in the range 0-255")
        super().__init__(f"48;5;{bg}")


class AnsiColorRGB(AnsiStyleBase):
    def __init__(self, r: int, g: int, b: int):
        if not (0 <= r <= 255 and 0 <= g <= 255 and 0 <= b <= 255):
            raise ValueError("RGB color codes must be in the range 0-255")
        self.r = r
        self.g = g
        self.b = b
        super().__init__(f"38;2;{r};{g};{b}")


type AnsiCodeType = AnsiCodeBase | AnsiStyleBase | AnsiTextMode | AnsiColorFG | AnsiColorBG | str | Iterable[AnsiCodeBase | AnsiStyleBase | AnsiTextMode | AnsiColorFG | AnsiColorBG | str]


class AnsiCodes:
    def __init__(self, code: AnsiCodeType):
        self.__code = code

    def print(self) -> str:
        code = self.__code
        if code is None:
            return ""
        elif isinstance(code, Iterable) and not isinstance(code, str):
            code_str = ""
            codes: dict[str, list[AnsiCodeBase]] = {}
            for c in code:
                if isinstance(c, AnsiCodeBase):
                    code_str += c.print()
                elif isinstance(c, str):
                    code_str += AnsiCodeBase(c).print()
                else:
                    raise ValueError(f"Invalid or mixed code types in iterable: {type(c)} in iterable: {type(code)}")
            return code_str
        elif isinstance(code, str):
            return AnsiCodeBase(code).print()
        elif isinstance(code, AnsiCodeBase):
            return code.print()
        else:
            raise ValueError(f"Invalid code type: {type(code)}")

    
class LogSeverities(Enum):
    ERROR = 0
    WARN = 1
    INFO = 2
    VERBOSE = 3
    DEBUG = 4 # TODO: rename/remove since we can't have a log function named for this
    NONE = 1000
    
    
class LogEntry:
    def __init__(self, msg, severity: LogSeverities=LogSeverities.NONE, ex: Exception = None, source: object = None, 
                 style: AnsiCodes=None, newline: Optional[str]='\n', io: dict[LogSeverities, TextIO]=None, **kwargs):
        self.ex = ex
        self.severity: LogSeverities = severity
        self.source: object = source
        self.style: AnsiCodes = style
        self.newline: Optional[str] = newline
        self.io = io
        self.__timestamp = now()
        self.kwargs = kwargs

        if isinstance(msg, Exception):
            if self.ex is None:
                self.ex = msg
            msg = str(msg)
        elif isinstance(msg, str):
            self.msg = msg.strip()
            
            if self.ex is None:
                self.ex = Exception(msg)
        else:
            self.msg = str(msg)
    
    @property
    def timestamp(self):
        return self.__timestamp

    def __str__(self):
        return f"{self.severity.name}: {self.msg} (source: {self.source})"
    
    def __repr__(self):
        return f"LogEntry({self.msg!r}, {self.severity!r}, {self.source!r})"
    

class LogTheme:
    def __init__(self, 
                verbose: AnsiCodes=AnsiCodes([AnsiFGColor256(240), AnsiTextMode.ITALIC]),
                info: AnsiCodes=AnsiCodes(AnsiFGColor256(39)), 
                warn: AnsiCodes=AnsiCodes(AnsiColorFG.YELLOW),
                error: AnsiCodes=AnsiCodes([AnsiColorFG.RED, AnsiTextMode.BOLD]),
                debug: AnsiCodes=AnsiCodes(AnsiColorFG.MAGENTA)):
        self.error = error
        self.warn = warn
        self.info = info
        self.verbose = verbose
        self.debug = debug
        self.__theme_map = {
            LogSeverities.ERROR: self.error,
            LogSeverities.WARN: self.warn,
            LogSeverities.INFO: self.info,
            LogSeverities.VERBOSE: self.verbose,
            LogSeverities.DEBUG: self.debug
        }
    
    def get_style(self, severity: LogSeverities) -> AnsiCodes | None:
        return self.__theme_map.get(severity, None)



class LogConfig:
    def __init__(self, min_severity: LogSeverities = LogSeverities.INFO, write_to_journal=True, write_to_stdout=True, write_to_stderr=False,
                error_thresh=LogSeverities.ERROR, print_inner_ex: bool = True, print_stack = True, print_name=True, print_source=False, silent=False,
                log_color: bool = True, theme: LogTheme = None, spacer_str: str = "   ", depth_section_chars = [("*", "#"), ("+", "-"), (",", ".")],
                print_severity=True, print_timestamp=False, write_to_click=False, io: dict[LogSeverities, TextIO]=None):
        self.min_severity = min_severity
        self.write_to_journal = write_to_journal
        self.write_to_stdout = write_to_stdout
        self.write_to_stderr = write_to_stderr
        self.write_to_click = write_to_click
        self.error_thresh = error_thresh
        self.print_inner_ex = print_inner_ex
        self.print_stack = print_stack
        self.print_name = print_name
        self.print_source = print_source
        self.print_severity = print_severity
        self.print_timestamp = print_timestamp
        self.silent = silent
        self.log_color = log_color
        self.spacer_str = spacer_str
        self.depth_section_chars = depth_section_chars
        self.io = io
        self.theme = theme if theme else LogTheme()


class LogWriter:
    SILENT: bool = False
    DEF_LOG_LEVEL: LogSeverities = LogSeverities.INFO
    
    def __init__(self, source=None, name:str=None, cfg: LogConfig=None, min_sev: LogSeverities = None, 
                write_to_journal=True, write_to_stdout=True, print_inner_ex: bool = True, print_stack = True,
                print_name=True, print_source=False, silent=False):
        self.source: object = source
        self.name: str = name or (self.source.__class__.__name__ if hasattr(self.source, '__class__') else str(self.source))
        self.config: LogConfig = cfg or LogConfig()
        self.min_sev: LogSeverities = min_sev if min_sev is not None else LogWriter.DEF_LOG_LEVEL
        self.write_to_journal = write_to_journal
        self.write_to_stdout = write_to_stdout
        self.print_inner_ex = print_inner_ex
        self.print_stack = print_stack
        self.print_name = print_name
        self.print_source = print_source
        self.silent = silent
    
    def __print_exception(ex: Exception, trace=None, print_stack = PRINT_STACK_DEFAULT, io: TextIO=None):
        if trace:
            ex = ex.with_traceback(trace)
        else:
            ex = ex.with_traceback(sys.exc_info()[2])
            
        if isinstance(ex, ExceptionGroup):
            for e in ex.exceptions:
                __print_exception(e, io=io, trace=trace, print_stack=PRINT_STACK_DEFAULT)
        else:
            __print(LogEntry(f"ERROR: {str(ex)}", style=AnsiColorFG.RED, severity=LogSeverities.ERROR), io=io)
            
        # TODO: review this, many ways to do this and not sure which is best
        if trace and not silent:
            __change_fg_color(AnsiColorFG.YELLOW)
            traceback.print_tb(trace)
            __change_fg_color(AnsiColorFG.RESET)
        elif print_stack and not silent:
            exc_type, exc_value, exc_traceback = sys.exc_info()
            if exc_type is not None or exc_value is not None or exc_traceback is not None:
                lines = traceback.format_exception(exc_type, exc_value, exc_traceback, limit=8)
                for line in lines:
                    for subline in line.split("\n"):
                        if subline:
                            __print(LogEntry(subline, style=AnsiColorFG.YELLOW, severity=LogSeverities.ERROR), io=io)
    
    def write_msg(self, entry: LogEntry):
        if entry is None:
            return

        # self.write(entry.severity, entry.msg, ex=entry.ex, source=entry.source)
        cfg = self.config

        if not cfg.silent and (cfg.min_severity is None or entry.severity.value <= cfg.min_severity.value):
            if not isinstance(entry, LogEntry):
                warn(f"LogWriter.write_msg called with msg type: {type(entry)}, attempting to create LogEntry from it: {entry}")
                if isinstance(entry, str) or isinstance(entry, Exception):
                    entry = LogEntry(entry)
                else:
                    entry = LogEntry(str(entry))
            
            msg = ""

            if cfg.print_severity:
                msg = f"{entry.severity.name} "

            if cfg.print_timestamp:
                msg = f"{entry.timestamp}: "

            if cfg.print_name and self.name is not None:
                msg = f"[{self.name}]"

            if cfg.print_source:
                source = entry.source if entry.source else self.source
                if source is not None and not isinstance(source, str):
                    source = str(source)
                    
                if source is not None:
                    msg = f"{msg}<{source}>"
                    
            msg = f"{msg} {entry.msg}"

            io = cfg.io.get(entry.severity, None) if cfg.io else None

            if cfg.write_to_stdout:
                if entry.severity == LogSeverities.ERROR:
                    error(msg, ex=entry.ex, trace=sys.exc_info()[2], print_stack=self.print_stack)
                elif entry.severity == LogSeverities.WARN:
                    warn(msg)
                elif entry.severity == LogSeverities.INFO:
                    info(msg)
                elif entry.severity == LogSeverities.VERBOSE:
                    verbose(msg)
                elif entry.severity == LogSeverities.DEBUG:
                    log(msg, color=AnsiColorFG.YELLOW)
                else:
                    log(msg, color=AnsiColorFG.DEFAULT)

            if cfg.write_to_click and module_exists("click"):
                click.echo(msg, file=io, nl=entry.newline is not None and entry.newline != "", color=entry.style != None)
                
            if self.write_to_journal and module_exists("systemd"):
                if source is None and self.name is None:
                    error("LogWriter.write called without source or name, cannot write to systemd journal without identifier")
                else:
                    try:
                        log_id = self.name if self.name else source if source else self.source if self.source else "LogWriter"
                        if not isinstance(log_id, str):
                            log_id = str(log_id)

                        result = journal.send(f"{log_id}: {msg}", SYSLOG_IDENTIFIER=log_id, PRIORITY=entry.severity.value)
                        if result is not None:
                            verbose(f"Systemd journal write result: {result}")
                    except Exception as ex:
                        error(f"Failed to write to systemd journal: {ex}", ex)
            
    def write(self, severity: LogSeverities, msg, ex: Exception = None, source: object = None, io: TextIO=None):
        if not self.silent and (self.min_sev is None or severity.value <= self.min_sev.value):
            if isinstance(msg, LogEntry):
                warn(f"LogWriter.write called with LogEntry, ignoring additional LogEntry properties: {msg}")
                msg = msg.msg
            
            if isinstance(msg, Exception):
                if ex is None:
                    ex = msg
                msg = str(msg)
            elif isinstance(msg, str):
                msg = msg.strip()

                if ex is None:
                    ex = Exception(msg)
            else:
                msg = str(msg).strip()
            
            if self.print_source:
                source = source if source else self.source
                if source is not None and not isinstance(source, str):
                    source = str(source)
                    
                if source is not None:
                    msg = f"{source}:: {msg}"
                    
            if self.print_name and self.name is not None:
                msg = f"{self.name}:: {msg}"
            
            if self.write_to_stdout:
                if severity == LogSeverities.ERROR:
                    error(msg, ex=ex, trace=sys.exc_info()[2], print_stack=self.print_stack)
                elif severity == LogSeverities.WARN:
                    warn(msg)
                elif severity == LogSeverities.INFO:
                    info(msg)
                elif severity == LogSeverities.VERBOSE:
                    verbose(msg)
                elif severity == LogSeverities.DEBUG:
                    log(msg, color=AnsiColorFG.YELLOW)
                else:
                    log(msg, color=AnsiColorFG.DEFAULT)

            if self.cfg.write_to_click and click:
                click.echo(msg, file=io, nl=newline != None and newline != "", color=color != None)
                
            if self.write_to_journal:
                if source is None and self.name is None:
                    error("LogWriter.write called without source or name, cannot write to systemd journal without identifier")
                else:
                    try:
                        id = self.name if self.name else source if source else self.source if self.source else "LogWriter"
                        if not isinstance(id, str):
                            id = str(id)

                        result = journal.send(f"{id}: {msg}", SYSLOG_IDENTIFIER=id, PRIORITY=severity.value)
                        if result is not None:
                            verbose(f"Systemd journal write result: {result}")
                    except Exception as ex:
                        error(f"Failed to write to systemd journal: {ex}", ex)
    
    def verbose(self, msg):
        self.write(LogSeverities.VERBOSE, msg)

    def info(self, msg):
        self.write(LogSeverities.INFO, msg)

    def warn(self, msg):
        self.write(LogSeverities.WARN, msg)

    def error(self, msg_or_ex: str | Exception, ex: Exception=None, trace=None, print_stack = PRINT_STACK_DEFAULT):
        self.write(LogSeverities.ERROR, msg_or_ex, ex=ex)
        
    def set_log_level(self, threshold: LogSeverities):
        self.min_sev = threshold


on_log_write_event: Event = Event("on_log_write")
log_threshold: LogSeverities = LogSeverities.INFO
silent = False
spacer = "   "
d = 0
__depth_section_chars = [("*", "#"), ("+", "-"), (",", ".")]

section_stack = []

logging.getLogger("")

LOG_THRESHOLD: LogSeverities = LogSeverities.INFO
LOG_SILENT: bool = False
LOG_COLOR: bool = True

__DEF_LOG_WRITER = LogWriter()

def __get_terminal_width():
    try:
        return os.get_terminal_size().columns
    except:
        return 60

def __space(d: int):
    return spacer * d

def __print(entry: LogEntry, cfg: LogConfig = None, style: AnsiCodes=None, io: TextIO=None) -> None:
    # threshold = env_get().get_enum("LOG_THRESHOLD", LogSeverities, log_threshold)
    cfg = cfg if cfg else __DEF_LOG_WRITER.config

    if not cfg.silent:
        msg: str = entry.msg
        style: AnsiCodes | None = style if style is not None else entry.style if entry.style is not None else cfg.theme.get_style(entry.severity)
        newline: Optional[str] = entry.newline
        severity: LogSeverities = entry.severity

        threshold = cfg.min_severity
        if severity.value > threshold.value:
            return
        
        # if not silent and not env_get().get_bool("LOG_SILENT", False):
        plain_msg = msg
        if style and cfg.log_color:
            msg = f'{__space(d)}%s%s%s' % (style.print(), msg, AnsiColorFG.RESET.print())
        else:
            msg = f'{__space(d)}{msg}'

        if click:
            click.echo(msg, file=io, nl=newline != None and newline != "", color=style != None)
        else:
            print(msg, end=newline, file=io, flush=True)
        
        if on_log_write_event.has_subscribers:
            on_log_write_event.emit(entry)
        
def __change_fg_color(color: AnsiCodes, io: TextIO=None, newline=None) -> None:
    __print(LogEntry("", style=color, io=io, newline=newline))

def __change_bg_color(color: AnsiCodes, io: TextIO=None, newline=None) -> None:
    __print(LogEntry("", style=color, io=io, newline=newline))

def indent(amt):
    global d
    d += amt
    if d < 0:
        d = 0

def indent_to(val):
    global d
    d = val
    if d < 0:
        d = 0

def h1(msg):
    log(f"\n\n*********************** {msg} **************************")

def h2(msg):
    log(f"\n............ {msg} ............")

def begin_section(title, ignore_depth=False):
    log(f"begin_section depth: {d}")
    col = __get_terminal_width() - 8
    
    log_newline()
    depth_char = __depth_section_chars[0] if ignore_depth else \
                    __depth_section_chars[d] if d < len(__depth_section_chars) else \
                    __depth_section_chars[-1]
    log(depth_char[0] * col)
    title_str = f"|        BEGIN[: {title} :]"
    log(title_str + " " * (col - len(title_str) - 1) + "|")
    log(depth_char[0] * col)
    indent(1)
    global section_stack
    section_stack.append(title)

def end_section(title=None, ignore_depth=False):
    indent(-1)
    col = __get_terminal_width() - 8

    global section_stack
    prev_title = section_stack.pop()
    
    if title and title != prev_title:
        error(str(f"end_section: title mismatch: {title} != {prev_title}"))
        
    _, depth_char = __depth_section_chars[0] if ignore_depth else \
                    __depth_section_chars[d] if d < len(__depth_section_chars) else \
                    __depth_section_chars[-1]
        
    log(depth_char * col)
    title_str = f"|        END[: {title} :]"
    log(title_str + " " * (col - len(title_str) - 1) + "|")
    log(depth_char * col)
    log_newline()
    
def log_newline(newline: Optional[str]='\n', io: TextIO=None):
    if not silent:
        __print(LogEntry("", newline=newline), io=io)

def log(msg = "", color: AnsiCodes=None, newline: Optional[str]='\n', io: TextIO=None):
    if not silent:
        if msg != None and len(msg) > 0:
            __print(LogEntry(f"{__space(d)}{msg}", style=color, newline=newline), io=io)
        else:
            __print(LogEntry("(empty)", style=color, newline=newline), io=io)

def verbose(msg):
    if not silent:
        __print(LogEntry(f"VERBOSE: {msg}", severity=LogSeverities.VERBOSE))

def info(msg):
    if not silent:
        __print(LogEntry(f"INFO: {msg}", severity=LogSeverities.INFO))

def warn(msg):
    if not silent:
        __print(LogEntry(f"WARN: {msg}", severity=LogSeverities.WARN))

def __print_exception(ex: Exception, trace=None, print_stack = PRINT_STACK_DEFAULT, io: TextIO=None):
    if trace:
        ex = ex.with_traceback(trace)
    else:
        ex = ex.with_traceback(sys.exc_info()[2])
        
    if isinstance(ex, ExceptionGroup):
        for e in ex.exceptions:
            __print_exception(e, io=io, trace=trace, print_stack=PRINT_STACK_DEFAULT)
    else:
        __print(LogEntry(f"ERROR: {str(ex)}", severity=LogSeverities.ERROR), io=io)
        
    # TODO: review this, many ways to do this and not sure which is best
    if trace and not silent:
        __change_fg_color(AnsiCodes(AnsiColorFG.YELLOW))
        traceback.print_tb(trace)
        __change_fg_color(AnsiCodes(AnsiColorFG.RESET))
    elif print_stack and not silent:
        exc_type, exc_value, exc_traceback = sys.exc_info()
        if exc_type is not None or exc_value is not None or exc_traceback is not None:
            lines = traceback.format_exception(exc_type, exc_value, exc_traceback, limit=8)
            for line in lines:
                for subline in line.split("\n"):
                    if subline:
                        __print(LogEntry(subline, style=AnsiCodes(AnsiColorFG.YELLOW), severity=LogSeverities.ERROR), io=io)
        
def error(msg_or_ex: str | Exception, ex: Exception=None, trace=None, print_stack = PRINT_STACK_DEFAULT):
    if not isinstance(msg_or_ex, Exception):
        msg = str(msg_or_ex)
        msg_or_ex = Exception(msg_or_ex)
    else:
        msg = str(msg_or_ex)
        
    if ex:
        msg_or_ex = ExceptionGroup(msg, [msg_or_ex, ex])
            
    __print_exception(msg_or_ex, trace=trace, print_stack=print_stack, io=sys.stdout)

def throw(msg_or_ex: str | Exception, trace=None, print_stack = PRINT_STACK_DEFAULT):
    error(msg_or_ex, trace=trace, print_stack=print_stack)

    if isinstance(msg_or_ex, BaseException):
        raise msg_or_ex
    else:
        raise Exception(msg_or_ex)

def set_log_level(threshold: LogSeverities):
    global log_threshold
    global silent
    
    log_threshold = threshold
    silent = threshold == LogSeverities.NONE




# TODO: leftover from original beget code, should be removed or refactored into the above code
# class INotificationService:
#     def notify(self, payload: dict):
#         raise NotImplementedError()
    
    
# class LogSeverities(AutoEnum):
#     DEBUG = ()
#     INFO = ()
#     NOTICE = ()
#     WARN = ()
#     ERROR = ()
#     CRITICAL = ()

    
# class ILogWriter(INotificationService):
#     def __init__(self, source = None, min_sev: LogSeverities = LogSeverities.INFO):
#         self.source: object = source or self
#         self.min_sev: LogSeverities = min_sev
        
#     def debug(self, msg_or_ex, ex: Exception = None, source: object = None, *args, **kwargs):
#         self.write(LogSeverities.DEBUG, msg_or_ex, ex = ex, source = source or self.source or self, *args, **kwargs)
    
#     def info(self, msg_or_ex, ex: Exception = None, source: object = None, *args, **kwargs):
#         self.write(LogSeverities.INFO, msg_or_ex, ex = ex, source = source or self.source or self, *args, **kwargs)
        
#     def notice(self, msg_or_ex, ex: Exception = None, source: object = None, *args, **kwargs):
#         self.write(LogSeverities.NOTICE, msg_or_ex, ex = ex, source = source or self.source or self, *args, **kwargs)
        
#     def warn(self, msg_or_ex, ex: Exception = None, source: object = None, *args, **kwargs):
#         self.write(LogSeverities.WARN, msg_or_ex, ex = ex, source = source or self.source or self, *args, **kwargs)
        
#     def error(self, msg_or_ex, ex: Exception = None, source: object = None, *args, **kwargs):
#         self.write(LogSeverities.ERROR, msg_or_ex, ex = ex, source = source or self.source or self, *args, **kwargs)
        
#     def critical(self, msg_or_ex, ex: Exception = None, source: object = None, *args, **kwargs):
#         self.write(LogSeverities.CRITICAL, msg_or_ex, ex = ex, source = source or self.source or self, *args, **kwargs)
        
#     def notify(self, payload: dict):
#         self.write(LogSeverities.DEBUG, json.dumps(payload))
        
#     def write(self, sev: LogSeverities, msg_or_ex: object, ex: Exception = None, source: object = None, *args, **kwargs):
#         try:
#             if self.min_sev.value is None or sev.value >= self.min_sev.value:
#                 if not isinstance(source, str):
#                     source = (source or self.source or self).__class__
                    
#                 if isinstance(msg_or_ex, str):
#                     self._write(source, sev, msg_or_ex, ex, *args, **kwargs)
#                 elif isinstance(msg_or_ex, Exception):
#                     self._write(source, sev, msg_or_ex.message, ex or msg_or_ex, *args, **kwargs)
#                 elif isinstance(ex, Exception):
#                     self._write(source, sev, ex.message, ex, *args, **kwargs)
#                 else:
#                     raise ValueError(f'Must provide a message string or exception')
#         except BaseException as logEx:
#             print(f'An unhanled exception occured while calling {self.__class__}.write:: {logEx}')
        
#     def _write(self, source: str, sev: LogSeverities, msg: str, ex: Exception = None, *args, **kwargs):
#         raise InterfaceError()
    
    
# class ConsoleLogWriter(ILogWriter):
#     def __init__(self, source = None, min_sev: LogSeverities = LogSeverities.INFO, print_inner_ex: bool = True):
#         super().__init__(source, min_sev)
#         self.print_inner_ex = print_inner_ex

#     def _write(self, source: str, sev: LogSeverities, msg: str, ex: Exception = None, *args, **kwargs):
#       print(f'[{source}]->{sev}:: {msg}') 
      
#       print_ex(ex, self.print_inner_ex)