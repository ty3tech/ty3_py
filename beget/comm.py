import traceback
from beget.apps import app
from etext import send_sms_via_email
from etext.providers import PROVIDERS
# import pywhatkit
import boto3
from botocore import crt, awsrequest
import json

from begotten_pi.beget_py.beget.core import AutoEnum, InterfaceError, print_ex

PROVIDERS['Movistar'] = {
    'sms': 'correo.movistar.net',
    'mms_support': False
}


class SmsSender:
    def __init__(self, settings = None):
        self.settings = settings or app.settings

    @property
    def sms_provider(self): 
        return self.settings['sms_provider']

    @property
    def smtp_username(self): 
        return self.settings['smtp_username']

    @property
    def smtp_password(self): 
        return self.settings['smtp_password']

    @property
    def smtp_server(self): 
        return self.settings['smtp_server']

    def send_sms(self, phone_number: str, message: str, subject: str):
        send_sms_via_email(phone_number, message, self.sms_provider, (self.smtp_username, self.smtp_password), subject)


# class WhatsAppSender:
#     def send_message(self, phone_num: str, message: str):
#         pywhatkit.sendwhatmsg_instantly(phone_num, message, wait_time = 60, tab_close = True)

#     def send_group_message(self, group_id: str, message: str):
#         pywhatkit.sendwhatmsg_to_group_instantly(group_id, message, wait_time = 60, tab_close = True)

class INotificationService:
    def notify(self, payload: dict):
        raise NotImplementedError()
    
    
class LogSeverities(AutoEnum):
    DEBUG = ()
    INFO = ()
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
            if self.min_sev is None or sev >= self.min_sev:
                if source is not str:
                    source = (source or self.source or self).__class__
                
                if msg_or_ex is str:
                    self._write(source, sev, msg_or_ex, ex, *args, **kwargs)
                elif msg_or_ex is Exception:
                    self._write(source, sev, msg_or_ex.message, ex or msg_or_ex, *args, **kwargs)
                elif ex is Exception:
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


class LambdaFunction(INotificationService):
    def __init__(self, function_name: str):
        self._client = boto3.client('lambda')
        self._function_name = function_name

    def invoke(self, payload: dict):
        return self._client.invoke(FunctionName = self._function_name, Payload = json.dumps(payload))
    
    def notify(self, payload: dict):
        return self.invoke(payload)


class SigV4ASign:
    def __init__(self, boto3_session=boto3.Session()):
        self.session = boto3_session

    def get_headers(self, service, region, aws_request_config):
        sigV4A = crt.auth.CrtS3SigV4AsymAuth(self.session.get_credentials(), service, region)
        request = awsrequest.AWSRequest(**aws_request_config)
        sigV4A.add_auth(request)
        prepped = request.prepare()

        return prepped.headers

    def get_headers_basic(self, service, region, method, url):
        sigV4A = crt.auth.CrtS3SigV4AsymAuth(self.session.get_credentials(), service, region)
        request = awsrequest.AWSRequest(method=method, url=url)
        sigV4A.add_auth(request)
        prepped = request.prepare()

        return prepped.headers