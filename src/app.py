# TODO: reconcile this with apps.py, this came from tyos/gtrpal so make sure it belongs here

# from __init__ import *
from .fs import *
from .log import *
from pathlib import Path
import traceback
import capturer
import inspect
from typing import Callable


class App:
    def __init__(self, main_func, app_name:str=None, log_dir: PathType=None):
        self.main_func = main_func
        self.log_dir = path(log_dir) if log_dir else get_cwd()
        self.log_file = None
        self.err_file = None
        self.exit_code = 0
        
    def run(self):
        with begin_log_capture() as app_log:
            try:    
                self.main_func()
            except Exception as ex:
                self.exit_code = 1
                error(f"Unhandled exception in app main: {ex}", print_stack=False)
                traceback.print_exc()
                traceback.print_stack()

            log(f"app exiting with code: {self.exit_code}")
            
            try:
                log_dump(app_log, self.log_file, self.err_file)
            except Exception as ex:
                self.exit_code = 1
                error(f"Unhandled exception in app cleanup: {ex}", print_stack=False)
                traceback.print_exc()
                traceback.print_stack()
        
        exit(self.exit_code)


def begin_log_capture(merged = False):
    return capturer.CaptureOutput(merged)

def log_dump(capt: capturer.CaptureOutput, log_out: str | Path | PathNode = None, err_out: str | Path | PathNode = None):
    log_file = path(log_out) if log_out else None
    err_file = path(err_out) if err_out else log_file
    
    if log_file:
        log_file.write(capt.stdout.get_text())
    if err_file:
        err_file.write(capt.stderr.get_text())

def run_tool(main_func: Callable | list[Callable], title: str=None, 
            log_file: str | Path | PathNode = None, 
            err_file: str | Path | PathNode = None,
            echo=True):
    exit_code = 0
    
    with begin_log_capture() as app_log:
        try:
            if title:
                h1(title)
            else:
                frame = inspect.stack()[1]
                module = inspect.getmodule(frame[0])
                filename = module.__file__
                title = path(filename).name_without_ext
                
            if not isinstance(main_func, list):
                main_func = [main_func]
            
            h1(f"{title} STARTING {len(main_func)} MAIN FUNCTIONS")
            
            if not log_file:
                log_file = rolling_file(DEFAULT_LOG_DIR[f"{title}_stdout.log"])
                log(f"logging stdout to: {log_file.absolute}")
            if not err_file:
                err_file = rolling_file(DEFAULT_LOG_DIR[f"{title}_stderr.log"])
                log(f"logging stderr to: {err_file.absolute}")
            
            for func in main_func:
                func_name = func.__name__ if hasattr(func, "__name__") else func.name if hasattr(func, "name") else "(unknown)"
                h2(f"running main_func: {func_name}")
                indent(1)
                func()
                indent(-1)
        except Exception as ex:
            exit_code = 1
            error(f"Unhandled exception in app main: {ex}", print_stack=False)
            traceback.print_exc()
            traceback.print_stack()
            raise

        log(f"app exiting with code: {exit_code}")
        
        try:
            log_dump(app_log, log_file, err_file)
        except Exception as ex:
            exit_code = 1
            error(f"Unhandled exception in app cleanup: {ex}", print_stack=False)
            traceback.print_exc()
            traceback.print_stack()
            raise
    
    h1(f"{title} EXITING WITH CODE: {exit_code}")
    
    exit(exit_code)

