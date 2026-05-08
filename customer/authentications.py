from rest_framework import status
from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError
from .models import BlacklistedAccessToken
from rest_framework.permissions import AllowAny
from rest_framework_simplejwt.authentication import JWTAuthentication



# class CustomJWTAuthentication(JWTAuthentication):

#     def authenticate(self, request):
#         """
#         Custom JWT authentication that:
#         - Allows public APIs (with `AllowAny` permission) to proceed without a token.
#         - Returns a custom error message if the token is invalid or expired.
#         """
#         print("entered")
#         # Check if the view allows public access
#         if request.resolver_match is not None:
#             view = request.resolver_match.func.view_class
#             if hasattr(view, "permission_classes") and AllowAny in view.permission_classes:
#                 return None 
            
#         # Get Authorization header
#         header = self.get_header(request)
#         error_response = {"status":"failed","response_code":status.HTTP_500_INTERNAL_SERVER_ERROR,"message":"Sorry, Authentication credentials not provided"}

#         # If the token is missing in a private API, return a custom response
#         if header is None:
#             raise AuthenticationFailed(error_response)
#         raw_token = self.get_raw_token(header)

#         # If the token is not found, return a custom error
#         if raw_token is None:
#             raise AuthenticationFailed(error_response)
        
#         error_response = {"status":"failed","response_code":status.HTTP_500_INTERNAL_SERVER_ERROR,"message":"Sorry, Invalid authentication credentials provided"}
#         try:
#             validated_token = self.get_validated_token(raw_token)
#             # extracting unique value from token
#             jti = validated_token["jti"]
#         except (InvalidToken, TokenError):
#             raise AuthenticationFailed(error_response)
        
#         # checking if access token in blacklisted or not
#         if BlacklistedAccessToken.objects.filter(token_jti=jti):
#             error_response = {
#                 "status": "failed",
#                 "response_code": status.HTTP_401_UNAUTHORIZED,
#                 "message": "Sorry, this token has been blacklisted. Please log in again.",
#             }
#             raise AuthenticationFailed(error_response)
#         return self.get_user(validated_token), validated_token
    
class CustomJWTAuthentication(JWTAuthentication):

    def authenticate(self, request):
        """
        Custom JWT authentication that:
        - Allows public APIs (with `AllowAny` permission) to proceed without a token.
        - Returns a custom error message if the token is invalid or expired.
        """
        print("entered")
        # Check if the view allows public access  
        is_job_list_view = request.path in ['/customer/v1/job-list', '/customer/v1/job-list/', '/customer/v1/company-list', '/customer/v1/company-list/']
        if request.resolver_match is not None:
            view = request.resolver_match.func.view_class
            if hasattr(view, "permission_classes") and AllowAny in view.permission_classes and not is_job_list_view:
                return None 
            
        # Get Authorization header
        header = self.get_header(request)
        error_response = {"status":"failed","response_code": status.HTTP_401_UNAUTHORIZED,"message":"Sorry, Authentication credentials not provided"}

        """If the token is missing in a private API, return a custom response
            Allow unauthenticated access for JobListView if no header is provided
        """
        if header is None:
            # raise AuthenticationFailed(error_response)
            print("No Authorization header provided")
            if is_job_list_view:
                return None  # Proceed as unauthenticated for JobListView
            raise AuthenticationFailed(error_response)
        raw_token = self.get_raw_token(header)

        # If the token is not found, return a custom error
        if raw_token is None:
            raise AuthenticationFailed(error_response)
        
        error_response = {"status":"failed","response_code":status.HTTP_500_INTERNAL_SERVER_ERROR,"message":"Sorry, Invalid authentication credentials provided"}
        try:
            validated_token = self.get_validated_token(raw_token)
            # extracting unique value from token
            jti = validated_token["jti"]
        except (InvalidToken, TokenError):
            raise AuthenticationFailed(error_response)
        
        # checking if access token in blacklisted or not
        if BlacklistedAccessToken.objects.filter(token_jti=jti):
            error_response = {
                "status": "failed",
                "response_code": status.HTTP_401_UNAUTHORIZED,
                "message": "Sorry, this token has been blacklisted. Please log in again.",
            }
            raise AuthenticationFailed(error_response)
        return self.get_user(validated_token), validated_token
    
