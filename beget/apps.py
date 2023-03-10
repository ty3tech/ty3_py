import sys
from os import path
from beget.config import AppSettings
from begotten_pi.beget_py.beget.comm import ConsoleLogWriter, ILogWriter


class Application:
    current = None

    def __init__(self, settings_file:str = None):
        if Application.current is not None:
            raise RuntimeError('Attempted to initialize more than one app within the same process')
        else:
            Application.current = self

        self.settings: AppSettings = AppSettings()
        self.is_running: bool = False
        self._exit_code: int = None

        if settings_file is None and len(sys.argv) > 0:
            settings_file = f'{path.dirname(sys.argv[0])}/app_settings.json'
        
        if path.exists(settings_file):
            self.settings.load_json_file(settings_file)
            
        #TODO: log factory from settings
        self.log: ILogWriter = ConsoleLogWriter(self)

        self._awake()

    @property
    def name(self) -> str:
        return type(self).__name__

    @property
    def description(self) -> str:
        return '(no description)'

    def run(self):
        self._run()
    
    def start(self):
        if not self.is_running:
            self._start()
    
    def stop(self):
        if self.is_running:
            self._stop()

    def exit(self, exit_code = 0):
        self._exit_code = exit_code
        self._exit()
    
    def _awake(self):
        pass

    def _run(self):
        if not self.is_running:
            self.start()

    def _start(self):
        self.is_running = True

    def _stop(self):
        self.is_running = False

    def _exit(self):
        self.stop()
        self._dispose()
        print(f'Exiting process with exit_code {self._exit_code}')
        exit(self._exit_code)

    def _dispose(self):
        pass


@property      
def app() -> Application:
    return Application.current