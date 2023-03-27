import traceback
from beget.core.apps import app
from beget.core.core import AutoEnum, InterfaceError, print_ex
from beget.core.logging import INotificationService
# from etext import send_sms_via_email
# from etext.providers import PROVIDERS
# import pywhatkit
import boto3
from botocore import crt, awsrequest
import json

# PROVIDERS['Movistar'] = {
#     'sms': 'correo.movistar.net',
#     'mms_support': False
# }


# class SmsSender:
#     def __init__(self, settings = None):
#         self.settings = settings or app.settings

#     @property
#     def sms_provider(self): 
#         return self.settings['sms_provider']

#     @property
#     def smtp_username(self): 
#         return self.settings['smtp_username']

#     @property
#     def smtp_password(self): 
#         return self.settings['smtp_password']

#     @property
#     def smtp_server(self): 
#         return self.settings['smtp_server']

#     def send_sms(self, phone_number: str, message: str, subject: str):
#         send_sms_via_email(phone_number, message, self.sms_provider, (self.smtp_username, self.smtp_password), subject)


# class WhatsAppSender:
#     def send_message(self, phone_num: str, message: str):
#         pywhatkit.sendwhatmsg_instantly(phone_num, message, wait_time = 60, tab_close = True)

#     def send_group_message(self, group_id: str, message: str):
#         pywhatkit.sendwhatmsg_to_group_instantly(group_id, message, wait_time = 60, tab_close = True)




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