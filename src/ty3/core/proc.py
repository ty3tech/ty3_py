import asyncio
import os
from multiprocessing import Process
import re
import subprocess
from types import FunctionType
from typing import Any, List, TextIO
from ty3.core.log import *
from ty3.core.fs import *



def fit_text_in_terminal(out: str) -> str:
    """Fit text in terminal, if the string is not fit replace center with `...`"""
    space_for_dots = 3  # Space for "..."
    terminal_width, _ = os.get_terminal_size()
    if not terminal_width:
        return out
    if terminal_width <= space_for_dots:
        # if the wide of the terminal is too small just print dots
        return '.' * terminal_width
    if len(out) >= terminal_width:
        elide_size = (terminal_width - space_for_dots) // 2
        # cut out the middle part of the output if it does not fit in the terminal
        return '...'.join([out[:elide_size], out[len(out) - elide_size:]])
    return out


# def run_cmd(cmd: list, cwd: PathType = None, throw_on_error = True):
#     log(f"running command: {cmd}")
    
#     with Popen(cmd, cwd=cwd if cwd else build_dir.absolute, 
#                 stdout=PIPE, stderr=STDOUT) as proc:
#         output = proc.stdout.readlines()
#         for line in output:
#             log(line.decode("utf-8").strip())
            
#         returncode = proc.wait()
        
#         if throw_on_error:
#             if returncode != 0:
#                 throw(f"command exited with code: {returncode}")
#             else:
#                 log(f"command exited normally")
        
#         return returncode




class Proc:
    def __init__(self, args: list | str, tool_name: str=None, cwd: Optional[PathType]=None, env: Optional[Dict]=None, 
                custom_error_handler: Optional[FunctionType]=None, base_dir: Optional[str]=None, 
                hints: bool=False, force_progression: bool=False, interactive: bool=False, 
                convert_output: bool=False, stdout_file: PathType=None, stderr_file: PathType=None,
                echo=True, throw_on_error=False) -> None:
        self.tool_name = tool_name
        if not self.tool_name:
            exe_name = path(args[0])
            if exe_name.exists:
                self.tool_name = exe_name.name_without_ext

        if args is not None and isinstance(args, str):
            # TODO: should we split the args here or leave it to the caller?
            args = args.split()

        self.args = [str(arg) for arg in args] if args else []
        self.cwd = path(cwd) if cwd else get_cwd()
        self.env = env
        self.custom_error_handler = custom_error_handler
        # base_dir sets by tools that do not use build directory as cwd
        self.base_dir = base_dir or cwd
        self.hints = hints
        self.force_progression = force_progression
        self.interactive = interactive
        self.convert_output = convert_output
        self.echo = echo
        self.stdout = None
        self.stderr = None
        self.process = None
        self.__stdout_file = rolling_file(stdout_file) if stdout_file else rolling_file(DEFAULT_LOG_DIR[f"{self.tool_name}_stdout.log"])
        self.__stderr_file = rolling_file(stderr_file) if stderr_file else rolling_file(DEFAULT_LOG_DIR[f"{self.tool_name}_stderr.log"])
        self.__throw_on_error = throw_on_error
        self.return_code = None

    def run(self, cmd: list | str = None, env_copy: Dict = None):
        def quote_arg(arg) -> str:
            """ Quote the `arg` with whitespace in them because it can cause problems when we call it from a subprocess."""
            if re.match(r"^(?![\'\"]).*\s.*", str(arg)):
                return ''.join(["'", str(arg), "'"])
            return arg
        
        if cmd is not None and isinstance(cmd, str):
            # TODO: should we split the args here or leave it to the caller?
            cmd = cmd.split()
        
        cmd_args = [str(arg) for arg in cmd] if cmd else self.args
        env_copy = env_copy if env_copy else self.env
        display_args = ' '.join(quote_arg(arg) for arg in self.args)
        
        print('Running %s in directory %s' % (self.tool_name, quote_arg(self.cwd)))
        print('Executing "%s"...' % str(display_args))

        env_copy = dict(os.environ)
        env_copy.update(self.env or {})

        process: Union[Process, subprocess.CompletedProcess[bytes]]
        if self.hints:
            process, stderr_output_file, stdout_output_file = asyncio.run(self.run_async(cmd_args, env_copy))
            self.process = process
            self.stdout = stdout_output_file
            self.stderr = stderr_output_file
        else:
            self.process = subprocess.run(cmd_args, env=env_copy, cwd=self.cwd.absolute, capture_output=True, text=True)
            self.stdout = self.process.stdout
            self.stderr = self.process.stderr
        
        self.return_code = self.process.returncode

        # TODO: write to provided stdout/stderr log files?
        if self.__stdout_file:
            self.__stdout_file.write(self.stdout)
        if self.__stderr_file:
            self.__stderr_file.write(self.stderr)
        
        if self.return_code == 0:
            return

        if self.custom_error_handler:
            self.custom_error_handler(self)
            return

        if self.__stdout_file and self.__stderr_file:
            # hints in interactive mode were already processed, don't print them again
            # if not self.interactive:
            #     for hint in generate_hints(stderr_output_file, stdout_output_file):
            #         yellow_print(hint)
            (throw if self.__throw_on_error else error)('{} failed with exit code {}, output of the command is in the {} and {}'.format(self.tool_name, self.return_code,
                            self.__stderr_file, self.__stdout_file))

        (throw if self.__throw_on_error else error)('{} failed with exit code {}'.format(self.tool_name, self.return_code))

        
    def __call__(self) -> None:
        return self.run()
        
    async def run_async(self, cmd: list | str = None, env_copy: Dict = None) -> tuple[Process, Optional[str], Optional[str]]:
        """ Run the `cmd` command with capturing stderr and stdout from that function and return returncode
        and of the command, the id of the process, paths to captured output """
        log_dir_name = 'log'
        try:
            os.mkdir(os.path.join(self.base_dir, log_dir_name))
        except Exception:
            pass
        # Note: we explicitly pass in os.environ here, as we may have set IDF_PATH there during startup
        # limit was added for avoiding error in idf.py confserver
        try:
            if cmd is not None and isinstance(cmd, str):
                # TODO: should we split the args here or leave it to the caller?
                cmd = cmd.split()
                
            p = await asyncio.create_subprocess_exec(*(cmd if cmd else self.args), env=env_copy if env_copy else self.env, limit=1024 * 256, cwd=self.cwd.absolute, stdout=asyncio.subprocess.PIPE,
                                                    stderr=asyncio.subprocess.PIPE)
        except NotImplementedError:
            message = f'ERROR: {sys.executable} doesn\'t support asyncio. The issue can be worked around by re-running idf.py with the "--no-hints" argument.'
            if sys.platform == 'win32':
                message += ' To fix the issue use the Windows Installer for setting up your python environment, ' \
                    'available from: https://dl.espressif.com/dl/esp-idf/'
            sys.exit(message)

        if p.stderr and p.stdout:  # it only to avoid None type in p.std
            try:
                pass
                # await asyncio.gather(
                #     self.read_and_write_stream(p.stderr, self.__stderr_file.path, sys.stderr),
                #     self.read_and_write_stream(p.stdout, self.__stdout_file.path, sys.stdout))
            except asyncio.CancelledError:
                # The process we are trying to read from was terminated. Print the
                # message here and let the asyncio to finish, because
                # Runner context in asyncio.run is closing the event loop and
                # if exception is raised(unhandled here) the transport is not closed before
                # the even loop is closed and we get RuntimeError: Event loop is closed
                # in the transport __del__ function because it's trying to use the closed
                # even loop.
                info(f'{self.tool_name} process terminated\n')
            except Exception as ex:
                error(f'Error reading output from {self.tool_name} process: {ex}')
                
        await p.wait()  # added for avoiding None returncode
        return p, self.__stderr_file, self.__stdout_file

    async def read_and_write_stream(self, input_stream: asyncio.StreamReader, output_filename: str,
                                    output_stream: TextIO) -> None:
        """read the output of the `input_stream` and then write it into `output_filename` and `output_stream`"""
        def delete_ansi_escape(text: str) -> str:
            ansi_escape = re.compile(r'\x1B(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~])')
            return ansi_escape.sub('', text)

        def print_progression(output: str) -> None:
            # Print a new line on top of the previous line
            print('\r' + fit_text_in_terminal(output.strip('\n\r')) + '\x1b[K', end='', file=output_stream)
            output_stream.flush()

        def is_progression(output: str) -> bool:
            # try to find possible progression by a pattern match
            if re.match(r'^\[\d+/\d+\]|.*\(\d+ \%\)$', output):
                return True
            return False

        async def read_stream() -> Optional[str]:
            try:
                output_b = await input_stream.readline()
                return output_b.decode(errors='ignore')
            except (asyncio.LimitOverrunError, asyncio.IncompleteReadError) as e:
                print(e, file=sys.stderr)
                return None
            except AttributeError:
                return None

        async def read_interactive_stream() -> Optional[str]:
            buffer = b''
            while True:
                output_b = await input_stream.read(1)
                if not output_b:
                    return None
                try:
                    return (buffer + output_b).decode()
                except UnicodeDecodeError:
                    buffer += output_b
                    if len(buffer) > 4:
                        # Multi-byte character contain up to 4 bytes and if buffer have more then 4 bytes
                        # and still can not decode it we can just ignore some bytes
                        return buffer.decode(errors='replace')

        # use ANSI color converter for Monitor on Windows
        # output_converter = get_ansi_converter(output_stream) if self.convert_output else output_stream
        output_converter = output_stream

        # used in interactive mode to print hints after matched line
        # hints = load_hints()
        last_line = ''
        is_progression_last_line = False
        is_progression_processing_enabled = self.force_progression and output_stream.isatty() and '-v' not in self.args

        try:
            # The command output from asyncio stream already contains OS specific line ending,
            # because it's read in as bytes and decoded to string. On Windows "output" already
            # contains CRLF. Use "newline=''" to prevent python to convert CRLF into CRCRLF.
            # Please see "newline" description at https://docs.python.org/3/library/functions.html#open
            with open(output_filename, 'w', encoding='utf8', newline='') as output_file:
                while True:
                    if self.interactive:
                        output = await read_interactive_stream()
                    else:
                        output = await read_stream()
                    if not output:
                        break

                    output_noescape = delete_ansi_escape(output)
                    # Always remove escape sequences when writing the build log.
                    output_file.write(output_noescape)
                    
                    if self.echo:
                        # If idf.py output is redirected and the output stream is not a TTY,
                        # strip the escape sequences as well.
                        # (There shouldn't be any, but just in case.)
                        if not output_stream.isatty():
                            output = output_noescape

                        if is_progression_processing_enabled and is_progression(output):
                            print_progression(output)
                            is_progression_last_line = True
                        else:
                            if is_progression_last_line:
                                output_converter.write(os.linesep)
                                is_progression_last_line = False
                            output_converter.write(output)
                            output_converter.flush()

                            # process hints for last line and print them right away
                            if self.interactive:
                                last_line += output
                                if last_line[-1] == '\n':
                                    # for hint in generate_hints_buffer(last_line, hints):
                                    #     yellow_print(hint)
                                    last_line = ''
        except (RuntimeError, EnvironmentError) as e:
            warn('The exception {} was raised and we can\'t capture all your {} and '
                        'hints on how to resolve errors can be not accurate.'.format(e, output_stream.name.strip('<>')))


# def run_tool(*args: Any, **kwargs: Any) -> None:
#     # Added in case someone uses run_tool externally in idf.py extensions
#     return Cmd(*args, **kwargs)()

def run_proc(args: list | str, tool_name: str=None, cwd: Optional[PathType]=None, env: Optional[Dict]=None, custom_error_handler: Optional[FunctionType]=None,
                base_dir: Optional[str]=None, hints: bool=False, force_progression: bool=False, interactive: bool=False, convert_output: bool=False
                ) -> Proc:
    cmd = Proc(args, tool_name, cwd, env, custom_error_handler, base_dir, hints, force_progression, interactive, convert_output)
    info(f"running synchronous proc: {cmd.args}")
    cmd()
    return cmd

def run_proc_async(args: list | str, tool_name: str=None, cwd: Optional[PathType]=None, env: Optional[Dict]=None, custom_error_handler: Optional[FunctionType]=None,
                base_dir: Optional[str]=None, hints: bool=False, force_progression: bool=False, interactive: bool=False, convert_output: bool=False
                ) -> Proc:
    cmd = Proc(args, tool_name, cwd, env, custom_error_handler, base_dir, hints, force_progression, interactive, convert_output)
    info(f"running asynchronous proc: {cmd.args}")
    return cmd.run_async()


# def run_target(target_name: str, args: 'PropertyDict', env: Optional[Dict]=None,
#                custom_error_handler: Optional[FunctionType]=None, force_progression: bool=False, interactive: bool=False) -> None:
#     """Run target in build directory."""
#     if env is None:
#         env = {}

#     generator_cmd = GENERATORS[args.generator]['command']

#     if args.verbose:
#         generator_cmd += [GENERATORS[args.generator]['verbose_flag']]

#     # By default, GNU Make and Ninja strip away color escape sequences when they see that their stdout is redirected.
#     # If idf.py's stdout is not redirected, the final output is a TTY, so we can tell Make/Ninja to disable stripping
#     # of color escape sequences. (Requires Ninja v1.9.0 or later.)
#     if sys.stdout.isatty():
#         if 'CLICOLOR_FORCE' not in env:
#             env['CLICOLOR_FORCE'] = '1'

#     RunTool(generator_cmd[0], generator_cmd + [target_name], args.base_dir, env, custom_error_handler, hints=not args.no_hints,
#             force_progression=force_progression, interactive=interactive)()

