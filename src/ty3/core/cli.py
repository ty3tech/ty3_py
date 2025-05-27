import sys
from argparse import _SubParsersAction, ArgumentError, ArgumentParser, BooleanOptionalAction, Namespace
import traceback
import inspect
from beget.core.apps import Application


class CliParser(ArgumentParser):
    def __init__(self, prog: str):
        super().__init__(prog = prog, exit_on_error = False)

    def convert_arg_line_to_args(self, arg_line: str) -> list[str]:
        return arg_line.split()

class CliArgs(Namespace):
    def __init__(self, **kwargs):
        super().__init__(kwargs = kwargs)

class CliCommandParameter:
    def __init__(self, *names, type: type = None, description: str = None, 
        choices: list = None, default = None, is_required: bool = None, nargs = None):
        self.names = names
        self.type = type
        self.description = description or '(no description)'
        self.choices = choices
        self.default = default
        self.is_required = is_required
        self.nargs = nargs
        
    @property
    def is_positional(self) -> bool:
        for name in self.names:
            if str.startswith(name, '-'):
                return False
        
        return True
    
    @property
    def is_flag(self) -> bool:
        return not self.is_positional

    def get_value(self, text):
        #TODO:
        return text


class CliCommandInvocation:
    def __init__(self, cmd = None, args: CliArgs = None):
        self.cmd: CliCommand = cmd
        self.args: CliArgs = args
    
    def invoke(self, app: Application):
        if self.cmd is not None:
            return self.cmd.invoke(app, cmd_invoke = self)
        else:
            return None

    def get_value(self, param: CliCommandParameter):
        #TODO:
        if len(self.args) >= param.index:
            return param.get_value(self.args[param.index])
        else:
            return None


class CliCommand:
    all = {}
    _parser: CliParser = None
    _subparser: _SubParsersAction = None
    _is_initialized: bool = False

    def _init_commands():
        if not CliCommand._is_initialized:
            CliCommand._is_initialized = True
            CliCommand._parser = CliParser(prog = Application.current.name)
            CliCommand._subparser = CliCommand._parser.add_subparsers(
                help = 'Sub-commands can be used to execute functions in a running CLI or service app')
    
    def parse(text: str, cmd_invoke: CliCommandInvocation = None) -> CliCommandInvocation:
        cmd_invoke = cmd_invoke or CliCommandInvocation()
        tokens = CliCommand._parser.convert_arg_line_to_args(text)

        if len(tokens) < 1:
            return None
        
        args = None

        try:
            args = CliCommand._parser.parse_args(tokens, CliArgs())
        except SystemExit as ex:
            # Help commands trigger a system exit, ignore it unless error code is non-zero
            if ex.code != 0:
                raise
            else:
                return None
        except ArgumentError as ex:
            print(ex.message)
            return None
        except BaseException as ex:
            print(f'Unhandled exception ({type(ex).__name__}): {ex.__cause__}')
            traceback.print_exc()
            return None

        cmd_invoke.kw = args.cmd

        if (cmd_invoke.kw in CliCommand.all):
            cmd_invoke.cmd = CliCommand.all[cmd_invoke.kw]

        cmd_invoke.args = args

        return cmd_invoke

    def __init__(self):
        pass

    @property
    def name(self) -> str:
        return type(self).__name__

    @property
    def description(self) -> str:
        return '(no description)'

    def invoke(self, app: Application, *, cmd_invoke: CliCommandInvocation = None, text: str = None):
        if cmd_invoke is not None:
            if cmd_invoke.cmd != self:
                return None
            else:
                self._invoke(app, cmd_invoke.args)
        elif text:
            cmd_invoke = CliCommand.parse(text)

            if cmd_invoke is not None and cmd_invoke.cmd == self:
                self._invoke(app, cmd_invoke.args)
            else:
                return None

    def _get_params(self) -> list[CliCommandParameter]:
        return []
    
    def _get_subcommands(self) -> list:
        subcommands = []
        
        for name, value in inspect.getmembers(self.__class__, inspect.isclass):
            if issubclass(value, CliCommand) and not value is CliCommand:
                subcommands.append(value())
                
        return subcommands

    def _invoke(self, app: Application, args: CliArgs):
        #raise NotImplementedError()
        pass
    
    def _create_parser(self, namespace: str, cmd_parser: CliParser):
        cmd_parser.set_defaults(cmd=namespace)
        
        for param in self._get_params():
            kwargs = {}
            
            if param.nargs is not None:
                kwargs['nargs'] = param.nargs
            elif param.is_required == False:
                kwargs['nargs'] = '?'
            
            if param.is_flag and param.is_required is not None:
                kwargs['required'] = param.is_required
            elif param.type is None or param.type == type(bool):
                kwargs['action'] = BooleanOptionalAction
                
            if param.default is not None:
                kwargs['default'] = param.default
            
            cmd_parser.add_argument(*param.names, 
                help = param.description,
                type = param.type,
                **kwargs)


def __register_command(cmd: CliCommand, namespace: str, subparser: _SubParsersAction):
    if namespace:
        namespace = f'{namespace} {cmd.name}'
    else:
        namespace = cmd.name
    
    if namespace in CliCommand.all:
        raise KeyError(f'Duplicate command detected: {namespace}')
    
    CliCommand.all[namespace] = cmd

    cmd_parser: CliParser = subparser.add_parser(cmd.name, help = cmd.description)
    
    cmd._create_parser(namespace, cmd_parser)
    
    subcmds = cmd._get_subcommands()
    
    if len(subcmds) > 0:
        subcmd_parser = cmd_parser.add_subparsers(title=namespace, description=f'Subcommands for {namespace}', help = f'Subcommands for {namespace}')
        
        for subcmd in subcmds:
            __register_command(subcmd, namespace, subcmd_parser)
        
def _register_command(cmd: CliCommand):
    __register_command(cmd, None, CliCommand._subparser)
    
def _register_cmd_module(module):
    if type(module) is str:
        module = sys.modules[module]

    for name, value in inspect.getmembers(module, inspect.isclass):
        if issubclass(value, CliCommand) and not value is CliCommand:
            _register_command(value())


class CliApp(Application):
    def __init__(self, settings_file: str = None):
        super().__init__(settings_file)
        self.is_running = False

    @property
    def _is_alive(self):
        return self.is_running

    @property
    def _prompt(self) -> str:
        return '>'

    def add_command(self, cmd: CliCommand):
        _register_command(cmd)
        
    def add_command_module(self, module):
        _register_cmd_module(module)

    def _register_commands(self):
        self.add_command_module(CliApp.__module__)

    def _process_command(self, cmd_invoke: CliCommandInvocation):
        cmd_invoke.invoke(self)

    def _awake(self):
        super()._awake()
        CliCommand._init_commands()
        self._register_commands()

    def _run(self):
        super()._run()

        self.is_running = True

        cmd_invoke = CliCommandInvocation()

        try:
            while self._is_alive():
                try:
                    text = input(self._prompt)

                    cmd_invoke = CliCommand.parse(text, cmd_invoke)

                    if cmd_invoke is not None:
                        self._process_command(cmd_invoke)
                except KeyboardInterrupt:
                    self.exit()
                except SystemExit as ex:
                    if ex.code != 0:
                        raise
                except BaseException as ex:
                    print(f'ERROR: {ex}')
                    traceback.print_exc()
        except KeyboardInterrupt:
            pass
        except Exception as ex:
            print(f'FATAL EXCEPTION: {ex}')
        except SystemExit as ex:
            self._exit_code = ex.code
            print(f'Program unexpectedly exited with non-zero exit code: {ex.code}')
        finally:
            if self._exit_code is None:
                self.exit(1)


class BotApp(CliApp):
    def __init__(self, settings_file: str = None):
        super().__init__(settings_file)


class CmdExit(CliCommand):
    def __init__(self):
        super().__init__()
        
    @property
    def name(self) -> str:
        return 'exit'
    
    @property
    def description(self) -> str:
        return 'Gracefully shutdown and exit the application.'
    
    def _get_params(self) -> list[CliCommandParameter]:
        return [
            CliCommandParameter('code', type=int, is_required=False, default=0, description='Exit code.')
        ]

    def _invoke(self, app: CliApp, args):
        app.exit(args.code or 0)
        