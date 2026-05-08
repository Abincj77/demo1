import string
import random
import logging
import requests
from django.contrib.auth import get_user_model
import re
import json
import environ, os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent    
env = environ.Env()
environ.Env.read_env(os.path.join(BASE_DIR, ".env"))


def generate_random_code(length=None):
    try:
        number = random.randint(10001, 99999)
        result = ''.join(random.choices(string.ascii_uppercase + string.digits, k=3)) + str(number)
        return result
    except Exception as ex:
        return None

def username_generator(length=None):
    try:
        User = get_user_model()  # Dynamically get the user model
        new_username = generate_random_code()
        while User.objects.filter(username=new_username).exists():
            new_username = generate_random_code(length=length)
        return new_username
    except Exception as ex:
        return None
    
def generate_otp(length=None):
    try:
        otp = random.choice(string.digits[1:]) 
        otp += ''.join(random.choices(string.digits, k=6-1)) 
        return otp
    except Exception as ex:
        return None
    

    
def send_sms_otp(to, otp):
    # Configuration (replace with your actual values)
    username = env('USERNAME_NEW')
    password = env('PASSWORD')
    sender = env('SENDER_ID')
    pe_id = env('PE_ID')
    template_id = env('TEMPLATE_ID')
    print(username)
    message_text = f"Welcome to Onzitr, Your OTP for mobile verification is {str(otp)} - Onzitr"
 
    payload = {
        "username": username,
        "password": password,
        "from": sender,
        "pe_id": pe_id,
        "template_id": template_id,
        "to": [to],                     # must be a list
        "text": message_text,
        "coding": "0"                   # 0 for English, 2 for Unicode
        # "flash": "1"                  # optional
    }
 
    url = "https://web.smsgw.in/smsapi/jsonapi.jsp"
    print(payload)
    try:
        headers = {"Content-Type": "application/json"}
        response = requests.post(url, data=json.dumps(payload), headers=headers)
 
        if response.status_code != 200:
            print(f"HTTP Error: {response.status_code}")\
            
            return False
 
        result = response.text
        # print("Response:", result)
 
        # If the provider includes "ackid" on success
        return "ackid" in result.lower()
 
    except Exception as e:
        print("Error while sending SMS:", e)
        return False

def send_sms_otp_v1(phone_number, otp):
    """
    Sends an OTP via SMS using Twilio.
    """
    try:
        # SMS_API_KEY='NDM1ODU1NGEzMTMwNTIzNzYzNzI2YzY4NDQ0ODc5Nzg='
        
        USERNAME = "gksinfotech"
        PASSWORD = "gksinfo951"
        SENDERID = "ONZITR"
        PEID = "1201171531990106633"
        TEMPLATEID = "1207171722337523146"
        SMS_SENDER='ONZITR'
        SMS_API_URL = 'https://web.smsgw.in/smsapi/jsonapi.jsp'

        # Prepare data for the API request
        data = {
            # 'apikey': SMS_API_KEY,
            'Username':USERNAME,
            'Password':PASSWORD,
            'SenderId':SENDERID,
            'PeId':PEID,
            'TemplateId':TEMPLATEID,
            'sender': SMS_SENDER,
            'message': f"Welcome to Onzitr, Your OTP for mobile verification is {otp} - Onzitr",
            'numbers': phone_number
        }
        # Send the request to Textlocal API
        response = requests.post(SMS_API_URL, data=data)
        
    except Exception as e:
        print(f"error {str(e)}")


def generate_response(success=True, response_code=200, message="",data={}):
    response = {
        "success": success,
        "response_code": response_code,
        "message": message,
        "data":data
    }
    return response


def clean_drf_error(error):
    """Brute-force clean any ErrorDetail artifacts"""
    error_str = str(error)
   
    return re.sub(r'ErrorDetail\(.*string=\'(.*?)\'.*\)', r'\1', error_str)

