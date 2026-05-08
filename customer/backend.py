from django.contrib.auth.backends import ModelBackend
from django.contrib.auth import get_user_model


UserModel = get_user_model()

class PhoneNumberBackend(ModelBackend):
    def authenticate(self, request,username=None, phone_number=None, password=None, otp=None, **kwargs):
        if username and not phone_number:
            phone_number = username
        try:
            if not phone_number:
                return None
            user = UserModel.objects.filter(phone_number=phone_number,is_active=True).first()
            if not user:
                # user can login with both mail and phone number
                user = UserModel.objects.get(email=phone_number,is_active=True)
            if otp:
                if user.otp == int(otp):
                    user.otp = None
                    user.save()
                    return user
            else: 
                if user.check_password(password):
                    return user
        except UserModel.DoesNotExist:
            return None

from rest_framework.views import exception_handler
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError
from rest_framework.response import Response
from rest_framework import status
from rest_framework.exceptions import AuthenticationFailed, NotAuthenticated

def custom_exception_handler(exc, context):
    # First get DRF's default error response
    response = exception_handler(exc, context)

    # ✅ JWT or authentication-related error handling
    if isinstance(exc, (InvalidToken, TokenError)):
        return Response({
            "status": "failed",
            "message": "Invalid or expired token. Please log in again.",
            "response_code":status.HTTP_401_UNAUTHORIZED
        }, )

    elif isinstance(exc, NotAuthenticated):
        return Response({
            "status": "failed",
            "message": "Authentication credentials were not provided.",
            "response_code":status.HTTP_401_UNAUTHORIZED
        })

    elif isinstance(exc, AuthenticationFailed):
        return Response({
            "status": "failed",
            "message": "Invalid login credentials.",
            "response_code":status.HTTP_401_UNAUTHORIZED
        })

    # ❗ All other exceptions (validation, 404, custom errors, etc.)
    return response
