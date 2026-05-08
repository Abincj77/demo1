from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework import  status,generics, parsers
from rest_framework.permissions import IsAuthenticated,AllowAny
from .serializers import *
from .common.functions import *
from drf_yasg.utils import swagger_auto_schema
from .models import *
from rest_framework_simplejwt.tokens import RefreshToken,AccessToken
import jwt
from rest_framework_simplejwt.token_blacklist.models import OutstandingToken ,BlacklistedToken
from django.conf import settings
from rest_framework.exceptions import ValidationError
# import datetime
from django_tenants.utils import tenant_context, get_tenant_model
from datetime import datetime, timedelta, timezone as py_timezone


from admin_operations.models import *
from django.contrib.auth.tokens import PasswordResetTokenGenerator
from django.core.mail import send_mail
from rest_framework.pagination import PageNumberPagination
from drf_yasg import openapi
from django.db.models import Max, Q, Exists, OuterRef, Value, BooleanField,Case, When, Count, Prefetch   
from django.utils.timezone import now
from .dependencies import create_log_db, send_email_otp, flatten_error_message,validate_mandatory_fields, validate_mandatory_fields_in_patch, choice_from_label, get_choices
from django.db import transaction
from rest_framework_simplejwt.views import TokenRefreshView
from django.shortcuts import get_object_or_404
from django.utils import timezone as dj_timezone
from django.utils.timesince import timesince
import time
from django.db import connection, reset_queries
from admin_operations.serializers import * 

import random
from urllib.parse import urlparse
import os
from .tasks import send_email_otp
from django.utils.crypto import get_random_string

from django.http import Http404


class Welcome(APIView):
    permission_classes = [IsAuthenticated]
    def get(self, request):
        return Response({"status":"success","response_code":status.HTTP_200_OK,"message":"welcome customer"})
    

class RegisterAPI(APIView):
    @swagger_auto_schema(request_body=RegisterSerializer)
       
    def post(self, request):
        try:
            data = request.data
            
            email_regex = r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$"
            if not re.match(email_regex, data['email']):
                raise Exception("Enter a valid email address")
            
            existing_user = CustomUser.objects.filter(
                Q(phone_number=data["phone_number"]) | Q(email=data.get("email"))
            ).first()

            # Handle verified user cases
            if existing_user and existing_user.is_verified:
                if existing_user.phone_number == data["phone_number"]:
                    return Response({"status": "failed","response_code": status.HTTP_400_BAD_REQUEST,"message": "Sorry, Phone number already exists"})
                if existing_user.email == data.get("email"):
                    return Response({"status": "failed","response_code": status.HTTP_400_BAD_REQUEST,"message": "Sorry, Email already exists"})

            # Pass instance only if user exists and is unverified
            serializer = RegisterSerializer(
                instance=existing_user if existing_user and not existing_user.is_verified else None,
                data=data
            )
            serializer.is_valid(raise_exception=True)
            # Save the user (calls create_or_update)
            serializer.save()

            # Return appropriate response
            if existing_user and not existing_user.is_verified:
                return Response({"status": "success","response_code": status.HTTP_200_OK,"message": "OTP resent successfully with updated details"})
            else:
                return Response(generate_response(success=True,message="User registered successfully. OTP sent.",response_code=201,),status=status.HTTP_201_CREATED,)
        except Exception as ex:
            message = str(ex)
            create_log_db(request.path, message)
            return Response({"status": "failed", "response_code": status.HTTP_500_INTERNAL_SERVER_ERROR, "error": message})

class LoginAPI(APIView):
    @swagger_auto_schema(request_body=LoginSerializer)
    def post(self, request):
        try:
            # Retrieve input data
            data = request.data  # Correctly access request data
            country_code = data.get("country_code")
            common = data.get("common")

            if country_code:
                if country_code != '91':
                    raise Exception('Only Indian number is allowed to login with phone number')
                user = CustomUser.objects.filter(country_code=country_code,phone_number=common,is_deleted=False,is_active=True).first()
            else:
                user = CustomUser.objects.filter(email=common,is_deleted=False,is_active=True).first()

            if not user:
                return Response(generate_response(success=False,message="No active user found.",response_code=404,),status=status.HTTP_404_NOT_FOUND,)

            # Generate OTP  
            otp = generate_otp()
            user.otp = otp
            user.save()

            # Send OTP via SMS
            if country_code:
                phone_number = user.country_code + user.phone_number
                send_sms_otp(phone_number, otp)
            else:
                send_email_otp(user.email, otp)
    
            # Success Response
            return Response(
                generate_response(
                    success=True,
                    message="OTP sent successfully ",
                    response_code=200
                ),
                status=status.HTTP_200_OK,
            )

        except Exception as ex:
            return Response(
                generate_response(
                    success=False,
                    message=str(ex),
                    response_code=500,
                ),
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )
        
class CustomTokenRefreshView(TokenRefreshView):
    """
    Override the default token refresh view to prevent blacklisted refresh tokens from being reused.
    """

    def post(self, request, *args, **kwargs):
        try:
            refresh_token = request.data.get("refresh")
            if refresh_token is None:
                return Response({"status":"failed","response_code":status.HTTP_400_BAD_REQUEST,"message":"Sorry, Refresh token is required"})
            # Check if the refresh token is blacklisted
            token = RefreshToken(refresh_token)
            if BlacklistedToken.objects.filter(token__jti=token["jti"]).exists():
                return Response({"status":"failed","response_code":status.HTTP_401_UNAUTHORIZED,"message":"Sorry, Refresh token is blacklisted. Please log in again"})
            access_token = super().post(request, *args, **kwargs)
            return Response({"status":"success","response_code":status.HTTP_200_OK,"access_token":access_token.data['access']})
        except Exception:
            return Response({"status":"failed","response_code":status.HTTP_500_INTERNAL_SERVER_ERROR,"message":"Invalid refresh token"})
        

class VerifyOTPView(APIView):
    @swagger_auto_schema(request_body=VerifyOTPSerializer)
    def post(self, request, *args, **kwargs):
        try:
            
            serializer = VerifyOTPSerializer(data=request.data)
            if serializer.is_valid():
                # Retrieve user instance
                user = serializer.validated_data['user']
                
                # Update user status to active and verified
                user.is_active = True
                # user.status = 'VERIFIED'
                user.is_verified = True
                user.otp = None  # Clear the OTP after successful verification
                user.save(update_fields=['is_active','is_verified','otp'])
                # Generate JWT tokens
                refresh = RefreshToken.for_user(user)
                access_token = refresh.access_token  # Access token object, not a string
                # Current time in UTC
                now = datetime.now(py_timezone.utc)
                
                
                # Calculate midnight UTC (12:00 AM of the next day)
                midnight_utc = (now + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)

                # Set the expiration time of the access token to midnight UTC
                access_token.set_exp(from_time=now, lifetime=midnight_utc - now)


                # Add access token to OutstandingToken
                access_token_decoded = jwt.decode(str(access_token), settings.SECRET_KEY, algorithms=["HS256"])

                # Add access token to OutstandingToken
                OutstandingToken.objects.get_or_create(jti=access_token_decoded.get("jti"),  # Extracted `jti`
                    user=user,token=str(access_token), created_at=datetime.now(py_timezone.utc),
                    expires_at=datetime.fromtimestamp(access_token_decoded.get("exp"), py_timezone.utc),)
                
                # Set token expiry from project settings
                access_token_expiry = datetime.fromtimestamp(access_token["exp"], py_timezone.utc)
                refresh_token_expiry = (
                    datetime.now(py_timezone.utc)
                    + settings.SIMPLE_JWT.get("REFRESH_TOKEN_LIFETIME", timedelta(days=30))
                )
                
                # User details to send back
                user_details = {
                    "is_staff": user.is_staff,
                    "is_superuser": user.is_superuser,
                    "user_role": user.role,
                    "refresh_token": str(refresh),
                    "access_token":  str(access_token),
                    "access_token_expiry": access_token_expiry.isoformat(),
                    "refresh_token_expiry": refresh_token_expiry.isoformat(),
                }

                if user.role == "candidate":
                    dope_status = user.profile.meta_data.get('dope_data', {}).get('status') if user.profile.meta_data else None
                    user_details.update({
                        "dope_status": dope_status,
                        "user_email": user.email,
                        "user_phone_number": user.phone_number,
                        "user_name": user.first_name,
                        "user_id": user.id,
                    })
                return Response(
                    generate_response(
                        success=True,
                        message="OTP verified successfully. User is now active.",
                        data={"country_code": user.country_code,
                        "phone_number": user.phone_number, "user_details": user_details},
                    ),
                    status=status.HTTP_200_OK
                )
            raw_error = serializer.errors
            clean_message = clean_drf_error(list(raw_error.values())[0][0])
            new_message= clean_message.replace('[','').replace(']','')                
            return Response({"status":"failed","response_code":status.HTTP_400_BAD_REQUEST, "error": new_message})
        
        except Exception as ex:
            return Response(
                generate_response(success=False, message=str(ex),data={},
                response_code=500),
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,)
        
class LogoutView(APIView):
    permission_classes = [IsAuthenticated] 

    @swagger_auto_schema(
    request_body=openapi.Schema(
        type=openapi.TYPE_OBJECT,
        required=['refresh_token'],
        properties={'refresh_token': openapi.Schema(type=openapi.TYPE_STRING)},
    )
)

    def post(self, request):
        try:
            """to get access token by slicing bearer"""
            auth_header = request.headers.get("Authorization", "")
            if not auth_header or not auth_header.startswith("Bearer "):
                return Response({"status":"failed","response_code":status.HTTP_400_BAD_REQUEST,"message":"Invalid authorization header"})
            access_token = request.headers.get("Authorization", "").split(" ")[1]
            refresh_token = request.data["refresh_token"]
            if not refresh_token:
                raise Exception("Sorry, Refresh token is required")
            token = RefreshToken(refresh_token)
            token.blacklist()

            access_token_obj = AccessToken(access_token)
            BlacklistedAccessToken.objects.create(token_jti=access_token_obj["jti"])

            return Response({"status":"success","response_code":status.HTTP_200_OK,"message":"User logout successfully"})
        except Exception as e:
            message = str(e)
            create_log_db(request.path,message)
            return Response({"status":"failed","response_code":status.HTTP_500_INTERNAL_SERVER_ERROR,"message":message})

        
class JobListView(generics.ListAPIView):
    queryset = Jobs.objects.filter(is_active=True,is_draft=False,job_status="active").order_by('-created_at').select_related('org_id').prefetch_related('skills_id','languages_id')
    serializer_class = JobListSerializer
    permission_classes = [AllowAny]

    def get(self,request,*args,**kwargs):
        return Response({"status":"failed","response_code":status.HTTP_400_BAD_REQUEST, "message":"sorry, get method not using here"})

    def post(self,request,*args,**kwargs):
        try:
            name = request.data.get('name')
            date_posted = request.data.get('date_posted')
            location = request.data.get('location')
            job_type = request.data.get('job_type')
            education_level = request.data.get('education_level')

            user = request.user
            # user = CustomUser.objects.filter(id='7').first()
            if user.is_authenticated:
                self.queryset = self.queryset.annotate(
                    is_saved=Exists(
                        SavedJob.objects.filter(user_id=user, job_id=OuterRef('pk'), is_active=True)
                    ),
                    is_applied=Exists(
                        AppliedJobs.objects.filter(user_id=user, job_id=OuterRef('pk'), is_active=True)
                    )
                )
            else:
                self.queryset = self.queryset.annotate(
                    is_saved=Value(False, output_field=BooleanField()),
                    is_applied=Value(False, output_field=BooleanField())
                )

            if name:
                self.queryset = self.queryset.filter(Q(name__icontains=name) | Q(skills_id__skills_name__icontains=name) | Q(org_id__name__icontains=name) | Q(tags_id__tag_name__icontains=name)).distinct() 
            if location:
                self.queryset = self.queryset.filter(Q(location__icontains=location) | Q(country__icontains=location) | Q(state__icontains=location))
            if job_type:
                self.queryset = self.queryset.filter(job_type__icontains=job_type)
            if date_posted:
                date_periods={'24hr':timedelta(days=1),'3days':timedelta(days=3),'week':timedelta(weeks=1),'month':timedelta(days=30)}
                threshold = now() - date_periods[date_posted]
                self.queryset = self.queryset.filter(created_at__gte=threshold)
            if education_level:
                self.queryset = self.queryset.filter(education_level=education_level)
            serializer = super().get(request, **kwargs)
            # serializer = self.get_serializer(self.queryset, many=True, context={'request': self.request})
            return Response({"status":"success","response_code":status.HTTP_200_OK, "data":serializer.data})
        except Exception as e:
            create_log_db(request.path,str(e))
            return Response({"status":"failed","response_code":status.HTTP_500_INTERNAL_SERVER_ERROR,"error":str(e)})


class SaveJobView(APIView):
    # permission_classes = [IsAuthenticated]
    @swagger_auto_schema(
    request_body=openapi.Schema(
        type=openapi.TYPE_OBJECT,
        required=['job_id'],
        properties={'job_id': openapi.Schema(type=openapi.TYPE_STRING)},
    )
)
    def post(self,request,*args, **kwargs):
        try:
            user = CustomUser.objects.filter(id='7').first
            job_id = request.data.get('job_id')
            job = Jobs.objects.filter(id=job_id, is_active=True,job_status='active').first()
            if not job:
                return Response({"status":"failed","response_code":status.HTTP_400_BAD_REQUEST, "message":"Sorry the job has been expired or closed by the employer"})
            saved_job = SavedJob.objects.filter(user_id=request.user, job_id=job).first()
            if saved_job:
                saved_job.is_active = not saved_job.is_active
                is_saved = saved_job.is_active
                saved_job.save()
            else:
                SavedJob.objects.create(user_id=request.user, job_id=job, is_active=True)
                is_saved = True
            return Response({"status":"success","response_code":status.HTTP_200_OK,"message":"Job saved successfully" if is_saved else "Job unsaved successfully", "is_saved":is_saved})
        except Exception as e:
            create_log_db(request.path,str(e))
            return Response({"status":"failed","response_code":status.HTTP_500_INTERNAL_SERVER_ERROR, "error":str(e)})

            


class PasswordResetRequestView(APIView):
    @swagger_auto_schema(
    request_body=openapi.Schema(
        type=openapi.TYPE_OBJECT,
        required=['email'],
        properties={'email': openapi.Schema(type=openapi.TYPE_STRING)},
    )
)
    def post(self, request, *args, **kwargs):
        try:
            email = request.data.get('email')
            if not email:
                return Response({"status":"failed","message":"Email is required","response_code":status.HTTP_400_BAD_REQUEST})
            user = CustomUser.objects.filter(email=email, is_active=True).first()

            if not user:
                return Response({"status":"failed","response_code":status.HTTP_404_NOT_FOUND,"message":"User not registered with this email"})
            
            token_generator = PasswordResetTokenGenerator()
            token = token_generator.make_token(user)
            PasswordResetToken.objects.filter(user=user).delete()
            PasswordResetToken.objects.create(user=user, token=token)
            reset_url = f'https://jobzitr.com/reset-password/{token}'
            data = {
                "reset_url": reset_url,
                "token": token
            }

            send_mail(subject="Password Reset tokens", message=f"Hello {user.first_name}. Here is your password reset link {reset_url}", from_email=settings.DEFAULT_FROM_EMAIL,recipient_list=[user.email],fail_silently=False)
            return Response({"status":"success","response_code":status.HTTP_200_OK,"message":"Password reset token sent to your email", "data":data})
        except Exception as e:
            create_log_db(request.path,str(e))
            return Response({"status":"failed","error":str(e),"response_code":status.HTTP_500_INTERNAL_SERVER_ERROR})
        
class PasswordResetConfirmView(APIView):
    @swagger_auto_schema(
    request_body=openapi.Schema(
        type=openapi.TYPE_OBJECT,
        required=['token','password','confirm_password'],
        properties={'token': openapi.Schema(type=openapi.TYPE_STRING),
                    'password':openapi.Schema(type=openapi.TYPE_STRING),
                    'confirm_password':openapi.Schema(type=openapi.TYPE_STRING)},
    )
    )
    def post(self, request, *args, **kwargs):
        try:
            token = request.data.get('token')
            password = request.data.get('password')
            confirm_password = request.data.get('confirm_password')

            reset_token = PasswordResetToken.objects.get(token=token)
            user = reset_token.user
            if password != confirm_password:
                return Response({"status":"failed","response_code":status.HTTP_400_BAD_REQUEST,"message":"Password does not match"})
            
            user.set_password(password)
            user.password_changed_at = dj_timezone.now()
            user.save(update_fields=['password', 'password_changed_at'])
            reset_token.delete()
            return Response({"status":"success","response_code":status.HTTP_200_OK,"message":"Password reset successfully"})
        except PasswordResetToken.DoesNotExist:
            return Response({"status": "failed","response_code": status.HTTP_400_BAD_REQUEST,"message": "Invalid token"})
        except Exception as e:
            create_log_db(request.path,str(e))
            return Response({"status":"failed","error":str(e),"response_code":status.HTTP_500_INTERNAL_SERVER_ERROR})
        
class SaveJobListView(generics.ListAPIView):
    queryset = SavedJob.objects.filter(is_active=True).order_by('-id')
    serializer_class = SavedJobSerializer
    # permission_classes = [IsAuthenticated]

    def get(self, request, *args, **kwargs):
        try:
            user = CustomUser.objects.filter(id="7").first()
            self.queryset = self.queryset.filter(user_id=user).select_related("job_id", "job_id__org_id") 
            response = super().get(request, **kwargs)
            return Response({"status":"success","response_code":status.HTTP_200_OK,"data":response.data})
        except Exception as e:
            create_log_db(request.path, str(e))
            return Response({"status":"failed","response_code":status.HTTP_500_INTERNAL_SERVER_ERROR,"error":str(e)})
             
# class ApplyJobView(APIView):
#     # permission_classes = [IsAuthenticated]
#     @swagger_auto_schema(
#     request_body=openapi.Schema(
#         type=openapi.TYPE_OBJECT,
#         required=['job_id'],
#         properties={'job_id': openapi.Schema(type=openapi.TYPE_STRING)},
#     )
# )

#     def post(self,request,*args,**kwargs):
#         timings = {}  # Dict to store timings
#         start_total = time.perf_counter()
#         try:
#             job_id = request.data.get('job_id')

#             start_job = time.perf_counter()
#             job = Jobs.objects.filter(id=job_id, is_active=True,job_status='active').first()
            
#             timings['job_query'] = time.perf_counter() - start_job
            
#             if not job:
#                 return Response({"status":"failed","response_code":status.HTTP_400_BAD_REQUEST, "message":"Sorry the job has been expired or closed by the employer"})
            

#             # start_profile = time.perf_counter()
#             # user_profile = getattr(request.user, 'profile', None)
#             # timings['profile_access'] = time.perf_counter() - start_profile

#             user = CustomUser.objects.filter(id=9)
#             user_profile = getattr(user, 'profile', None)
            
#             if user_profile:
#                 start_completion = time.perf_counter()
#                 profile_percentage = user_profile.get_completion_percentage()
#                 timings['completion_percentage'] = time.perf_counter() - start_completion
#                 if profile_percentage < 80:
#                     return Response({"status":"error","response_code":status.HTTP_400_BAD_REQUEST,"error":"Sorry, you should complete 80% of your profile to apply for a job"})
                    
#             start_applied = time.perf_counter()
#             applied_job =  AppliedJobs.objects.filter(user_id=request.user,job_id=job).first()
#             timings['applied_query'] = time.perf_counter() - start_applied
#             if applied_job:
#                 if applied_job.is_active:
#                     return Response({"status":"failed","response_code":status.HTTP_400_BAD_REQUEST,"message":"Already applied to this job"})
#                 if not applied_job.is_active:
#                     start_update = time.perf_counter()
#                     applied_job.is_active = True
#                     applied_job.status = 'applied'
#                     applied_job.save(update_fields=['is_active', 'status','updated_at'])
#                     Notification.objects.create(
#                         recipient=job.org_id.user_id,
#                         sender=request.user,
#                         notification_type='job_application',
#                         job=job,
#                         message=f"Candidate {request.user.first_name} applied for your job: {job.name}"
#                     )
#                     timings['applied_update'] = time.perf_counter() - start_update
#                     return Response({"status":"success","response_code":status.HTTP_200_OK,"message":"Applied to this job successfully"})
#             else:
#                 start_create = time.perf_counter()    
#                 AppliedJobs.objects.create(user_id=request.user, job_id=job, status='applied')
#                 timings['applied_create'] = time.perf_counter() - start_create
#                 Notification.objects.create(
#                         recipient=job.org_id.user_id,
#                         sender=request.user,
#                         notification_type='job_application',
#                         job=job,    
#                         message=f"Candidate {request.user.first_name} applied for your job: {job.name}"
#                     )
#                 return Response({"status":"success","response_code":status.HTTP_200_OK,"message":"Applied to this job successfully"})
        
#         except Exception as e:
#             create_log_db(request.path,str(e))
#             return Response({"status":"failed","response_code":status.HTTP_400_BAD_REQUEST,"error":str(e)})
#         finally:
#             total_time = time.perf_counter() - start_total
#             timings['total'] = total_time
#             print(f"API Timings: {timings}")


class ApplyJobView(APIView):
    permission_classes = [IsAuthenticated]
    @swagger_auto_schema(
    request_body=openapi.Schema(
        type=openapi.TYPE_OBJECT,
        required=['job_id'],
        properties={'job_id': openapi.Schema(type=openapi.TYPE_STRING)},
    ))

    def post(self,request,*args,**kwargs):
        try:
            job_id = request.data.get('job_id')
            job = Jobs.objects.filter(id=job_id, is_active=True,job_status='active').first()

            if not job:
                return Response({"status":"failed","response_code":status.HTTP_400_BAD_REQUEST, "message":"Sorry the job has been expired or closed by the employer"})
            
            user = request.user
            
            user_profile = Profile.objects.select_related("user_id", "address_id").prefetch_related("skill_id",
                    "experience",
                    "education_qualification",
                    "academic_project"
                ).filter(user_id=user).first()
            
            
            if user_profile:
                profile_percentage = user_profile.get_completion_percentage()
                if profile_percentage < 80:
                    return Response({"status":"error","response_code":status.HTTP_400_BAD_REQUEST,"error":"Sorry, you should complete 80% of your profile to apply for a job"})
                    
            applied_job =  AppliedJobs.objects.filter(user_id=user,job_id=job).first()
            
            if applied_job:
                if applied_job.is_active:
                    return Response({"status":"failed","response_code":status.HTTP_400_BAD_REQUEST,"message":"Already applied to this job"})
                if not applied_job.is_active:
                    applied_job.is_active = True
                    applied_job.status = 'applied'
                    applied_job.applied_at = timezone.now()
                    applied_job.add_status_change(new_status="applied")
                    applied_job.save(update_fields=['is_active', 'status','updated_at','status_history','applied_at'])
                    Notification.objects.create(
                        recipient=job.org_id.user_id,
                        sender=user,
                        notification_type='job_application',
                        job=job,
                        message=f"Candidate {user.first_name} applied for your job: {job.name}"
                    )
                    
                    return Response({"status":"success","response_code":status.HTTP_200_OK,"message":"Applied to this job successfully"})
            else:    
                application = AppliedJobs.objects.create(user_id=user, job_id=job, status='applied')
                application.add_status_change(new_status="applied")
                application.applied_at = timezone.now()
                application.save(update_fields=['status_history','applied_at'])
                Notification.objects.create(
                        recipient=job.org_id.user_id,
                        sender=user,
                        notification_type='job_application',
                        job=job,    
                        message=f"Candidate {user.first_name} applied for your job: {job.name}"
                    )
                return Response({"status":"success","response_code":status.HTTP_200_OK,"message":"Applied to this job successfully"})
        
        except Exception as e:
            create_log_db(request.path,str(e))
            return Response({"status":"failed","response_code":status.HTTP_400_BAD_REQUEST,"error":str(e)})
        

# class AppliedJobsListView(generics.ListAPIView):
#     queryset = Jobs.objects.filter(is_active=True).order_by('-id')
#     serializer_class = AppliedJobListSerializer
#     permission_classes = [IsAuthenticated]

#     def get(self,request, *args, **kwargs):
#         try:
#             applied_job_instances = AppliedJobs.objects.filter(user_id=request.user,is_active=True).values_list('job_id',flat=True)
#             self.queryset = self.queryset.filter(id__in=applied_job_instances)
#             response = super().get(request,**kwargs)
#             return Response({"status":"success","response_code":status.HTTP_200_OK,"data":response.data})
#         except Exception as e:
#             message = str(e)
#             create_log_db(request.path,message)
#             return Response({"status":"failed","response_code":status.HTTP_400_BAD_REQUEST,"error":message})
        
class AppliedJobsListView(generics.ListAPIView):
    queryset = AppliedJobs.objects.filter(is_active=True).order_by('-applied_at')
    serializer_class = AppliedJobListSerializer  # Will be updated
    # permission_classes = [IsAuthenticated]
    def get(self, request, *args, **kwargs):
        try:
            self.queryset = self.queryset.filter(user_id=request.user).select_related("job_id", "job_id__org_id")
            response = super().get(request, **kwargs)
            return Response({"status":"success","response_code":status.HTTP_200_OK,"data":response.data})
        except Exception as e:
            message = str(e)
            create_log_db(request.path, message)
            return Response({"status":"failed","response_code":status.HTTP_400_BAD_REQUEST,"error":message})


# class LoginWithPassword(APIView):
#     @swagger_auto_schema(request_body=CustomLoginSerializer)

#     def post(self,request, *args, **kwargs):
#         try:
#             serializer = CustomLoginSerializer(data=request.data)
#             serializer.is_valid(raise_exception=True)
#             user = serializer.validated_data['user']
#             is_phone_login = serializer.validated_data['is_phone_login']
#             login_type = serializer.validated_data['login_type'].lower()
#             country_code = serializer.validated_data['country_code']

#             if not user.is_verified:
#                  return Response({"status":"failed","response_code":status.HTTP_400_BAD_REQUEST,"error":"User not verified yet"})
#             if login_type == 'otp':
#                 otp = generate_otp()
#                 user.otp = otp
#                 user.save(update_fields=['otp'])

#                 if is_phone_login:
#                     if country_code != '91':
#                         raise Exception('Mobile OTP is supported for only Indian numbers')
#                     send_sms_otp(user.phone_number,otp)
#                 else:
#                     send_email_otp(user.email,otp)
#                 return Response({"status":"success","response_code":status.HTTP_200_OK,"message":"OTP sent successfully"})
        
        
#             refresh = RefreshToken.for_user(user)
#             access_token = refresh.access_token

#             tokens = {
#                 'user_role':user.role,
#                 'refresh': str(refresh),
#                 'access': str(access_token)
#             }
#             return Response({"status":"sucess","response_code":status.HTTP_200_OK,"message":"User log in successfull","tokens":tokens})
#             # else:
               
#         except Exception as e:
#             new_message = flatten_error_message(e)
#             message = str(e)
#             create_log_db(request.path,message)
#             return Response({"status":"failed","response_code":status.HTTP_400_BAD_REQUEST,"error":new_message})

class LoginWithPassword(APIView):
    @swagger_auto_schema(request_body=CustomLoginSerializer)
    def post(self, request, *args, **kwargs):
        try:
            data = request.data
            mandatory_fields = ['phone_number','login_type']
            missing_field = validate_mandatory_fields(data,mandatory_fields)
            if missing_field:
                return Response({"status":"failed","response_code":status.HTTP_400_BAD_REQUEST,"error":f"Required field(s) :{missing_field}"})
            serializer = CustomLoginSerializer(data=data)
            serializer.is_valid(raise_exception=True)
            validated = serializer.validated_data

            user = validated["user"]
            login_type = validated["login_type"]
            is_phone_login = validated["is_phone_login"]
            country_code = validated["country_code"]
            
            if login_type == "otp":
                if is_phone_login and country_code != "91":
                    return Response({"status": "failed","response_code": status.HTTP_400_BAD_REQUEST,"error": "Mobile OTP is supported only for Indian numbers"})

                otp = generate_otp()
                CustomUser.objects.filter(pk=user.pk).update(otp=otp)

                if is_phone_login:
                    send_sms_otp(user.phone_number, otp)
                else:
                    
                    send_email_otp(user.email, otp)
                    


                return Response({"status": "success","response_code": status.HTTP_200_OK,"message": "OTP sent successfully"})

            refresh = RefreshToken.for_user(user)
            tokens = {
                "user_role": user.role,
                "refresh": str(refresh),
                "access": str(refresh.access_token),
            }
            
            if user.role == "candidate":
                dope_status = user.profile.meta_data.get('dope_data', {}).get('status') if user.profile.meta_data else None
                tokens.update({
                    "dope_status": dope_status,
                    "user_email": user.email,
                    "user_phone_number": user.phone_number,
                    "user_name": user.first_name,
                    "user_id": user.id,
                })

            return Response({"status": "success","response_code": status.HTTP_200_OK,"message": "User login successful","tokens": tokens})

        # except serializers.ValidationError as e:
        #     return Response({
        #         "status": "failed",
        #         "response_code": status.HTTP_400_BAD_REQUEST,
        #         "error": e.detail if isinstance(e.detail, dict) else str(e.detail)
        #     })

        except Exception as e:
            create_log_db(request.path, str(e))
            return Response({"status": "failed","response_code": status.HTTP_400_BAD_REQUEST,"error": str(e)})
        
class ResendOTPView(APIView):
    @swagger_auto_schema(request_body=ResendOTPSerializer)
    def post(self, request):
        try:
            data = request.data
            phone_number = data.get('phone_number',None)
            email = data.get('email',None)

            if phone_number:
                user = CustomUser.objects.filter(phone_number=phone_number).first()
            if email:
                user = CustomUser.objects.filter(email=email).first()
            if not user:
                return Response({"status":"failed","response_code":status.HTTP_400_BAD_REQUEST,"error":"User is not registered yet"})

            if user.is_verified:
                return Response({"status":"success","response_code":status.HTTP_200_OK,"message":"User is already verified. No need to resend OTP"})
            else:
                otp = generate_otp()
                # user.otp = otp
                # user.save()
                CustomUser.objects.filter(pk=user.pk).update(otp=otp)
                if phone_number:
                    send_sms_otp(phone_number,otp)
                if email:
                    send_email_otp(email,otp)
                return Response({"status":"success","response_code":status.HTTP_200_OK,"message":"Resend OTP successfully sent"})
        except Exception as e:
            message = str(e)
            create_log_db(request.path,message)
            return Response({"status":"failed","response_code":status.HTTP_500_INTERNAL_SERVER_ERROR, "error":message})




class ChangePasswordView(APIView):
    permission_classes = [IsAuthenticated]
    @swagger_auto_schema(
    request_body=openapi.Schema(
        type=openapi.TYPE_OBJECT,
        properties={'current_password': openapi.Schema(type=openapi.TYPE_STRING),'new_password': openapi.Schema(type=openapi.TYPE_STRING),'confirm_password': openapi.Schema(type=openapi.TYPE_STRING)},
    )
)  
    def post(self, request):
        try:
            user = request.user
            data = request.data

            if user.check_password(data['current_password']):
                if data['new_password'] != data['confirm_password']:
                    return Response({"status":"failed","response_code":status.HTTP_400_BAD_REQUEST, "message":"Sorry, passwords does not match"})
                user.set_password(data['new_password'])
                user.password_changed_at = dj_timezone.now()
                user.save(update_fields=['password', 'password_changed_at'])

                return Response({"status":"success","response_code":status.HTTP_200_OK,"message":"Password changed successfully"})
            else:
                return Response({"status":"failed","response_code":status.HTTP_400_BAD_REQUEST,"message":"Sorry, incorrect current password"})
        except Exception as e:
            message = str(e)
            create_log_db(request.path,message)
            return Response({"status":"failed","response_code":status.HTTP_500_INTERNAL_SERVER_ERROR, "error":message})
        
class PersonalDetailCreateView(APIView):
    permission_classes = [IsAuthenticated]
    
    def get(self,request,*args,**kwargs):
        try:
            user = request.user
            profile = Profile.objects.filter(user_id=user).first()
    
            serializer = PersonalDetailSerializer({
                'first_name': user.first_name,
                'email': user.email,
                'phone_number': user.phone_number,
                'linkedin_url': profile.linkedin_url if profile else None,
                'portfolio_url': profile.portfolio_url if profile else None,
                'other_links': (profile.meta_data or {}).get('other_links', {}) if profile else {}
            })
            return Response({
                "status": "success",
                "response_code": status.HTTP_200_OK,
                "data": serializer.data
            })
        except Exception as e:
            message = str(e)
            create_log_db(request.path,message)
            return Response({"status":"failed","response_code":status.HTTP_500_INTERNAL_SERVER_ERROR, "error":message})

    
    @swagger_auto_schema(request_body=PersonalDetailSerializer)
    def post(self, request):
        try:
            data = request.data
            user = request.user
            mandatory_fields = ['first_name','email','phone_number']
            missing_field = validate_mandatory_fields_in_patch(data,mandatory_fields)
            if missing_field:
                if len(missing_field) == 1:
                    message = f"Please fill in the required field: {missing_field[0]}"
                else:
                    formatted = ", ".join(missing_field)
                    message = f"Please fill in all required fields: {formatted}"
                return Response({"status":"failed","response_code":status.HTTP_400_BAD_REQUEST,"message":message})
            
            
            serializer = PersonalDetailSerializer(data=request.data,context={'request': request})
            serializer.is_valid(raise_exception=True)
            serializer.save()
            return Response({"status":"success","response_code":status.HTTP_200_OK,"message":"Profile successfully saved"})
        except Exception as e:
            message = str(e)
            create_log_db(request.path,message)
            return Response({"status":"failed","response_code":status.HTTP_500_INTERNAL_SERVER_ERROR, "error":message})

        
class AddAndVerifyView(APIView):
    permission_classes = [IsAuthenticated]

    @swagger_auto_schema(
    request_body=openapi.Schema(
        type=openapi.TYPE_OBJECT,
        properties={'email': openapi.Schema(type=openapi.TYPE_STRING),'phone_number':openapi.Schema(type=openapi.TYPE_STRING)},
    )
    )

    def post(self,request,*args,**kwargs):
        try:
            data = request.data
            user = request.user

            new_email = data.get('email',None)
            new_phone = data.get('phone_number',None)

            if new_phone:
                if not new_phone.isdigit() or len(new_phone) != 10:
                    raise Exception("Enter a valid phone number")
            
            email_regex = r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$"
            if new_email and not re.match(email_regex, new_email):
                raise Exception("Enter a valid email address")
            

            email_changed = new_email and new_email != user.email
            phone_changed = new_phone and new_phone != user.phone_number

            if email_changed and CustomUser.objects.filter(email=new_email).exclude(id=user.id).exists():
                raise Exception('Email already exists')
            if phone_changed and CustomUser.objects.filter(phone_number=new_phone).exclude(id=user.id).exists():
                raise Exception('Phone number already exists')
            
            # If email or phone changed, send OTP
            if email_changed or phone_changed:
                otp = str(random.randint(100000, 999999))
                user.otp = otp
                user.save()

                if email_changed:
                    send_email_otp(new_email, otp)
                if phone_changed:
                    send_sms_otp(new_phone,otp)
                return Response({"status":"success","response_code":status.HTTP_200_OK,"message":"OTP has been sent successfully"})
            else:
                return Response({"status":"success","response_code":status.HTTP_200_OK,"message":"No change"})
        except Exception as e:
            message = str(e)
            create_log_db(request.path,message)
            return Response({"status":"failed","response_code":status.HTTP_500_INTERNAL_SERVER_ERROR,"error":message})


class ProfileVerificationView(APIView):
    permission_classes = [IsAuthenticated]
    @swagger_auto_schema(request_body=ProfileVerificationSerializer)

    def post(self, request):
        try:
            serializer = ProfileVerificationSerializer(data=request.data, context={'request': request})
            serializer.is_valid(raise_exception=True)
            serializer.save()
            return Response({"status": "success", "response_code":status.HTTP_200_OK, "message": "Verification successful."})
        except Exception as e:
            message = str(e)
            create_log_db(request.path,message)
            return Response({"status": "failed", "response_code": status.HTTP_500_INTERNAL_SERVER_ERROR,"error":message})
        

class LocationSaveView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self,request,*args,**kwargs):
        try:
            pin_choices = get_choices(UserAddress.TYPE)
            return Response({"status": "success", "response_code": status.HTTP_200_OK, "pin_choices":pin_choices})
        except Exception as e:
            message = str(e)
            create_log_db(request.path,message)
            return Response({"status":"failed","response_code":status.HTTP_500_INTERNAL_SERVER_ERROR, "error":message})

    @swagger_auto_schema(request_body=LocationSaveSerializer)
    def post(self, request, *args, **kwargs):
        try:
            data = request.data
            mandatory_fields = ['country','address_one','state','city','pin_type','pin']
            
            missing_field = validate_mandatory_fields_in_patch(data,mandatory_fields)
            if missing_field:
                if len(missing_field) == 1:
                    message = f"Please fill in the required field: {missing_field[0]}"
                else:
                    formatted = ", ".join(missing_field)
                    message = f"Please fill in all required fields: {formatted}" 
                return Response({"status":"failed","response_code":status.HTTP_400_BAD_REQUEST,"message":message})
            
            pin_type = choice_from_label(data.get("pin_type"), UserAddress.TYPE)
            pin = data.get("pin")
            if pin_type == "PIN" and (not pin or not pin.isdigit() or len(pin) != 6):
                return Response({"status": "failed","response_code": status.HTTP_400_BAD_REQUEST,"message": "Invalid Pincode"})

            if pin_type == "DPIN" and (not pin or len(pin) != 10):
                return Response({"status": "failed","response_code": status.HTTP_400_BAD_REQUEST,"message": "Invalid Digipin"})
            data['pin_type'] = pin_type
        
            serializer = LocationSaveSerializer(data=data,context={"request":request})
            serializer.is_valid(raise_exception=True)
            serializer.save()
            return Response({"status":"success","response_code":status.HTTP_200_OK,"message":"Location successfully added"})
        except Exception as e:
            message = str(e)
            create_log_db(request.path,message)
            return Response({"status":"failed","response_code":status.HTTP_500_INTERNAL_SERVER_ERROR, "error":message})
                
class MoreInformationSaveView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self,request,*args,**kwargs):
        try:
            gender_choices = get_choices(Profile.GENDER)
            return Response({"status": "success", "response_code": status.HTTP_200_OK, "gender_choices":gender_choices})
        except Exception as e:
            message = str(e)
            create_log_db(request.path,message)
            return Response({"status":"failed","response_code":status.HTTP_500_INTERNAL_SERVER_ERROR, "error":message})

    @swagger_auto_schema(request_body=MoreInformationSerializer)
    def post(self, request, *args, **kwargs):
        try:
            data = request.data
            mandatory_fields = ['date_of_birth','gender']
            missing_field = validate_mandatory_fields(data,mandatory_fields)
            if missing_field:
                if len(missing_field) == 1:
                    message = f"Please fill in the required field: {missing_field[0]}"
                else:
                    formatted = ", ".join(missing_field)
                    message = f"Please fill in all required fields: {formatted}"
                return Response({"status":"failed","response_code":status.HTTP_400_BAD_REQUEST,"message":message})
            
            gender = data['gender']
            if gender not in get_choices(Profile.GENDER):
                raise Exception(f"Invalid choice. Choices are {get_choices(Profile.GENDER)}")
            
            serializer = MoreInformationSerializer(data=data,context={"request":request})
            serializer.is_valid(raise_exception=True)
            serializer.save()
            return Response({"status":"success","response_code":status.HTTP_200_OK,"message":"More information has successfully saved"})
        except Exception as e:
            message = str(e)
            create_log_db(request.path,message)
            return Response({"status":"failed","response_code":status.HTTP_500_INTERNAL_SERVER_ERROR, "error":message})

class SkillsSaveView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self,request,*args,**kwargs):
        try:
            user = request.user
            # profile = user.profile
            profile = getattr(user, 'profile', None)
            # if not profile:
            if profile is None:
                return Response({"status":"failed","response_code":status.HTTP_404_NOT_FOUND,"message":"User has not created profile yet"})
            skills = profile.skill_id.all()
            serializer = SkillSerializer(skills, many=True)
            return Response({"status": "success", "response_code": status.HTTP_200_OK, "skills":serializer.data})
        except Exception as e:
            message = str(e)
            create_log_db(request.path,message)
            return Response({"status":"failed","response_code":status.HTTP_500_INTERNAL_SERVER_ERROR, "error":message})

    @swagger_auto_schema(request_body=SkillsSaveSerializer)

    def post(self, request, *args, **kwargs):
        try:
            serializer = SkillsSaveSerializer(data=request.data, context={"request":request})
            serializer.is_valid(raise_exception=True)
            serializer.save()
            return Response({"status":"success","response_code":status.HTTP_200_OK, "message":"Skills added successfully"})
        except Exception as e:
            message = str(e)
            create_log_db(request.path,message)
            return Response({"status":"failed","response_code":status.HTTP_500_INTERNAL_SERVER_ERROR, "message":message})

class ResumeUploadView(APIView):
    permission_classes = [IsAuthenticated]
    @swagger_auto_schema(request_body=ResumeUploadSerializer)

    def post(self,request,*args,**kwargs):
        try:
            serializer = ResumeUploadSerializer(data=request.data,context={"request":request})
            serializer.is_valid(raise_exception=True)
            serializer.save()
            return Response({"status":"success","response_code":status.HTTP_200_OK,"message": "Resume uploaded successfully"})
        except Exception as e:
            message = str(e)
            create_log_db(request.path,message)
            return Response({"status":"failed","response_code":status.HTTP_500_INTERNAL_SERVER_ERROR, "error":message})

class SummarySaveView(APIView):
    permission_classes = [IsAuthenticated]
    @swagger_auto_schema(request_body=SummarySaveSerializer)

    def post(self, request,*args, **kwargs):
        try:
            user = request.user
            profile = user.profile
            if not profile:
                return Response({"status":"success","response_code":status.HTTP_400_BAD_REQUEST,"message":"Enter profile details first"})
            
            mandatory_fields = ['about_me']
            missing_field = validate_mandatory_fields_in_patch(request.data,mandatory_fields)
            if missing_field:
                return Response({"status":"failed","response_code":status.HTTP_400_BAD_REQUEST,"message":f"Please fill in the required field: {missing_field[0]}" })
            
            serializer = SummarySaveSerializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            profile.about_me = serializer.validated_data.get('about_me',profile.about_me)
            profile.save()
            return Response({"status":"success","response_code":status.HTTP_200_OK,"message": "Summary saved successfully"})
        except Exception as e:
            message = str(e)
            create_log_db(request.path,message)
            return Response({"status":"failed","response_code":status.HTTP_500_INTERNAL_SERVER_ERROR, "error":message})

class CoverLetterSaveView(APIView):
    permission_classes = [IsAuthenticated]
    @swagger_auto_schema(request_body=CoverLetterSaveSerializer)
    def post(self, request,*args, **kwargs):
        try:
            serializer = CoverLetterSaveSerializer(data=request.data,context={"request":request})
            serializer.is_valid(raise_exception=True)
            serializer.save()
            return Response({"status":"success","response_code":status.HTTP_200_OK,"message": "Cover letter saved successfully"})
        except Exception as e:
            message = str(e)
            create_log_db(request.path,message)
            return Response({"status":"failed","response_code":status.HTTP_500_INTERNAL_SERVER_ERROR, "error":message})
        
class EducationSaveView(APIView):
    permission_classes = [IsAuthenticated]
    @swagger_auto_schema(request_body=EducationSaveSerializer)
    def post(self, request,*args, **kwargs):
        try:
            data = request.data
            mandatory_fields = ['qualification','institution','university','start_date','end_date']
            missing_field = validate_mandatory_fields_in_patch(data,mandatory_fields)
            if missing_field:
                if len(missing_field) == 1:
                    message = f"Please fill in the required field: {missing_field[0]}"
                else:
                    formatted = ", ".join(missing_field)
                    message = f"Please fill in all required fields: {formatted}"
                return Response({"status":"failed","response_code":status.HTTP_400_BAD_REQUEST,"message":message})
            
            # if 'qualification' in data:
            #     #convert choice into db choice and raise exception if the choices doesn't match
            #     data['qualification'] = choice_from_label(data['qualification'], EducationQualification.QUALIFICATION_CHOICES)
                
            serializer = EducationSaveSerializer(data=data,context={"request":request})
            serializer.is_valid(raise_exception=True)
            serializer.save()
            
            return Response({"status":"success","response_code":status.HTTP_200_OK,"message": "Education saved successfully"})
        except Exception as e:
            message = str(e)
            create_log_db(request.path,message)
            return Response({"status":"failed","response_code":status.HTTP_500_INTERNAL_SERVER_ERROR, "error":message})
        
        
class AcademicProjectsSaveView(APIView):
    permission_classes = [IsAuthenticated]
    @swagger_auto_schema(request_body=AcademicProjectSaveSerializer)

    def post(self,request,*args,**kwargs):
        try:
            # url validation
            if request.data.get('link'):
                parsed = urlparse(request.data['link'])
                if parsed.scheme not in ["http", "https"]:
                    raise Exception("URL must start with http:// or https://")
                if not parsed.netloc:
                    raise Exception("Please enter a valid URL (e.g., https://example.com)")
                if "." not in parsed.netloc:
                    raise Exception("Please enter a valid URL (e.g., https://example.com)")
                if not re.search(r"\.[a-zA-Z]{2,}$", parsed.netloc):
                    raise Exception("Please enter a valid URL (e.g., https://example.com)")    
            serializer = AcademicProjectSaveSerializer(data=request.data,context={"request":request})
            serializer.is_valid(raise_exception=True)
            serializer.save()
            return Response({"status":"success","response_code":status.HTTP_200_OK,"message": "Academic project saved successfully"})
        except Exception as e:
            message = str(e)
            create_log_db(request.path,message)
            return Response({"status":"failed","response_code":status.HTTP_500_INTERNAL_SERVER_ERROR, "error":message})
        

class AddWorkExperienceView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, *args, **kwargs):
        try:
            # Create a mutable copy of request.data
            data = request.data.copy()
            
            fields = ['job_title', 'company_name', 'address', 'employment_type', 'salary', 'start_date', 'end_date']
            missing_field = validate_mandatory_fields_in_patch(data, fields)
            if missing_field:
                if len(missing_field) == 1:
                    message = f"Please fill in the required field: {missing_field[0]}"
                else:
                    formatted = ", ".join(missing_field)
                    message = f"Please fill in all required fields: {formatted}"
                return Response({"status": "failed","response_code": status.HTTP_400_BAD_REQUEST,"message": message})
            if 'employment_type' in data:
                data['employment_type'] = choice_from_label(data['employment_type'], Experience.EMPLOYMENT_TYPE_COICES)

            serializer = AddWorkExperienceSerializer(data=data, context={"request": request})
            serializer.is_valid(raise_exception=True)
            serializer.save()
            return Response({"status": "success","response_code": status.HTTP_200_OK,"message": "Work experience saved successfully","experience_id": serializer.instance.id})
        except Exception as e:
            create_log_db(request.path, str(e))
            return Response({"status": "failed","response_code": status.HTTP_500_INTERNAL_SERVER_ERROR,"error": str(e)})

class AcademicProjectDeleteView(generics.DestroyAPIView):
    permission_classes = [IsAuthenticated]
    queryset = AcademicProjects.objects.all()

    def delete(self,request,*args,**kwargs):
        try:
            user = request.user
            self.queryset = self.queryset.filter(profile_id=user.profile)
            super().delete(request,*args,**kwargs)
            return Response({"status": "success","response_code": status.HTTP_200_OK,"message": "Academic project deleted successfully"})
        except Exception as e:
            create_log_db(request.path, str(e))
            return Response({"status": "failed","response_code": status.HTTP_500_INTERNAL_SERVER_ERROR,"error": str(e)}) 
        
class ExperienceFileUploadView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, *args, **kwargs):
        try:
            serializer = ExperienceFileUploadSerializer(data=request.data, context={"request": request})
            serializer.is_valid(raise_exception=True)
            validated_data = serializer.validated_data

            experience_id = validated_data['experience_id']
            files_data = validated_data.get('files', [])
            user = request.user

            profile = Profile.objects.filter(user_id=user, is_active=True).first()
            if not profile:
                return Response({"status": "failed","response_code": status.HTTP_400_BAD_REQUEST,"message": "User profile details are required"})

            experience_instance = Experience.objects.filter(profile_id=profile, id=experience_id).first()
            if not experience_instance:
                return Response({"status": "failed","response_code": status.HTTP_400_BAD_REQUEST,"message": "No experience instance found with this ID"})

            if not files_data:
                return Response({"status": "success","response_code": status.HTTP_200_OK,"message": "No files provided to process"})

            for f in files_data:
                file_id = f.get('id')
                remove = f.get('remove', False)
                file = f.get('file')

                if file_id:
                    file_instance = UploadFiles.objects.filter(uploaded_to='experience',id=file_id,uploaded_to_id=experience_instance.id).first()
                    if not file_instance:
                        continue  # skip invalid IDs

                    if remove:
                        if file_instance.file and os.path.exists(file_instance.file.path):
                            os.remove(file_instance.file.path)
                        file_instance.delete()
                        continue

                    if file:
                        if file_instance.file and os.path.exists(file_instance.file.path):
                            os.remove(file_instance.file.path)
                        file_instance.file = file
                        file_instance.save()

                else:
                    if file:  # only create if file is uploaded
                        UploadFiles.objects.create(uploaded_to='experience',file=file,uploaded_to_id=experience_instance.id)

            return Response({"status": "success","response_code": status.HTTP_200_OK,"message": "Files processed successfully"})

        except Exception as e:
            return Response({"status": "failed","response_code": status.HTTP_500_INTERNAL_SERVER_ERROR,"message": str(e)})




class DeleteWorkExperienceView(generics.DestroyAPIView):
    permission_classes = [IsAuthenticated]
    queryset = Experience.objects.filter(is_active=True)
    lookup_field = 'pk'

    def delete(self,request,*args,**kwargs):
        try:
            user = request.user
            user_profile = user.profile
            self.queryset = self.queryset.filter(id=kwargs['pk'],profile_id=user_profile)
            super().delete(request,*args,**kwargs)
            return Response({"status":"success","response_code":status.HTTP_200_OK,"message":"Experience deleted successfully"})
        except Exception as e:
            create_log_db(request.path, str(e))
            return Response({"status": "failed","response_code": status.HTTP_500_INTERNAL_SERVER_ERROR,"error": str(e)})
        
class DeleteEducationView(generics.DestroyAPIView):
    permission_classes = [IsAuthenticated]
    queryset = EducationQualification.objects.filter(is_active=True)
    lookup_field = 'pk'

    def delete(self,request,*args,**kwargs):
        try:
            user = request.user
            user_profile = user.profile
            self.queryset = self.queryset.filter(id=kwargs['pk'],profile_id=user_profile)
            super().delete(request,*args,**kwargs)
            return Response({"status":"success","response_code":status.HTTP_200_OK,"message":"Education deleted successfully"})
        except Exception as e:
            create_log_db(request.path, str(e))
            return Response({"status": "failed","response_code": status.HTTP_500_INTERNAL_SERVER_ERROR,"error": str(e)})


class UserProfileView(APIView):
    permission_classes = [IsAuthenticated]
    
    def get(self,request,*args,**kwargs):
        try:
            user = request.user
            profile = Profile.objects.select_related('user_id', 'address_id').filter(user_id=user).first()
            if profile:
                serializer = UserProfileViewSerializer(profile,context={'request':request})
                return Response({"status":"success","response_code":status.HTTP_200_OK,"data":serializer.data})
            else:
                # Profile not created yet — build default response from CustomUser
                data = {
                    "id": None,
                    "first_name": user.first_name,
                    "email": user.email,
                    "phone_number": user.phone_number,
                    "location": None,
                    "age": None,
                    "gender": None,
                    "about_me": None,
                    "resume": None,
                    "linkedin_url": None,
                    "portfolio_url": None,
                    "other_link": None
                }
                return Response({
                    "status": "success",
                    "response_code": status.HTTP_200_OK,
                    "data": data
                })
        except Exception as e:
            message = str(e)
            create_log_db(request.path,message)
            return Response({"status":"failed","response_code":status.HTTP_500_INTERNAL_SERVER_ERROR, "error":message})


        
class LookingForNewRoleView(APIView):
    permission_classes = [IsAuthenticated]
    @swagger_auto_schema(request_body=LookForNewRoleSerializer)

    def post(self,request):
        try:
            serializer = LookForNewRoleSerializer(data=request.data,context={"request":request})
            serializer.is_valid(raise_exception=True)
            serializer.save()
            return Response({"status":"success","response_code":status.HTTP_200_OK,"message": "Section saved successfully"})
        except Exception as e:
            message = str(e)
            create_log_db(request.path,message)
            return Response({"status":"failed","response_code":status.HTTP_500_INTERNAL_SERVER_ERROR, "error":message})
        
# class ResumeView(APIView):
#     permission_classes = [IsAuthenticated]

#     def get(self, request):
#         try:
#             user = request.user
#             profile = (
#                 Profile.objects
#                 .select_related('user_id', 'address_id')
#                 .prefetch_related(
#                     'education_qualification',
#                     'academic_project',
#                     'skill_id',
#                     'experience'
#                 )
#                 .filter(user_id=user)
#                 .first()
#             )
#             if profile:
#                 serializer = ResumeViewSerializer(profile,context={'request': request})
#                 return Response({"status":"success","response_code":status.HTTP_200_OK,"data":serializer.data})
#             else:
#                 data = {
#                      "first_name": user.first_name,
#                      "email": user.email,
#                      "phone_number": user.phone_number
#                 }
#                 return Response({"status":"success","response_code":status.HTTP_200_OK,"data":data, "message":"Complete profile for more details"})
#         except Exception as e:
#             message = str(e)
#             create_log_db(request.path, message)
#             return Response({"status":"failed","response_code":status.HTTP_500_INTERNAL_SERVER_ERROR, "error":message})

class ResumeView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        try:
            user = request.user
            profile = (
                Profile.objects
                .select_related('user_id', 'address_id')
                .prefetch_related(
                    'education_qualification',
                    'academic_project',
                    'skill_id',
                    'experience'
                )
                .filter(user_id=user)
                .first()
            )
            if profile:
                attach_uploads(profile)
                serializer = ResumeViewSerializer(profile,context={'request': request})
                return Response({"status":"success","response_code":status.HTTP_200_OK,"data":serializer.data})
            else:
                data = {
                     "first_name": user.first_name,
                     "email": user.email,
                     "phone_number": user.phone_number
                }
                return Response({"status":"success","response_code":status.HTTP_200_OK,"data":data, "message":"Complete profile for more details"})
        except Exception as e:
            message = str(e)
            create_log_db(request.path, message)
            return Response({"status":"failed","response_code":status.HTTP_500_INTERNAL_SERVER_ERROR, "error":message})
        


class CompanyListView(generics.ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = CompanyListSerializer

    # def get_queryset(self):
    #     queryset = Organization.objects.filter(
    #         is_active=True,
    #         user_id__is_verified=True
    #     ).annotate(
    #         active_job_count=Count(
    #             "organization_job",
    #             filter=Q(
    #                 organization_job__is_active=True,
    #                 organization_job__is_draft=False,
    #                 organization_job__job_status="active"
    #             ),
    #             distinct=True
    #         ),
    #         latest_job_id=Max("organization_job__id")
    #     ).filter(
    #         active_job_count__gt=0
    #     ).order_by("-active_job_count", "-latest_job_id")

    #     # Prefetch only active jobs to avoid N+1
    #     queryset = queryset.prefetch_related(
    #         Prefetch(
    #             "organization_job",
    #             queryset=Jobs.objects.filter(
    #                 is_active=True,
    #                 is_draft=False,
    #                 job_status="active"
    #             ).only("id", "name", "org_id")
    #         ),
    #         "address_id"
    #     )

    #     # Apply filters from query params
    #     name = self.request.query_params.get("name")
    #     location = self.request.query_params.get("location")

    #     if name:
    #         queryset = queryset.filter(
    #             Q(name__icontains=name)
    #             | Q(organization_job__skills_id__skills_name__icontains=name)
    #             | Q(organization_job__tags_id__tag_name__icontains=name)
    #             | Q(organization_job__name__icontains=name)
    #         ).distinct()

    #     if location:
    #         queryset = queryset.filter(
    #             Q(address_id__city__icontains=location)
    #             | Q(address_id__state__icontains=location)
    #             | Q(address_id__country__icontains=location)
    #         ).distinct()

    #     return queryset

    def get_queryset(self):
        # Annotate companies with number of active jobs and latest job ID
        queryset = Organization.objects.filter(
            is_active=True,
            user_id__is_verified=True
        ).annotate(
            active_job_count=Count(
                "organization_job",
                filter=Q(
                    organization_job__is_active=True,
                    organization_job__is_draft=False,
                    organization_job__job_status="active"
                ),
                distinct=True
            ),
            latest_job_id=Max(
                "organization_job__id",
                filter=Q(
                    organization_job__is_active=True,
                    organization_job__is_draft=False,
                    organization_job__job_status="active"
                )
            )
        ).order_by(
            "-active_job_count",  # highest number of active jobs first
            "-latest_job_id"      # recent job posted next
        ).prefetch_related(
            Prefetch(
                "organization_job",
                queryset=Jobs.objects.filter(
                    is_active=True,
                    is_draft=False,
                    job_status="active"
                ),
                to_attr="active_jobs"
            ),
            "address_id"
        )

        # Apply search filters
        name = self.request.query_params.get("name")
        location = self.request.query_params.get("location")

        if name:
            queryset = queryset.filter(
                Q(name__icontains=name)
                | Q(organization_job__skills_id__skills_name__icontains=name)
                | Q(organization_job__tags_id__tag_name__icontains=name)
                | Q(organization_job__name__icontains=name)
            ).distinct()

        if location:
            queryset = queryset.filter(
                Q(address_id__city__icontains=location)
                | Q(address_id__state__icontains=location)
                | Q(address_id__country__icontains=location)
            ).distinct()

        return queryset

    def get(self, request, *args, **kwargs):
        try:
            response = super().get(request, *args, **kwargs)
            return Response({"status": "success","response_code": status.HTTP_200_OK,"data": response.data})
        except Exception as e:
            message = str(e)
            create_log_db(request.path, message)
            return Response({"status": "failed","response_code": status.HTTP_500_INTERNAL_SERVER_ERROR,"error": message})
        
class JobDetailView(generics.RetrieveAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = JobDetailSerializer
    queryset = Jobs.objects.filter(is_active=True)

    def get(self,request,*args,**kwargs):
        try:
            response = super().get(request,*args,**kwargs)
            return Response({"status":"success","response_code":status.HTTP_200_OK,"data":response.data})
        except Exception as e:
            message = str(e)
            create_log_db(request.path, message)
            return Response({"status":"failed","response_code":status.HTTP_500_INTERNAL_SERVER_ERROR, "error":message})   

class PersonalizedJobsListView(generics.ListAPIView):  
    permission_classes = [IsAuthenticated]
    serializer_class = JobListSerializer
    queryset = Jobs.objects.filter(is_active=True,is_draft=False,job_status="active").order_by('-created_at')

    def get(self,request,*args,**kwargs):
        return Response({"status":"failed","response_code":status.HTTP_400_BAD_REQUEST, "message":"sorry, get method not using here..Try POST method"})

    def post(self,request,*args,**kwargs):
        try:
            # user = request.user
            user = CustomUser.objects.filter(id='7').first()
            profile = user.profile
            if not profile or not profile.skill_id.exists():
                return Response({"status":"failed","response_code":status.HTTP_404_NOT_FOUND,"error":"Update skills in your profile to get personalized jobs"})
            
            self.queryset = self.queryset.annotate(
                    is_saved=Exists(
                        SavedJob.objects.filter(user_id=user, job_id=OuterRef('pk'), is_active=True)
                    ),
                    is_applied=Exists(
                        AppliedJobs.objects.filter(user_id=user, job_id=OuterRef('pk'), is_active=True)
                    )
                )
            
            user_skills = profile.skill_id.all()
            self.queryset = self.queryset.filter(skills_id__in=user_skills).distinct()

            name = request.data.get('name')
            date_posted = request.data.get('date_posted')
            location = request.data.get('location')
            job_type = request.data.get('job_type')
            education_level = request.data.get('education_level')

            if name:
                self.queryset = self.queryset.filter(Q(name__icontains=name) | Q(skills_id__skills_name__icontains=name)).distinct()
            if location:
                self.queryset = self.queryset.filter(Q(location__icontains=location) | Q(country__icontains=location) | Q(state__icontains=location))
            if job_type:
                self.queryset = self.queryset.filter(job_type__icontains=job_type)
            if education_level:
                self.queryset = self.queryset.filter(education_level=education_level)
            if date_posted:
                date_periods={'24hr':timedelta(days=1),'3days':timedelta(days=3),'week':timedelta(weeks=1),'month':timedelta(days=30)}
                threshold = now() - date_periods[date_posted]
                self.queryset = self.queryset.filter(created_at__gte=threshold)

            response = super().get(request,*args,**kwargs)
            return Response({"status":"success","response_code":status.HTTP_200_OK,"data":response.data})
        except Exception as e:
            message = str(e)
            create_log_db(request.path, message)
            return Response({"status":"failed","response_code":status.HTTP_500_INTERNAL_SERVER_ERROR, "error":message})
        
class SimilarJobListView(generics.ListAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = JobListSerializer
    queryset = Jobs.objects.filter(is_active=True,is_draft=False,job_status="active").order_by('-created_at')

    def get(self,request,*args,**kwargs):
        return Response({"status":"failed","response_code":status.HTTP_400_BAD_REQUEST, "message":"sorry, get method not using here..Try POST method"})
    
    def post(self,request,*args,**kwargs):
        try:
            job_id = request.data['job_id']
            job = Jobs.objects.filter(id=job_id).first()
            if not job:
                return Response({"status":"failed","response_code":status.HTTP_404_NOT_FOUND,"error":"No job found with this id"})
            user = request.user
            self.queryset = self.queryset.annotate(
                    is_saved=Exists(
                        SavedJob.objects.filter(user_id=user, job_id=OuterRef('pk'), is_active=True)
                    ),
                    is_applied=Exists(
                        AppliedJobs.objects.filter(user_id=user, job_id=OuterRef('pk'), is_active=True)
                    )
                )

            job_skills = job.skills_id.all()
            self.queryset = self.queryset.filter(skills_id__in=job_skills).exclude(id=job_id).distinct()

            name = request.data.get('name')
            date_posted = request.data.get('date_posted')
            location = request.data.get('location')
            job_type = request.data.get('job_type')

            if name:
                self.queryset = self.queryset.filter(Q(name__icontains=name) | Q(skills_id__skills_name__icontains=name)).distinct()
            if location:
                self.queryset = self.queryset.filter(Q(location__icontains=location) | Q(country__icontains=location) | Q(state__icontains=location))
            if job_type:
                self.queryset = self.queryset.filter(job_type__icontains=job_type)
            if date_posted:
                date_periods={'24hr':timedelta(days=1),'3days':timedelta(days=3),'week':timedelta(weeks=1),'month':timedelta(days=30)}
                threshold = now() - date_periods[date_posted]
                self.queryset = self.queryset.filter(created_at__gte=threshold)

            response = super().get(request,*args,**kwargs)
            return Response({"status":"success","response_code":status.HTTP_200_OK,"data":response.data})
        except Exception as e:
            message = str(e)
            create_log_db(request.path, message)
            return Response({"status":"failed","response_code":status.HTTP_500_INTERNAL_SERVER_ERROR, "error":message})
        
class CompanyProfileView(generics.RetrieveAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = CompanyProfileSerializer
    queryset = Organization.objects.filter(is_active=True)  

    def get(self,request,*args,**kwargs):
        try:
            response = super().get(request,*args,**kwargs)
            return Response({"status":"success","response_code":status.HTTP_200_OK,"data":response.data})
        except Exception as e:
            message = str(e)
            create_log_db(request.path, message)
            return Response({"status":"failed","response_code":status.HTTP_500_INTERNAL_SERVER_ERROR, "error":message})
        
class CompanyJobListView(generics.ListAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = JobListSerializer
    queryset = Jobs.objects.filter(is_active=True,is_draft=False,job_status="active").order_by('-id')

    def get(self,request,*args,**kwargs):
        # user = CustomUser.objects.filter(id='7').first()
        try:
            # org_id = request.GET.get('org_id')
            org_id = request.query_params.get('org_id')
            if org_id:
                if not Organization.objects.filter(id=org_id).exists():
                    return Response({"status":"failed","response_code":status.HTTP_400_BAD_REQUEST,"error":"No Company found with this ID"})
                # self.queryset = self.queryset.select_related('org_id').prefetch_related('skills_id', 'categories_id').filter(org_id=org_id)
                self.queryset = self.queryset.select_related('org_id').prefetch_related('skills_id', 'categories_id', 'languages_id').filter(org_id=org_id)
                saved_qs = SavedJob.objects.filter(job_id=OuterRef('pk'), user_id=request.user.id)
                applied_qs = AppliedJobs.objects.filter(job_id=OuterRef('pk'), user_id=request.user.id)
                self.queryset = self.queryset.annotate(
                    is_saved=Exists(saved_qs),
                    is_applied=Exists(applied_qs)
                )
                response = super().get(request,*args,**kwargs)
                return Response({"status":"success","response_code":status.HTTP_200_OK,"data":response.data})
            else:
                return Response({"status":"failed","response_code":status.HTTP_400_BAD_REQUEST,"message":"Provide org_id in query parameter"})
        except Exception as e:
            message = str(e)
            create_log_db(request.path, message)
            return Response({"status":"failed","response_code":status.HTTP_500_INTERNAL_SERVER_ERROR, "error":message})
        
class CancelJobApplicationView(generics.GenericAPIView):
    permission_classes = [IsAuthenticated]
    @swagger_auto_schema(
    request_body=openapi.Schema(
        type=openapi.TYPE_OBJECT,
        required=['job_id'],
        properties={'job_id': openapi.Schema(type=openapi.TYPE_STRING)},
    )
)

    def post(self,request,*args,**kwargs):
        try:
            job_id = request.data.get('job_id')
            if job_id:
                applied_job = AppliedJobs.objects.filter(job_id=job_id,user_id=request.user,is_active=True).first()
                if not applied_job:
                    return Response({"status":"failed","response_code":status.HTTP_400_BAD_REQUEST,"error":"Sorry you have not applied to this job yet"})
                applied_job.is_active = False
                applied_job.save(update_fields=['is_active'])
                return Response({"status":"success","response_code":status.HTTP_200_OK,"message":"Application cancelled successfully"})
            else:
                return Response({"status":"sucess","response_code":status.HTTP_400_BAD_REQUEST,"message":"Provide job_id in request body"})
        except Exception as e:
            message = str(e)
            create_log_db(request.path, message)
            return Response({"status":"failed","response_code":status.HTTP_500_INTERNAL_SERVER_ERROR, "error":message})
        
class JobApplicationSummaryView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self,request,id,*args,**kwargs):
        try:
            job = get_object_or_404(Jobs, id=id)
            # job = Jobs.objects.select_related('org_id').prefetch_related(
            #     'skills_id', 'languages_id'
            # ).get(id=id)
            # user = CustomUser.objects.filter(id=10).first()
            applied_job = AppliedJobs.objects.filter(user_id=request.user, job_id=job).first()
            if not applied_job:
                return Response({"status":"failed","response_code":status.HTTP_404_NOT_FOUND,"error": "No application found for this job."})
            
            serializer = JobApplicationSummarySerializer(job,context={"request":request,"applied_job": applied_job})
            return Response({"status":"success","response_code":status.HTTP_200_OK,"data":serializer.data})
        except Exception as e:
            message = str(e)
            create_log_db(request.path, message)
            return Response({"status":"failed","response_code":status.HTTP_500_INTERNAL_SERVER_ERROR, "error":message})
        
class UserProfileUploadView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self,request,*args,**kwargs):
        try:
            user = request.user
            profile_pic = request.data.get('profile_pic')
            user_type = request.data.get('user_type')
            
            if user_type == "candidate":
                user_profile = Profile.objects.filter(user_id=user).first()
                if not user_profile:
                    Profile.objects.create(user_id=user,profile_pic=profile_pic)
                else:
                    user_profile.profile_pic = profile_pic 
                    user_profile.save()

            elif user_type == "employer":
                org = Organization.objects.filter(user_id=user).first()
                if not org:
                    Organization.objects.create(user_id=user,profile_pic=profile_pic)
                else:
                    org.profile_pic = profile_pic
                    org.save()
            else:
                return Response({"status": "failed","response_code": status.HTTP_400_BAD_REQUEST,"message": "Invalid user_type"})

            return Response({"status":"success","response_code":status.HTTP_200_OK,"message":"profile pic uploaded successfully"})
        except Exception as e:
            message = str(e)
            create_log_db(request.path,message)
            return Response({"status":"failed","response_code":status.HTTP_500_INTERNAL_SERVER_ERROR,"error":message})
    
class PasswordChagedTimeView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self,request,*args,**kwargs):
        try:
            user = request.user
            serializer = UserSettingsDisplaySerializer(user)
            return Response({"status":"success","response_code":status.HTTP_200_OK,"data":serializer.data}) 
        except Exception as e:
            message = str(e)
            create_log_db(request.path,message)
            return Response({"status":"failed","response_code":status.HTTP_500_INTERNAL_SERVER_ERROR,"error":message})
        
class DeleteUserAccount(APIView):
    permission_classes = [IsAuthenticated]

    @swagger_auto_schema(
    request_body=openapi.Schema(
        type=openapi.TYPE_OBJECT,
        required=['refresh_token'],
        properties={'refresh_token': openapi.Schema(type=openapi.TYPE_STRING)},
    )
)

    def post(self,request):
        try:
            access_token = request.headers.get("Authorization", "").split(" ")[1]
            refresh_token = request.data["refresh_token"]
            if not refresh_token:
                raise Exception("Sorry, Refresh token is required")
            user = request.user

            deleted_email = f"deleted_{user.id}@deleted.com"
            deleted_phone = f"0000000{user.id}"

            # Profile.objects.filter(user_id=user).update(is_active=False,is_deleted=True)
            user.is_active = False
            user.is_deleted = True
            user.email = f"deleted_{user.id}@deleted.com" if user.email else None
            user.phone_number = f"0000000{user.id}"

            user.save(update_fields=['is_active','is_deleted','email','phone_number'])

            if user.role.lower() == 'candidate':
                Profile.objects.filter(user_id=user).update(is_active=False,is_deleted=True,email=deleted_email,phone_number=deleted_phone)
            elif user.role.lower() == 'employer':
                Organization.objects.filter(user_id=user).update(is_active=False,is_deleted=True,email=deleted_email,phone_number=deleted_phone)
            
            token = RefreshToken(refresh_token)
            token.blacklist()
            access_token_obj = AccessToken(access_token)
            BlacklistedAccessToken.objects.create(token_jti=access_token_obj["jti"])

            return Response({"status":"success","response_code":status.HTTP_200_OK,"message":"User account deleted successflly"})
        except Exception as e:
            message = str(e)
            create_log_db(request.path,message)
            return Response({"status":"failed","response_code":status.HTTP_500_INTERNAL_SERVER_ERROR,"message":message})
        
class OpentoUpdateView(generics.UpdateAPIView):
    # queryset = Profile.objects.filter(is_active=True)
    serializer_class = OpenToUpdateSerializer
    permission_classes = [IsAuthenticated]
    lookup_field = None

    def get_object(self):
        return self.request.user.profile
    
    def update(self,request,*args,**kwargs):
        try:
            profile = self.get_object()
            serializer = self.get_serializer(profile, data=request.data, partial=True)
            serializer.is_valid(raise_exception=True)
            serializer.save()
            return Response({"status":"success","response_code":status.HTTP_200_OK,"message":"Preference updated Successfully"})
        except Exception as e:
            message = str(e)
            create_log_db(request.path, message)
            return Response({"status":"failed","response_code":status.HTTP_500_INTERNAL_SERVER_ERROR,"error":message})


class ResendOTPView(APIView):
    @swagger_auto_schema(request_body=CustomLoginSerializer)
    def post(self, request, *args, **kwargs):
        try:
            data = request.data.copy()
            data["login_type"] = "otp"  # Force OTP login

            if data.get("phone_number") is None or data.get("phone_number") == "":
                return Response({
                    "status": "failed",
                    "response_code": status.HTTP_400_BAD_REQUEST,
                    "error": "Enter a valid phone number"
                })
    
            serializer = CustomLoginSerializer(data=data)
            serializer.is_valid(raise_exception=True)
            validated = serializer.validated_data

            user = validated["user"]
            is_phone_login = validated["is_phone_login"]
            country_code = validated["country_code"]
            
            
            if is_phone_login and country_code != "91":
                return Response({
                    "status": "failed",
                    "response_code": status.HTTP_400_BAD_REQUEST,
                    "error": "Mobile OTP is supported only for Indian numbers"
                    })

            otp = generate_otp()
            CustomUser.objects.filter(pk=user.pk).update(otp=otp)

            if is_phone_login:
                send_sms_otp(user.phone_number, otp)
            else:     
                send_email_otp(user.email, otp)

            return Response({
                "status": "success",
                "response_code": status.HTTP_200_OK,
                "message": "OTP sent successfully"
                })

        except Exception as e:
            create_log_db(request.path, str(e))
            return Response({
                "status": "failed",
                "response_code": status.HTTP_400_BAD_REQUEST,
                "error": str(e)
                })
        

class FubiaAuthView(APIView):
    @swagger_auto_schema(request_body=FubiaAuthSerializer)
    def post(self, request):
        try:
            serializer = FubiaAuthSerializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            data = serializer.validated_data
            
            email = data.get('email')
            first_name = data.get('first_name')
            phone_number = data.get('phone_number')
            country_code = data.get('country_code')


            # Check if user exists
            user = CustomUser.objects.filter(email=email).first()
            if not user and phone_number:
                user = CustomUser.objects.filter(phone_number=phone_number,country_code=country_code).first()

            if user:
                # User exists, ensure they are active
                if not user.is_active:
                     user.is_active = True
                     user.first_name = first_name
                     user.save(update_fields=['is_active','first_name'])
            else:
                # Create new user
                user = CustomUser.objects.create_user(
                    email=email,
                    country_code=country_code,
                    phone_number=phone_number,
                    first_name=first_name,
                    role='employer',
                    password=get_random_string(6),
                    is_verified=True,
                    is_active=True
                )

            # Ensure Organization exists for the user (Crucial for JobCreateAPIView)
            if not Organization.objects.filter(user_id=user).exists():
                 Organization.objects.create(
                    user_id=user,
                    name=first_name,
                    email=email,
                    phone_number=phone_number,
                )

            # Generate tokens
            refresh = RefreshToken.for_user(user)
            tokens = {
                'user_id': user.id,
                'access_token': str(refresh.access_token),
                'refresh_token': str(refresh)
            }

            return Response({"status": "success","response_code": status.HTTP_200_OK,"message": "Fubia user authenticated successfully","data": tokens})

        except Exception as e:
            create_log_db(request.path, str(e))
            return Response({"status": "failed","response_code": status.HTTP_500_INTERNAL_SERVER_ERROR,"error": str(e)})

class DopeProfileUpdate(APIView):
    # permission_classes = [IsAuthenticated]
    def post(self,request):
        try:
            data = request.data
            if not data.get('phone_number'):
                return Response({"status": "failed","response_code": status.HTTP_400_BAD_REQUEST,"error": "Phone number is required"})  
            user = CustomUser.objects.filter(phone_number=data['phone_number']).first()
            if not user:
                return Response({"status": "failed","response_code": status.HTTP_404_NOT_FOUND,"error": "User not found"})
            profile = Profile.objects.filter(user_id=user).first()
            if not profile:
                return Response({"status": "failed","response_code": status.HTTP_404_NOT_FOUND,"error": "Profile not found"})

            meta_data = profile.meta_data if profile.meta_data else {}
            meta_data['dope_data'] = data.get('dope_data')
            profile.meta_data = meta_data
            profile.save(update_fields=['meta_data'])
            return Response({"status": "success","response_code": status.HTTP_200_OK,"message": "Profile updated successfully"})
        except Exception as e:
            create_log_db(request.path, str(e))
            return Response({"status": "failed","response_code": status.HTTP_500_INTERNAL_SERVER_ERROR,"error": str(e)})
        



#CRUD of BADGE AND STREAK

#Create Badge   
class BadgeCreateView(generics.CreateAPIView):
    queryset = Badge.objects.all()
    serializer_class = BadgeSerializer

    def create(self,request,*args,**kwargs):
        try:
            serializer = self.get_serializer(data=request.data)
            if not serializer.is_valid():
                return Response({
                    "status":"success",
                    "response_code":400,
                    "error":serializer.errors
                })
            serializer.save()
            return Response({
                "statsu":"success",
                "response_code":201,
                "message":"Badge created Successfully!",
                "data":serializer.data
            })
        except Exception as e:
            return Response({
                "status":"failed",
                "response_code":500,
                "error":str(e)
            })

#List Badges
class BadgeListView(generics.ListAPIView):
    queryset = Badge.objects.all().order_by('-id')
    serializer_class = BadgeSerializer

    def get(self,request,*args,**kwargs):
        try:
            serializer = super().get(request, *args,**kwargs)

            return Response({
                    "status":"success",
                    "response_code":200,
                    "message":"Badge list retrieved successfully",
                    "data":serializer.data
                })
            
        except Exception as e:
            return Response({
                "status":"failed",
                "response_code":500,
                "error":str(e)
            })



#Retrieve Badge
class BadgeDetailView(generics.RetrieveAPIView):
    queryset = Badge.objects.all()
    serializer_class = BadgeSerializer

    def get(self, request, pk, *args, **kwargs):
        try:
            badge = get_object_or_404(Badge,id=pk)
            serializer = self.get_serializer(badge)
            return Response({
                    "status":"success",
                    "response_code":200,
                    "message":"Badge list retrieved successfully",
                    "data":serializer.data
                })
        except Exception as e:
            return Response({
                "status":"failed",
                "response_code":500,
                "error":str(e)
            })
        

#Update Badge
class BadgeUpdateView(generics.UpdateAPIView):
    queryset = Badge.objects.all()
    serializer_class = BadgeSerializer
    lookup_field = "pk"

    def put(self,request,*args,**kwargs):
        try:
            partial = False
            instace = self.get_object()
            serializer = self.get_serializer(instace,data=request.data,partial=partial)
            serializer.is_valid(raise_exception=True)
            serializer.save()
            return Response({
                "status": True,
                "message": "Badge updated successfully",
                "response_code":200,
                "data": serializer.data
            })
        except Exception as e:
            return Response({
                "status":False,
                "message":"Something went wrong",
                "error": str(e),
                "response_code":400
            })
        

#delete Badge
class BadgeDeleteView(generics.DestroyAPIView):
    queryset = Badge.objects.all()
    serializer_class = BadgeSerializer
    lookup_field="pk"

    def delete(self, request, *args, **kwargs):
        try:
            badge = self.get_object()
            badge.delete()

            return Response({
                "status": "success",
                "response_code": 200,
                "message": "Badge deleted successfully"
            })
        except Http404:
            return Response({

                "status": "failed",
                "response_code": 404,
                "message": "Badge not found"           
            })
        except Exception as e:
            return Response({
                "status": "failed",
                "response_code": 500,
                "error": str(e)
            })



#Streak CRUD Create Streak-------------------------------------------------------------------------
class StreakCreateView(generics.CreateAPIView):
    # permission_classes = [IsEmployer]
    queryset = Streak.objects.all()
    serializer_class = StreakSerializer
    MANDATORY_FIELDS = ["name", "description", "criteria", "points", "choice"]


    def get(self,request,*args,**kwargs):
        choice = get_choices(Streak.CHOICES)
        data = {"choice":choice}
        return Response({"status": "success","response_code": status.HTTP_200_OK,"data": data})


    def create(self,request,*args,**kwargs):
        try:
            data = request.data
            streak_id = data.get("id")
            streak_type = data.get("choice")

            streak_type = choice_label(streak_type,Streak.CHOICES)
            if not streak_type:
                return Response({
                    "status": "failed",
                    "response_code": 400,
                    "message": "Invalid streak type"
                })
            
            data['choice']=streak_type
            missing_fields = validate_mandatory_fields(data, self.MANDATORY_FIELDS)

            if missing_fields:
                return Response({
                    "status": "failed",
                    "response_code": 400,
                    "message": f"Please enter: {', '.join(missing_fields)}"
                })
            
            if streak_id:
                instance = Streak.objects.filter(id=streak_id).first()
                if not instance:
                    return Response({
                        "status": "failed",
                        "response_code": 404,
                        "message": "Interview not found"
                    })
                serializer=StreakSerializer(instance,data=data,partial=True)
                serializer.is_valid(raise_exception=True)
                serializer.save()
                

            serializer = self.get_serializer(data=data)
            serializer.is_valid(raise_exception=True)
            serializer.save()
            return Response({
                "statsu":"success",
                "response_code":201,
                "message":"Badge created Successfully!"
            })
        except Exception as e:
            return Response({
                "status":"failed",
                "response_code":500,
                "error":str(e)
            })

    

#List Streaks
class StreakListView(generics.ListAPIView):
    queryset = Streak.objects.all()
    serializer_class = StreakSerializer

    def get(self,request,*args,**kwargs):
        try:
            serializer = super().get(request,*args,**kwargs)

            return Response({
                    "status":"success",
                    "response_code":200,
                    "message":"Badge list retrieved successfully",
                    "data":serializer.data
                })

        except Exception as e:
            return Response({
                "status":"failed",
                "response_code":500,
                "error":str(e)
            })



#Retrieve Streak
class StreakDetailView(generics.RetrieveAPIView):
    queryset = Streak.objects.all()
    serializer_class = StreakSerializer
    
    def get(self, request, pk, *args, **kwargs):
        try:
            streak = get_object_or_404(Streak,id=pk)
            serializer = self.get_serializer(streak)
            return Response({
                    "status":"success",
                    "response_code":200,
                    "message":"Badge list retrieved successfully",
                    "data":serializer.data
                })
        except Exception as e:
            return Response({
                "status":"failed",
                "response_code":500,
                "error":str(e)
            })




#Update Streak
class StreakUpdateView(generics.UpdateAPIView):
    queryset = Streak.objects.all()
    serializer_class = StreakSerializer
    lookup_field = "pk"

    def put(self,request,*args,**kwargs):
        try:
            partial = False
            instace = self.get_object()

            serializer = self.get_serializer(instace,data=request.data,partial=partial)
            serializer.is_valid(raise_exception=True)
            serializer.save()
            return Response({
                    "status": True,
                    "message": "Badge updated successfully",
                    "response_code":200,
                    "data": serializer.data
                })
        except Exception as e:
            return Response({
                "status":False,
                "message":"Something went wrong",
                "error": str(e),
                "response_code":400
            })
#Delete Streak
class DeleteStrealView(generics.DestroyAPIView):
    queryset = Streak.objects.all()
    serializer_class = StreakSerializer
    lookup_field = "pk"

    def delete(self, request, *args, **kwargs):
            try:
                badge = self.get_object()
                badge.delete()

                return Response({
                    "status": "success",
                    "response_code": 200,
                    "message": "Badge deleted successfully"
                })
            except Http404:
                return Response({

                    "status": "failed",
                    "response_code": 404,
                    "message": "Badge not found"           
                })
            except Exception as e:
                return Response({
                    "status": "failed",
                    "response_code": 500,
                    "error": str(e)
                })




class CandidateInterviewScheduleListView(generics.ListAPIView):
    # permission_classes = [IsAuthenticated]
    serializer_class = CandidateInterviewScheduleSerializer
    queryset = InterviewSchedule.objects.select_related("user","job").order_by("-created_at","-interview_date", "-interview_time")

    
    def get_queryset(self):
        users = CustomUser.objects.filter(id="7").first()
        """Override to filter interviews for the logged-in user"""
        return self.queryset.filter(user=users,job=self.kwargs['pk'])

    def post(self,request, *args, **kwargs):
        try:
            response = super().get(request,*args,**kwargs)
            return Response({
                    "status":"success",
                    "response_code":200,
                    "message":"success",
                    "data":response.data
            })
        
        except Exception as e:
            message = str(e) 
            create_log_db(request.path, message)
            return Response({
                "status": "failed",
                "response_code": status.HTTP_500_INTERNAL_SERVER_ERROR,
                "error": message
            })



class CandidateInterviewStatusUpdateview(APIView):
    permission_classes = [IsAuthenticated]

    CANDIDATE_STATUS_FLOW = {
    "pending": [
        "confirmed",
        "reschedule_requested",
        "interview_cancelled"
    ],
    "rescheduled": [
        "rescheduled_confirmed",
        "interview_cancelled"
        ],
    "request_cancelled": [
        "interview_cancelled",
        "confirmed"
        ],

    
    }

    def post(self,request,*args,**kwargs):
        try:
            data = request.data
            interview_id = kwargs['pk']
            serializer = InterviewStatusSeralizer(data=data)
            serializer.is_valid(raise_exception=True)
            
            interview_status = serializer.validated_data["interview_status"] #inital value like pending
            job_id = serializer.validated_data["job_id"]
            reschedule_reason = serializer.validated_data.get("reschedule_reason")
            # user_id = serializer.validated_data.get("user_id")

            if not interview_status:
                return Response({
                    "status": "failed",
                    "response_code": 400,
                    "message": "interview status is required"
                })
            
            interview = InterviewSchedule.objects.filter(id=interview_id).select_related("job","user").first() 
            if not interview:
                return Response({
                    "status": "failed",
                    "response_code": 400,
                     "message": "Interview not found"
                })
            
            
            if job_id and interview.job_id != job_id:
                return Response({
                    "status": "failed",
                    "response_code": 400,
                    "message": "job d does not match interview"
                })
            
            # if user_id and interview.user_id != user_id:
            if interview.user_id != request.user.id:
                return Response({
                    "status": "failed",
                    "response_code": 400,
                    "message": "user id does not match interview"
                })
            
            current_status = interview.interview_status #status of a particular user
            allowed_status = self.CANDIDATE_STATUS_FLOW.get(current_status,[]) 

            if interview_status not in allowed_status:
                 return Response({
                    "status": "failed",
                    "response_code": 400,
                    "message": (
                        f"Candidate cannot change status from "
                    )
                })
            interview.interview_status = interview_status
            if interview_status in ["reschedule_requested"]:
                interview.reschedule_reason = reschedule_reason
            interview.save()

            return Response({
                "status": "success",
                "response_code": 200,
                "message": f"Status updated successfully"
            })

        except Exception as e:
            message = str(e)
            create_log_db(request.path, message)
            return Response({
                "status": "failed",
                "response_code": status.HTTP_500_INTERNAL_SERVER_ERROR,
                "error": message
            })
