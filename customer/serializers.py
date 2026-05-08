from  rest_framework import serializers
from .models import *
from .common.functions import *
from admin_operations.models import *
from django.utils import timezone
# from django.utils import timezone as dj_timezone
from .dependencies import *
from django.utils.timesince import timesince
from datetime import date
from django.db import transaction
import os
from django.db.models import Q
import time
from urllib.parse import urlparse
import re




# class RegisterSerializer(serializers.ModelSerializer):
#     confirm = serializers.CharField(max_length=255)
#     industry_type = serializers.CharField(required=False)
#     company_size = serializers.CharField(required=False)
#     user_role = serializers.CharField(required=False)
#     location = serializers.CharField(required=False)
#     email = serializers.EmailField(required=False)
    
#     class Meta:
#         model = CustomUser
#         fields = ["phone_number","first_name", "country_code",'password','confirm','user_role','industry_type','company_size','location','email']

#     def create(self, validated_data):

#         otp = generate_otp(length=4)
#         phone_number = validated_data['country_code'] + validated_data['phone_number']

#         if validated_data['password'] != validated_data['confirm']:
#             raise Exception('Passwords do not match.')
        
#         if CustomUser.objects.filter(phone_number=validated_data['phone_number']).exists():
#             raise Exception("User with this phone number already exists")  
        
#         if CustomUser.objects.filter(email=validated_data['email']).exists():
#             raise Exception("User with this email already exists") 
        
#         user_role = validated_data.get('user_role',None)
        
#         user = CustomUser.objects.create_user(
#             phone_number=validated_data["phone_number"],
#             first_name = validated_data["first_name"],
#             country_code=validated_data["country_code"],
#             otp=otp,
#             password=validated_data['password'],
#             email=validated_data['email'],
#             role=user_role
#         )
#         if user_role.lower() == 'employer':
#             Organization.objects.create(
#                 user_id=user,name=validated_data["first_name"],industry_type=validated_data.get('industry_type',None),
#                 company_size=validated_data.get('company_size',None),location=validated_data.get('location',None),
#                 phone_number=validated_data['phone_number'],email=validated_data['email'])
            
#         if user_role.lower() == 'candidate':
#             Profile.objects.create(user_id=user,name=validated_data['first_name'])
            
#         send_sms_otp(phone_number, otp) 
#         # You can integrate your SMS gateway here to send the OTP to the user.
#         return user

class RegisterSerializer(serializers.ModelSerializer):
    confirm = serializers.CharField(max_length=255, write_only=True)
    industry_type = serializers.CharField(required=False)
    company_size = serializers.CharField(required=False)
    user_role = serializers.CharField(required=False)
    location = serializers.CharField(required=False)    
    email = serializers.EmailField(required=False)

    class Meta:
        model = CustomUser
        fields = ["phone_number", "first_name", "country_code", "password", "confirm", "user_role", "industry_type", "company_size", "location", "email"]

    def validate(self, data):
        if data['password'] != data['confirm']:
            raise Exception("Passwords do not match.")
        return data

    def validate_phone_number(self, value):
        if not value.isdigit() or len(value) != 10:
            raise Exception("Enter a valid phone number")
        return value
    
    # def validate_email(self, value):
    #     if value:
    #         email_regex = r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$"
    #         if not re.match(email_regex, value):
    #             raise Exception("Enter a valid email address")
    #     return value


    # @transaction.atomic
    # def create(self, validated_data):
    #     otp = generate_otp(length=4)
    #     phone_number = validated_data['phone_number']
         
    #     user_role = validated_data.get('user_role')
    #     user = CustomUser.objects.create_user(
    #         phone_number=validated_data["phone_number"],
    #         first_name=validated_data["first_name"],
    #         country_code=validated_data["country_code"],
    #         otp=otp,
    #         password=validated_data['password'],
    #         email=validated_data['email'],
    #         role=user_role
    #     )

    #     if user_role and user_role.lower() == 'employer':
    #         Organization.objects.create(
    #             user_id=user,
    #             name=validated_data["first_name"],
    #             industry_type=validated_data.get('industry_type'),
    #             company_size=validated_data.get('company_size'),
    #             location=validated_data.get('location'),
    #             phone_number=validated_data['phone_number'],
    #             email=validated_data['email']
    #         )
    #     elif user_role and user_role.lower() == 'candidate':
    #         Profile.objects.create(user_id=user, name=validated_data['first_name'])

    #     send_sms_otp(phone_number, otp) 
    #     return user
    def create(self, validated_data):
        # Delegate to create_or_update
        return self.create_or_update(validated_data)

    def update(self, instance, validated_data):
        # Delegate to create_or_update for updates
        return self.create_or_update(validated_data, instance=instance)

    # @transaction.atomic
    # def create_or_update(self, validated_data, instance=None):
    #     """
    #     Handles both fresh registration and updating unverified users.
    #     Updates related models (Organization or Profile) as needed.
    #     """
    #     otp = generate_otp(length=4)

    #     if instance:  # Update existing unverified user
    #         old_role = instance.role
    #         instance.first_name = validated_data.get("first_name", instance.first_name)
    #         instance.email = validated_data.get("email", instance.email)
    #         instance.role = validated_data.get("user_role", instance.role)
    #         instance.country_code = validated_data.get("country_code", instance.country_code)
    #         instance.phone_number = validated_data.get("phone_number", instance.phone_number)
    #         instance.otp = otp
    #         instance.set_password(validated_data["password"])
    #         instance.save()
    #         user = instance

    #         # If user role has changed, remove irrelevant data
    #         if old_role and old_role.lower() != user.role.lower():
    #             if old_role.lower() == "employer":
    #                 # Organization.objects.filter(user_id=user.id).delete()
    #                 Organization.objects.filter(user_id=user.id).update(is_active=False)
    #             elif old_role.lower() == "candidate":
    #                 # Profile.objects.filter(user_id=user.id).delete()
    #                 Profile.objects.filter(user_id=user.id).update(is_active=False)
    #     else:  # Fresh user
    #         user_role = validated_data.get("user_role")
    #         user = CustomUser.objects.create_user(
    #             phone_number=validated_data["phone_number"],
    #             first_name=validated_data["first_name"],
    #             country_code=validated_data["country_code"],
    #             otp=otp,
    #             password=validated_data["password"],
    #             email=validated_data.get("email"),
    #             role=user_role
    #         )

    #     # Create or update related models based on user role
    #     if user.role and user.role.lower() == "employer":
    #         Organization.objects.update_or_create(
    #             user_id=user,
    #             defaults={
    #                 "name": validated_data.get("first_name", user.first_name),
    #                 "industry_type": validated_data.get("industry_type"),
    #                 "company_size": validated_data.get("company_size"),
    #                 "location": validated_data.get("location"),
    #                 "phone_number": validated_data.get("phone_number"),
    #                 "email": validated_data.get("email"),
    #             }
    #         )
    #     elif user.role and user.role.lower() == "candidate":
    #         Profile.objects.update_or_create(
    #             user_id=user,
    #             defaults={"name": validated_data.get("first_name", user.first_name)}
    #         )

    #     try:
    #         send_sms_otp(user.phone_number, otp)
    #     except Exception as e:
    #         raise Exception(f"Failed to send OTP : {str(e)}")
    #     return user

    @transaction.atomic
    def create_or_update(self, validated_data, instance=None):
        """
        Handles both fresh registration and updating unverified users.
        Updates related models (Organization or Profile) as needed.
        """
        otp = generate_otp(length=4)
        if instance:  # Update existing unverified user
            old_role = instance.role
            instance.first_name = validated_data.get("first_name", instance.first_name)
            instance.email = validated_data.get("email", instance.email)
            instance.role = validated_data.get("user_role", instance.role)
            instance.country_code = validated_data.get("country_code", instance.country_code)
            instance.phone_number = validated_data.get("phone_number", instance.phone_number)
            instance.otp = otp
            instance.set_password(validated_data["password"])
            instance.save()
            user = instance

            # If user role has changed, remove irrelevant data
            if old_role and old_role.lower() != user.role.lower():
                if old_role.lower() == "employer":
                    # Organization.objects.filter(user_id=user.id).delete()
                    Organization.objects.filter(user_id=user.id).update(is_active=False)
                elif old_role.lower() == "candidate":
                    # Profile.objects.filter(user_id=user.id).delete()
                    Profile.objects.filter(user_id=user.id).update(is_active=False)
        else:  # Fresh user
            print("working ")
            user_role = validated_data.get("user_role")
            user = CustomUser.objects.create_user(
                phone_number=validated_data["phone_number"],
                first_name=validated_data["first_name"],
                country_code=validated_data["country_code"],
                otp=otp,
                password=validated_data["password"],
                email=validated_data.get("email"),
                role=user_role
            )

        # Create or update related models based on user role
        print("user",user.role)
        if user.role and user.role.lower() == "employer":
            Organization.objects.update_or_create(
                user_id=user,
                defaults={
                    "name": validated_data.get("first_name", user.first_name),
                    "industry_type": validated_data.get("industry_type"),
                    "company_size": validated_data.get("company_size"),
                    "location": validated_data.get("location"),
                    "phone_number": validated_data.get("phone_number"),
                    "email": validated_data.get("email"),
                }
            )
        elif user.role and user.role.lower() == "candidate":
            print("profile")
            Profile.objects.get_or_create(
                user_id=user,
                defaults={"name": validated_data.get("first_name", user.first_name)}
            )
          

        try:
            print("phone")
            phone = str(user.country_code) + str(user.phone_number)
            print(phone)
            send_sms_otp(phone, otp)
        except Exception as e:
            raise Exception(f"Failed to send OTP : {str(e)}")
        return user

    


# class RegisterSerializerTest(serializers.ModelSerializer):
#     confirm = serializers.CharField(max_length=255, write_only=True)
#     industry_type = serializers.CharField(required=False)
#     company_size = serializers.CharField(required=False)
#     user_role = serializers.CharField(required=False)
#     location = serializers.CharField(required=False)    
#     email = serializers.EmailField(required=False)

#     class Meta:
#         model = CustomUser
#         fields = ["phone_number", "first_name", "country_code", "password", "confirm", "user_role", "industry_type", "company_size", "location", "email"]

#     def validate(self, data):
#         if data['password'] != data['confirm']:
#             raise Exception("Passwords do not match.")
#         return data

#     def validate_phone_number(self, value):
#         if not value.isdigit() or len(value) != 10:
#             raise Exception("Enter a valid phone number")
#         return value
    
#     # def validate_email(self, value):
#     #     if value:
#     #         email_regex = r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$"
#     #         if not re.match(email_regex, value):
#     #             raise Exception("Enter a valid email address")
#     #     return value


#     # @transaction.atomic
#     # def create(self, validated_data):
#     #     otp = generate_otp(length=4)
#     #     phone_number = validated_data['phone_number']
         
#     #     user_role = validated_data.get('user_role')
#     #     user = CustomUser.objects.create_user(
#     #         phone_number=validated_data["phone_number"],
#     #         first_name=validated_data["first_name"],
#     #         country_code=validated_data["country_code"],
#     #         otp=otp,
#     #         password=validated_data['password'],
#     #         email=validated_data['email'],
#     #         role=user_role
#     #     )

#     #     if user_role and user_role.lower() == 'employer':
#     #         Organization.objects.create(
#     #             user_id=user,
#     #             name=validated_data["first_name"],
#     #             industry_type=validated_data.get('industry_type'),
#     #             company_size=validated_data.get('company_size'),
#     #             location=validated_data.get('location'),
#     #             phone_number=validated_data['phone_number'],
#     #             email=validated_data['email']
#     #         )
#     #     elif user_role and user_role.lower() == 'candidate':
#     #         Profile.objects.create(user_id=user, name=validated_data['first_name'])

#     #     send_sms_otp(phone_number, otp) 
#     #     return user
#     def create(self, validated_data):
#         # Delegate to create_or_update
#         return self.create_or_update(validated_data)

#     def update(self, instance, validated_data):
#         # Delegate to create_or_update for updates
#         return self.create_or_update(validated_data, instance=instance)

#     @transaction.atomic
#     def create_or_update(self, validated_data, instance=None):
#         """
#         Handles both fresh registration and updating unverified users.
#         Updates related models (Organization or Profile) as needed.
#         """
#         otp = generate_otp(length=4)
#         if instance:  # Update existing unverified user
#             old_role = instance.role
#             instance.first_name = validated_data.get("first_name", instance.first_name)
#             instance.email = validated_data.get("email", instance.email)
#             instance.role = validated_data.get("user_role", instance.role)
#             instance.country_code = validated_data.get("country_code", instance.country_code)
#             instance.phone_number = validated_data.get("phone_number", instance.phone_number)
#             instance.otp = otp
#             instance.set_password(validated_data["password"])
#             instance.save()
#             user = instance

#             # If user role has changed, remove irrelevant data
#             if old_role and old_role.lower() != user.role.lower():
#                 if old_role.lower() == "employer":
#                     # Organization.objects.filter(user_id=user.id).delete()
#                     Organization.objects.filter(user_id=user.id).update(is_active=False)
#                 elif old_role.lower() == "candidate":
#                     # Profile.objects.filter(user_id=user.id).delete()
#                     Profile.objects.filter(user_id=user.id).update(is_active=False)
#         else:  # Fresh user
#             print("working ")
#             user_role = validated_data.get("user_role")
#             user = CustomUser.objects.create_user(
#                 phone_number=validated_data["phone_number"],
#                 first_name=validated_data["first_name"],
#                 country_code=validated_data["country_code"],
#                 otp=otp,
#                 password=validated_data["password"],
#                 email=validated_data.get("email"),
#                 role=user_role
#             )

#         # Create or update related models based on user role
#         print("user",user.role)
#         if user.role and user.role.lower() == "employer":
#             Organization.objects.update_or_create(
#                 user_id=user,
#                 defaults={
#                     "name": validated_data.get("first_name", user.first_name),
#                     "industry_type": validated_data.get("industry_type"),
#                     "company_size": validated_data.get("company_size"),
#                     "location": validated_data.get("location"),
#                     "phone_number": validated_data.get("phone_number"),
#                     "email": validated_data.get("email"),
#                 }
#             )
#         elif user.role and user.role.lower() == "candidate":
#             print("profile")
#             Profile.objects.get_or_create(
#                 user_id=user,
#                 defaults={"name": validated_data.get("first_name", user.first_name)}
#             )
          

#         try:
#             print("phone")
#             phone = str(user.country_code) + str(user.phone_number)
#             print(phone)
#             send_sms_otp(phone, otp)
#         except Exception as e:
#             raise Exception(f"Failed to send OTP : {str(e)}")
#         return user


class LoginSerializer(serializers.Serializer):
    country_code = serializers.CharField(max_length=15,required=False)
    common = serializers.CharField(max_length=255)

    # def validate(self, data):
    #     # Validate if the user exists
    #     try:
    #         user = CustomUser.objects.get(
    #             country_code=data["country_code"], phone_number=data["phone_number"]
    #         )
    #     except CustomUser.DoesNotExist:
    #         raise serializers.ValidationError("User with provided details does not exist.")

    #     data["user"] = user
    #     return data
    

class VerifyOTPSerializer(serializers.Serializer):
    common = serializers.CharField(max_length=150)
    otp = serializers.IntegerField()
    country_code = serializers.IntegerField(required=False)

    def validate(self, data):
        try:
            common = data['common']
            country_code = data.get('country_code')
            otp = data['otp']
            
            if country_code is not None:
            # Get the user instance
                user = CustomUser.objects.filter(phone_number=common, is_deleted=False).first()
            else:
                user = CustomUser.objects.filter(email=common,is_deleted=False).first()
           
            if not user:
                raise serializers.ValidationError("You are not registered yet. User does not exist")
            if not user.otp:
                raise serializers.ValidationError("OTP not generated. Please request a new one.")
            # Validate OTP
            if user.otp != otp:
                raise serializers.ValidationError("Invalid OTP.")
            # Return user instance for further processing in the view
            data['user'] = user
            
            return data
        except Exception as ex:
            raise serializers.ValidationError(f"{str(ex)} Please try again")
        
class JobListSerializer(serializers.ModelSerializer):
    days_ago = serializers.SerializerMethodField()
    skills = serializers.SerializerMethodField()
    # is_saved = serializers.SerializerMethodField()
    # is_applied = serializers.SerializerMethodField()
    company_name = serializers.CharField(source='org_id.name', read_only=True)
    profile_pic = serializers.ImageField(source='org_id.profile_pic', read_only=True)
    industry_type = serializers.CharField(source='org_id.get_industry_type_display',read_only=True)
    languages = serializers.SerializerMethodField()
    job_type = serializers.CharField(source='get_job_type_display')
    education_level = serializers.CharField(source='get_education_level_display')
    work_mode = serializers.CharField(source='get_work_mode_display')
    # Now these are plain fields (values come from queryset annotations)
    is_saved = serializers.BooleanField(read_only=True)
    is_applied = serializers.BooleanField(read_only=True)

    class Meta:
        model = Jobs
        fields = ['id','name','description','profile_pic','job_type','location','min_salary','max_salary','meta_data','skills','days_ago','is_saved','is_applied','company_name','education_level','languages','industry_type','work_mode','country','state']

    def get_days_ago(self, obj):
        return time_ago(obj.created_at)
    
    def get_skills(self, obj):
        return [skill.skills_name for skill in obj.skills_id.all()]
    
    def get_languages(self,obj):
        return [language.language for language in obj.languages_id.all()]
    
    # def get_is_saved(self, obj):
    #     user = self.context['request'].user
    #     if user.is_authenticated:
    #         return SavedJob.objects.filter(user_id=user,job_id=obj,is_active=True).exists()
    #     return False  
    # def get_is_applied(self,obj):
    #     user = self.context['request'].user
    #     if user.is_authenticated:
    #         return AppliedJobs.objects.filter(user_id=user,job_id=obj,is_active=True).exists()
    #     return False
    
# class SavedJobSerializer(serializers.ModelSerializer):
#     time_ago = serializers.SerializerMethodField()
#     organization_name = serializers.SerializerMethodField()
#     company_pic = serializers.SerializerMethodField()

#     class Meta:
#         model = Jobs
#         fields = ['id','name', 'location', 'time_ago','organization_name','company_pic']

#     # def get_time_ago(self, obj):
#     #     # saved_job = self.context.get('saved_job')
#     #     saved_job = SavedJob.objects.filter(user_id=self.context['request'].user, job_id=obj).first()
#     #     return timesince(saved_job.updated_at) + " ago" if saved_job and saved_job.updated_at else None

#     def get_time_ago(self, obj):
#         # # Retrieve saved_jobs_dict from context
#         # saved_jobs_dict = self.context.get('saved_jobs_dict', {})
#         # # Look up the SavedJob instance for the current job
#         # saved_job = saved_jobs_dict.get(obj.id)
#         # return timesince(saved_job.updated_at) + " ago" if saved_job and saved_job.updated_at else None
#         return timesince(obj.updated_at) + " ago" if obj.updated_at else None
    
    
#     def get_organization_name(self, obj):
#         return obj.org_id.name if obj.org_id else None
    
#     def get_company_pic(self, obj):
#         request = self.context.get('request')
#         if obj.org_id and obj.org_id.profile_pic:
#             return request.build_absolute_uri(obj.org_id.profile_pic.url)
#         return None
    
class SavedJobSerializer(serializers.ModelSerializer):
    time_ago = serializers.SerializerMethodField()
    organization_name = serializers.SerializerMethodField()
    company_pic = serializers.SerializerMethodField()

    class Meta:
        model = SavedJob   
        fields = ['job_id', 'job_name', 'location', 'time_ago', 'organization_name', 'company_pic','job_status']

    # Custom field for job name
    job_name = serializers.CharField(source='job_id.name', read_only=True)
    location = serializers.CharField(source='job_id.location', read_only=True)
    job_status = serializers.CharField(source='job_id.job_status', read_only=True)

    def get_time_ago(self, obj):
        # Show how long ago this job was saved
        return timesince(obj.updated_at) + " ago" if obj.updated_at else None

    def get_organization_name(self, obj):
        return obj.job_id.org_id.name if obj.job_id and obj.job_id.org_id else None

    def get_company_pic(self, obj):
        request = self.context.get('request')
        if obj.job_id and obj.job_id.org_id and obj.job_id.org_id.profile_pic:
            return request.build_absolute_uri(obj.job_id.org_id.profile_pic.url)
        return None
        
        
    
# class AppliedJobListSerializer(serializers.ModelSerializer):
#     time_ago = serializers.SerializerMethodField()
#     application_status = serializers.SerializerMethodField()
#     organization_name = serializers.SerializerMethodField()
#     company_pic = serializers.SerializerMethodField()

#     class Meta:
#         model = Jobs
#         fields = ['id','name','location','time_ago','application_status','organization_name','job_status','company_pic']

#     def get_time_ago(self,obj):
#         applied_job  = AppliedJobs.objects.filter(user_id=self.context['request'].user, job_id=obj).first()
#         return timesince(applied_job.applied_at) + " ago" if applied_job and applied_job.applied_at else None
    
#     def get_application_status(self,obj):
#         applied_job = AppliedJobs.objects.filter(user_id=self.context['request'].user, job_id=obj).first()
#         return applied_job.status if applied_job else None
    
#     def get_organization_name(self, obj):
#         return obj.org_id.name if obj.org_id else None
    
#     def get_company_pic(self, obj):
#         request = self.context.get('request')
#         if obj.org_id and obj.org_id.profile_pic:
#             return request.build_absolute_uri(obj.org_id.profile_pic.url)
#         return None

class AppliedJobListSerializer(serializers.ModelSerializer):
    time_ago = serializers.SerializerMethodField()
    organization_name = serializers.SerializerMethodField()
    company_pic = serializers.SerializerMethodField()
    
    # Add fields from job_id
    job_name = serializers.CharField(source='job_id.name', read_only=True)
    location = serializers.CharField(source='job_id.location', read_only=True)
    job_status = serializers.CharField(source='job_id.job_status', read_only=True)

    class Meta:
        model = AppliedJobs
        fields = ['job_id', 'job_name', 'location', 'time_ago', 'status', 'organization_name', 'job_status', 'company_pic']
        
    def get_time_ago(self, obj):
        return timesince(obj.applied_at) + " ago" if obj.applied_at else None
    
    def get_organization_name(self, obj):
        return obj.job_id.org_id.name if obj.job_id and obj.job_id.org_id else None
    
    def get_company_pic(self, obj):
        request = self.context.get('request')
        if obj.job_id and obj.job_id.org_id and obj.job_id.org_id.profile_pic:
            return request.build_absolute_uri(obj.job_id.org_id.profile_pic.url)
        return None
    

# class CustomLoginSerializer(serializers.Serializer):
#     phone_number = serializers.CharField(max_length=155)
#     password = serializers.CharField(required=False,allow_blank=True)
#     country_code = serializers.CharField(required=False,allow_blank=True)
#     login_type = serializers.ChoiceField(choices=['otp','password'])

#     def validate(self, data):
#         phone_number = data.get('phone_number')
#         country_code = data.get('country_code')
#         login_type = data.get('login_type')
#         password = data.get('password')
#         is_phone_login = bool(country_code)

#         if is_phone_login:
#             # if country_code != '91':
#             #     raise Exception('Mobile OTP is supported for only Indian numbers')
#             user = CustomUser.objects.filter(phone_number=phone_number,country_code=country_code,is_deleted=False,is_active=True).first()
#         else:
#             user = CustomUser.objects.filter(email=phone_number, is_active=True).first()
#             if not user:
#                 raise Exception('Sorry, you have not added your email yet')
        
#         if not user:
#             raise Exception('Sorry, user does not exit')
#         if login_type.lower() == 'password':
#             if not user.check_password(password):
#                 raise Exception('Incorrect password')
#         data['user'] = user
#         data['is_phone_login'] = is_phone_login
#         data['country_code'] = country_code
#         return data

class CustomLoginSerializer(serializers.Serializer):
    phone_number = serializers.CharField(max_length=155)
    password = serializers.CharField(required=False, allow_blank=True)  
    country_code = serializers.CharField(required=False, allow_blank=True)
    login_type = serializers.ChoiceField(choices=['otp', 'password'])

    def validate(self, data):
        phone_number = data.get('phone_number')
        country_code = data.get('country_code')
        login_type = data.get('login_type').lower()
        password = data.get('password')
        is_phone_login = bool(country_code)

        # ✅ Single query with proper filtering
        filters = (
            Q(phone_number=phone_number, country_code=country_code, is_deleted=False, is_active=True)
            if is_phone_login
            else Q(email=phone_number, is_active=True)
        )
        user = CustomUser.objects.only("id", "email", "phone_number", "country_code", "role", "password", "is_verified").filter(filters).first()

        if not user:
            raise Exception("Sorry, user does not exist or is inactive")
        
        if not user.is_verified:
            raise Exception("Sorry, user not verified yet. Please try OTP verification.")

        if login_type == "password":
            if not password or not user.check_password(password):
                raise Exception("Incorrect password")


        data.update({
            "user": user,
            "is_phone_login": is_phone_login,
            "country_code": country_code,
            "login_type": login_type
        })
        return data


    
class PersonalDetailSerializer(serializers.Serializer):
    first_name = serializers.CharField(max_length=150, required=False, allow_blank=True)
    email = serializers.EmailField(required=False, allow_blank=True)
    phone_number = serializers.CharField(max_length=15, required=False, allow_blank=True)

    linkedin_url = serializers.CharField(max_length=255, required=False, allow_blank=True)
    portfolio_url = serializers.CharField(max_length=255, required=False, allow_blank=True)
    other_links = serializers.DictField(required=False, allow_null=True)

    class Meta:
        model = CustomUser
        fields = ['first_name','email', 'phone_number','linkedin_url','portfolio_url','other_links']
    
    def validate_other_links(self, value):
        if value is None:
            return {}
        return value
    
    def validate(self, attrs):
        user = self.context['request'].user

        # Check if email is being changed
        if 'email' in attrs and attrs['email'] and attrs['email'] != user.email:
            raise Exception("Please verify new email before updating.")

        # Check if phone_number is being changed
        if 'phone_number' in attrs and attrs['phone_number'] and attrs['phone_number'] != user.phone_number:
            raise Exception("Please verify new phone number before updating.")

        return attrs
        
    def create(self, validated_data):
        linkedin_url = validated_data.pop('linkedin_url', None) 
        portfolio_url = validated_data.pop('portfolio_url', None)
        new_other_links = validated_data.pop('other_links',{})

        user = self.context['request'].user
        user.first_name = validated_data.get('first_name', user.first_name)
        user.email = validated_data.get('email', user.email)
        user.phone_number = validated_data.get('phone_number', user.phone_number)
        user.save()

        # Profile.objects.create(user_id=user, linkedin_url=linkedin_url,portfolio_url=portfolio_url,meta_data=meta_data)
        profile, created = Profile.objects.get_or_create(
            user_id=user,
            defaults={
                'linkedin_url': linkedin_url,
                'portfolio_url': portfolio_url,
                'meta_data': {"other_links":new_other_links}
            }
        )

        # If profile already exists, update fields
        if not created:
            profile.linkedin_url = linkedin_url
            profile.portfolio_url = portfolio_url 
            # if new_other_links:
            # Ensure meta_data is always a dict
            if profile.meta_data is None:
                profile.meta_data = {}
            profile.meta_data["other_links"] = new_other_links
            profile.save()

        return user
    
class ProfileVerificationSerializer(serializers.Serializer):
    otp = serializers.IntegerField(required=True)
    phone_number = serializers.CharField(max_length=15, min_length=10, required=False)
    email = serializers.CharField(required=False)
    user_type = serializers.CharField()
    
    def validate(self, attrs):
        user = self.context['request'].user
        otp = attrs.get('otp')

        if otp != user.otp:
            raise Exception('Invalid OTP')

        if not attrs.get("email") and not attrs.get("phone_number"):
            raise Exception("Email or phone number must be provided for verification.")
        return attrs
    
    @transaction.atomic #newly added CodeRabbit
    def save(self):
        user = self.context['request'].user
        org = Organization.objects.filter(user_id=user).first()
        validated_data = self.validated_data

        if validated_data.get('email'):
            user.email = validated_data['email']
        if validated_data.get('phone_number'):
            user.phone_number = validated_data['phone_number']
        
        user.otp = None
        user.save()

        if org and validated_data['user_type'] == 'employer':
            if user.email:
                org.email = user.email
            if user.phone_number:
                org.phone_number = user.phone_number
            org.save()

        return user

class LocationSaveSerializer(serializers.ModelSerializer):
    willing_to_relocate = serializers.BooleanField(required=False)
    class Meta:
        model = UserAddress
        fields = ['country','address_one','state','city','willing_to_relocate', 'pin_type','pin']

    @transaction.atomic
    def create(self, validated_data):
        user = self.context['request'].user
        # profile = user.profile

        try:
            profile = user.profile
        except Profile.DoesNotExist:
            raise Exception("User Profile not found. Please contact support")

        willing_to_relocate = validated_data.pop('willing_to_relocate', profile.willing_to_relocate)
        
        # if not profile:
        #     raise Exception("User profile not found. Please contact support.")
        
        loc_instance = profile.address_id
        if loc_instance:
            loc_instance.country = validated_data.get('country', loc_instance.country)
            loc_instance.address_one = validated_data.get('address_one', loc_instance.address_one)
            loc_instance.state = validated_data.get('state', loc_instance.state)
            loc_instance.city = validated_data.get('city', loc_instance.city)
            loc_instance.pin_type = validated_data.get('pin_type',loc_instance.pin_type) 
            loc_instance.pin = validated_data.get('pin', loc_instance.pin)
            loc_instance.save()
        else:
            # Create new address
            loc_instance = UserAddress.objects.create(**validated_data)
            profile.address_id = loc_instance

       # Update profile's willing_to_relocate
        profile.willing_to_relocate = willing_to_relocate
        profile.save()
    
        return loc_instance
    
class MoreInformationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Profile
        fields = ['date_of_birth','gender']

    def validate_date_of_birth(self, value):
        """Ensure user is at least 18 years old."""
        today = date.today()
        age = today.year - value.year - ((today.month, today.day) < (value.month, value.day))
        if age < 18:
            raise Exception("You must be at least 18 years old.")
        return value

    def create(self, validated_data):
        user = self.context['request'].user
        profile = user.profile
        if not profile:
            raise Exception("Enter profile details first")
        profile.date_of_birth = validated_data.get('date_of_birth', profile.date_of_birth)
        profile.gender = validated_data.get('gender',profile.gender)
        profile.save()

        return profile
    
class SkillsSaveSerializer(serializers.Serializer):
    skills = serializers.ListField(child=serializers.DictField(child=serializers.CharField(allow_null=True)),allow_empty=False)

    def create(self, validated_data):
        user = self.context['request'].user
        profile = user.profile
        if not profile:
            raise Exception("Profile is not created, please create it first")

        skills_obj = []

        for skill in validated_data['skills']:
            skill_id = skill.get('id')
            skill_name = skill.get('name')

            # Normalize skill_name if provided
            if skill_name:
                skill_name = skill_name.strip().title()

            if skill_id:
                try:
                    skill_obj = Skills.objects.get(id=skill_id)
                    # Optionally verify if name was passed
                    if skill_name and skill_obj.skills_name != skill_name:
                        raise Exception(
                            f"Skill ID {skill_id} does not match name '{skill_name}'"
                        )
                except Skills.DoesNotExist:
                    raise Exception(f"Skill with ID {skill_id} does not exist")

            elif skill_name:
                skill_obj, _ = Skills.objects.get_or_create(skills_name=skill_name)
            else:
                raise Exception("Each skill must have either an ID or a name.")

            skills_obj.append(skill_obj)

        profile.skill_id.set(skills_obj)
        
        completion = profile.get_completion_percentage()
        if profile.completion_percentage != completion:
            profile.completion_percentage = completion
            profile.save(update_fields=['completion_percentage'])

        return profile

class SkillSerializer(serializers.ModelSerializer):
    class Meta:
        model = Skills
        fields = ['id', 'skills_name']

class ResumeUploadSerializer(serializers.ModelSerializer):
    # resume = serializers.FileField(required=False, allow_null=True)
    class Meta:
        model = Profile
        fields = ['resume']

    def create(self, validated_data):
        user = self.context['request'].user
        user_profile = user.profile
        if not user_profile:
            raise Exception("Create profile first")
        user_profile.resume = validated_data.get('resume')
        user_profile.resume_uploaded_at = timezone.now()
        user_profile.save(update_fields=['resume','resume_uploaded_at'])
        return user_profile
    
class SummarySaveSerializer(serializers.ModelSerializer):
    class Meta:
        model = Profile
        fields = ['about_me']

class CoverLetterSaveSerializer(serializers.ModelSerializer):
    class Meta:
        model = Profile
        fields = ['cover_letter','cover_text']

    def create(self, validated_data):
        user = self.context['request'].user
        user_profile = user.profile
        if not user_profile:
            raise Exception("Create profile first")
        user_profile.cover_letter = validated_data.get('cover_letter',None)
        user_profile.cover_text = validated_data.get('cover_text',user_profile.cover_text)
        user_profile.save()
        return user_profile
     
class EducationSaveSerializer(serializers.ModelSerializer):
    certificate = serializers.FileField(required=False)
    edu_id = serializers.IntegerField(required=False)
    qualification = serializers.CharField()
    # certificate_id = serializers.IntegerField(required=False)

    class Meta:
        model = EducationQualification
        fields = ['edu_id','qualification', 'stream', 'specialization', 'institution', 'university', 'start_date', 'end_date', 'certificate']

    def to_internal_value(self, data):
        data = super().to_internal_value(data)

        # map qualification
        qualification = data.get("qualification")
        if qualification:
            data["qualification"] = choice_from_label(qualification, EducationQualification.QUALIFICATION_CHOICES)
        return data

    def validate(self, data):
        start_date = data.get('start_date')
        end_date = data.get('end_date')
        if start_date and end_date:
            if start_date >= end_date:
                raise Exception("Start date must be before end date")
        return data
    
    def create(self, validated_data):
        # certificate = validated_data.pop('certificate', None)
        with transaction.atomic():
            user = self.context['request'].user
            user_profile = user.profile
            if not user_profile:
                raise Exception("Create profile first")
            
            certificate = validated_data.pop('certificate', None)
            validated_data['profile_id'] = user_profile
            edu_id = validated_data.pop('edu_id',None)
            # certificate_id = validated_data.pop('certificate_id',None)

            education_instance = None

            #Update education instances if edu_id in the request
            if edu_id:
                # education_instance = EducationQualification.objects.filter(profile_id=user_profile,id=edu_id).first()
                education_instance = user_profile.education_qualification.filter(id=edu_id).first()
            
                fields = ['qualification', 'stream', 'specialization', 'institution', 'university', 'start_date', 'end_date']
                if education_instance:
                    for field in fields:
                        setattr(education_instance, field, validated_data.get(field, getattr(education_instance, field)))
                    education_instance.save()
                
                
                    certificate_instance = UploadFiles.objects.filter(uploaded_to='education', uploaded_to_id=education_instance.id).first()
                    if certificate_instance:
                        certificate_instance.file = certificate
                        certificate_instance.save()
                    else:
                        UploadFiles.objects.create(uploaded_to='education',file=certificate,uploaded_to_id=education_instance.id)
                else:
                    raise Exception("No education instance matching this id")
            else:
                mandatory_fields = ['qualification','institution','university','start_date','end_date']
                missing_field = validate_mandatory_fields(validated_data,mandatory_fields)
                if missing_field:
                    if len(missing_field) == 1:
                        message = f"Please fill in the required field: {missing_field[0]}"
                    else:
                        formatted = ", ".join(missing_field)
                        message = f"Please fill in all required fields: {formatted}"
                    raise Exception(message)

                education_instance = EducationQualification.objects.create(**validated_data)
                if certificate:
                    UploadFiles.objects.create(uploaded_to='education',file=certificate,uploaded_to_id=education_instance.id)
            return education_instance
        
class AcademicProjectSaveSerializer(serializers.ModelSerializer):
    academic_id = serializers.IntegerField(required=False, allow_null=True)
    class Meta:
        model = AcademicProjects
        fields = ['academic_id','title','description','link']
     
    def create(self,validated_data):
        with transaction.atomic():
            user = self.context['request'].user
            user_profile = user.profile
            if not user_profile:
                raise Exception("Create profile first")
            
            id = validated_data.pop('academic_id',None)
            if id:
                # academic_instance = user_profile.academic_project.filter(id=id).first()
                academic_instance = AcademicProjects.objects.filter(id=id,profile_id=user_profile).first()
                if academic_instance:
                    # if 'title' in validated_data and validated_data['title'] == "" or None:
                    if 'title' in validated_data and not validated_data['title']:
                        raise Exception("Please fill in the required field: Title")
                    academic_instance.title = validated_data.get('title',academic_instance.title)
                    academic_instance.description = validated_data.get('description',academic_instance.description)
                    academic_instance.link = validated_data.get('link',academic_instance.link)
                    academic_instance.save()
                else:
                    raise Exception("No academic instance matching this id")
            else:
                # if not validated_data.get('title') or validated_data['title'] == "" or None:
                if not validated_data.get('title'):
                    raise Exception("Please fill in the required field: Title")
                academic_instance = AcademicProjects.objects.create(profile_id=user_profile,**validated_data)
            return academic_instance

  
class WorkProjectSerializer(serializers.Serializer):
    project_id = serializers.IntegerField(required=False)
    project_title = serializers.CharField(required=False)
    project_description = serializers.CharField(required=False, allow_blank=True)
    project_link = serializers.CharField(required=False, allow_blank=True) 
    remove = serializers.BooleanField(required=False, default=False)

# class FileInputSerializer(serializers.Serializer):
#     id = serializers.IntegerField(required=False)  # existing file id
#     file = serializers.FileField(required=False)   # new file upload
#     remove = serializers.BooleanField(default=False)  

#     def validate(self, data):
#         print(f"FileInputSerializer received data: {data.file}")
#         if not data.get('id') and not data.get('file') and not data.get('remove'):
#             raise serializers.ValidationError("At least one of 'id', 'file', or 'remove' must be provided")
#         print(data.file)
#         if data.FILES.getlist('file'):
#             print(f"Validating file: name={data['file'].name}, size={data['file'].size}")
#             max_size = 5 * 1024 * 1024  # 5MB
#             if data['file'].size > max_size:
#                 raise serializers.ValidationError("File size exceeds 5MB limit")
#             allowed_extensions = ['pdf', 'doc', 'docx']
#             ext = data['file'].name.split('.')[-1].lower()
#             if ext not in allowed_extensions:
#                 raise serializers.ValidationError(f"File type {ext} is not allowed")
#         return data
    
# class AddWorkExperienceSerializer(serializers.ModelSerializer):
#     experience_id = serializers.IntegerField(required=False)
#     projects = serializers.ListField(child=WorkProjectSerializer(), required=False, default=[])
#     files = serializers.ListField(child=FileInputSerializer(), required=False,default=[])

#     class Meta:
#         model = Experience
#         fields = ['job_title','company_name','address','employment_type','salary','start_date','end_date','i_currently_work_here','files','experience_id','projects']

#     def to_internal_value(self, data):
#         print(f"Raw data: {data}")
#         files_data = []
#         request = self.context.get('request')
#         if request and request.FILES:
#             for key, file in request.FILES.items():
#                 if key.startswith('files[') and key.endswith('[file]'):
#                     try:
#                         index = int(key.split('[')[1].split(']')[0])
#                         while len(files_data) <= index:
#                             files_data.append({})
#                         files_data[index]['file'] = file
#                         remove_key = f'files[{index}][remove]'
#                         files_data[index]['remove'] = data.get(remove_key, False)
#                     except (ValueError, IndexError):
#                         print(f"Invalid file key format: {key}")
#                         continue
#         print(f"Constructed files_data: {files_data}")
#         internal_data = data.copy()
#         internal_data['files'] = files_data
#         # Ensure each item in files_data is validated individually
#         files_field = self.fields['files']
#         validated_files = []
#         for index, file_data in enumerate(files_data):
#             try:
#                 validated_file = files_field.child.to_internal_value(file_data)
#                 validated_files.append(validated_file)
#             except serializers.ValidationError as e:
#                 raise serializers.ValidationError({f'files[{index}]': e.detail})
#         internal_data['files'] = validated_files
#         return super().to_internal_value(internal_data)

#     def validate(self, data):
#         start_date = data.get('start_date')
#         end_date = data.get('end_date')
#         if start_date and end_date:
#             if start_date > end_date or start_date == end_date  :
#                 raise Exception("Start date should be before end date")
#         return data
    
#     def create(self, validated_data):
#         with transaction.atomic():
#             user = self.context['request'].user
#             user_profile = user.profile
#             if not user_profile:
#                 raise Exception("Enter user profile details first")
#             # file = validated_data.pop('file', None)
#             # file_id = validated_data.pop('file_id', None)
#             experience_id = validated_data.pop('experience_id', None)
#             projects_data = validated_data.pop('projects', [])
#             files_data = validated_data.pop('files', [])

#             if experience_id:
#                 experience_instance = user_profile.experience.filter(id=experience_id).first()
                
#                 fields = ['job_title','company_name','address','employment_type','salary','start_date','end_date','i_currently_work_here']
#                 if experience_instance:
#                     for field in fields:
#                         setattr(experience_instance, field, validated_data.get(field, getattr(experience_instance, field)))
#                     experience_instance.save()

#                     # if file and file_id:
#                     #     file_instance = UploadFiles.objects.filter(uploaded_to='experience',id=file_id, uploaded_to_id=experience_instance.id).first()
#                     #     if file_instance:
#                     #         file_instance.file = file
#                     #         file_instance.save()
#                     #     else:
#                     #         raise Exception('No file found with this id')
#                     # if file_id and not file:
#                     #     file_instance = UploadFiles.objects.filter(uploaded_to='experience',id=file_id, uploaded_to_id=experience_instance.id).first()
#                     #     if file_instance:
#                     #         file_instance.file = ""
#                     #         file_instance.save()
#                     # if file and not file_id:
#                     #     UploadFiles.objects.create(uploaded_to='experience',file=file,uploaded_to_id=experience_instance.id)

#                     # file_instance = UploadFiles.objects.filter(uploaded_to='experience',uploaded_to_id=experience_instance.id).first()
                    
#                     # if file_instance:
#                     #     file_instance.file = file
#                     #     file_instance.save()
#                     # else:
#                     #     UploadFiles.objects.create(uploaded_to='experience',file=file,uploaded_to_id=experience_instance.id)

#                     for file_data in files_data:
#                         file_id = file_data.get("id")
#                         file = file_data.get("file")
#                         remove = file_data.get("remove", False)

#                         if file_id:
#                             file_instance = UploadFiles.objects.filter(id=file_id, uploaded_to="experience", uploaded_to_id=experience_instance.id).first()
#                             if not file_instance:
#                                 raise Exception(f"No file found with id {file_id}")

#                             if remove:
#                                 file_instance.delete()
#                             elif file:
#                                 file_instance.file = file
#                                 file_instance.save()
#                             # else keep as-is
#                         else:
#                             if file:
#                                 UploadFiles.objects.create(
#                                     uploaded_to="experience",
#                                     uploaded_to_id=experience_instance.id,
#                                     file=file
#                                 )

                    
#                     for proj in projects_data:
#                         project_id = proj.get('project_id',None)
#                         if project_id:
#                             project_instance = WorkProject.objects.filter(id=project_id, experience_id=experience_instance).first()
#                             if project_instance:
#                                 project_instance.project_title = proj.get('project_title',project_instance.project_title)
#                                 project_instance.project_link = proj.get('project_link',project_instance.project_link)
#                                 project_instance.project_description = proj.get('project_description',project_instance.project_description)
#                                 project_instance.save()
#                             else:
#                                 raise Exception('No project instance found with this id')
#                         else:
#                             WorkProject.objects.create(experience_id=experience_instance,project_title=proj.get('project_title',''),project_description=proj.get('project_description',''),project_link=proj.get('project_link',''))
#                 return experience_instance            
#             else:
#                 mandatory_fields = ['job_title','company_name','address','employment_type','salary','start_date','end_date','i_currently_work_here']
#                 missing_field = validate_mandatory_fields(validated_data,mandatory_fields)
#                 if missing_field:
#                     raise Exception(f"{missing_field} is a required field")
#                 experience = Experience.objects.create(profile_id=user_profile,**validated_data)
#                 # if file:
#                 #     UploadFiles.objects.create(uploaded_to='experience',uploaded_to_id=experience.id,file=file)

#                 # add files
#                 for file_data in files_data:
#                     if file_data.get("file"):
#                         UploadFiles.objects.create(
#                             uploaded_to="experience",
#                             uploaded_to_id=experience.id,
#                             file=file_data["file"]
#                         )

#                 # Create projects
#                 for proj in projects_data:  
#                     WorkProject.objects.create(
#                         experience_id=experience,
#                         project_title=proj.get('project_title'),
#                         project_link=proj.get('project_link', ''),
#                         project_description=proj.get('project_description', '')
#                     )
            
#             return experience

class AddWorkExperienceSerializer(serializers.ModelSerializer):
    experience_id = serializers.IntegerField(required=False)
    projects = serializers.ListField(child=WorkProjectSerializer(), required=False, default=[])
    # files = serializers.ListField(required=False, child=serializers.FileField())
    # delete_file = serializers.ListField(child=serializers.IntegerField(), required=False)

    class Meta:
        model = Experience
        fields = ['job_title', 'company_name', 'address', 'employment_type', 'salary', 'start_date', 'end_date','i_currently_work_here', 'experience_id', 'projects']

    def validate(self, data):
        start_date = data.get('start_date')
        end_date = data.get('end_date')
        if start_date and end_date:
            if start_date >= end_date:
                raise Exception("Start date should be before end date")
            
        # if data.get('file'):
        #     print(f"Validating file: name={data['file'].name}, size={data['file'].size}")
        #     max_size = 5 * 1024 * 1024  # 5MB
        #     if data['file'].size > max_size:
        #         raise Exception("File size exceeds 5MB limit")
        #     allowed_extensions = ['pdf', 'doc', 'docx']
        #     ext = data['file'].name.split('.')[-1].lower()
        #     if ext not in allowed_extensions:
        #         raise Exception(f"File type {ext} is not allowed")
            
        return data

    def create(self, validated_data):
        with transaction.atomic():
            user = self.context['request'].user
            user_profile = user.profile
            if not user_profile:
                raise Exception("Enter user profile details first")

            experience_id = validated_data.pop('experience_id', None)
            projects_data = validated_data.pop('projects', [])
            # files_data = validated_data.pop('files', [])
            # delete_ids = validated_data.pop('delete_file', [])
        
            if experience_id:
                # Update existing
                experience_instance = user_profile.experience.filter(id=experience_id).first()
                if not experience_instance:
                    raise Exception(f"No experience found with id {experience_id} for this user")

                fields = ['job_title', 'company_name', 'address', 'employment_type',
                        'salary', 'start_date', 'end_date', 'i_currently_work_here']
                for field in fields:
                    if field in validated_data:
                        setattr(experience_instance, field, validated_data[field])
                experience_instance.save()
        
                for proj in projects_data:
                    project_id = proj.get('project_id')
                    remove = proj.get('remove', False)

                    if project_id:
                        project_instance = WorkProject.objects.filter(id=project_id, experience_id=experience_instance).first()
                        if not project_instance:
                            raise Exception(f"No project found with id {project_id}")

                        #Delete if remove flag is true
                        if remove:
                            project_instance.delete()
                            continue

                        #Update existing project
                        project_instance.project_title = proj.get('project_title', project_instance.project_title)
                        project_instance.project_link = proj.get('project_link', project_instance.project_link)
                        project_instance.project_description = proj.get('project_description', project_instance.project_description)
                        project_instance.save()

                    else:
                        #Create new project
                        WorkProject.objects.create(
                            experience_id=experience_instance,
                            project_title=proj.get('project_title'),
                            project_link=proj.get('project_link'),
                            project_description=proj.get('project_description')
                        )
                return experience_instance
            else:
                mandatory_fields = ['job_title', 'company_name', 'address', 'employment_type', 'salary', 'start_date', 'end_date']
                missing_field = validate_mandatory_fields(validated_data,mandatory_fields)
                if missing_field:
                    raise Exception(f"Required field(s) : {missing_field}")
                experience = Experience.objects.create(profile_id=user_profile, **validated_data)

                # for file_obj in files_data:  # files_data is a list of UploadedFile objects
                #     UploadFiles.objects.create(
                #         uploaded_to="experience",
                #         uploaded_to_id=experience.id,
                #         file=file_obj
                #     )

                for proj in projects_data:
                    WorkProject.objects.create(experience_id=experience,project_title=proj.get('project_title', None),
                                               project_link=proj.get('project_link', None),project_description=proj.get('project_description', None))
                    
                return experience
            
class ExperienceFileUploadSerializer(serializers.Serializer):
    experience_id = serializers.IntegerField()
    files = serializers.ListField(child=serializers.DictField(), required=False, default=[])

    def to_internal_value(self, data):
        """Parse FormData keys like files[0][id], files[0][file], files[0][remove]"""
        experience_id = data.get("experience_id")
        if not experience_id:
            raise serializers.ValidationError({"experience_id": "This field is required."})

        files = []
        i = 0
        while True:
            file_dict, has_data = {}, False

            file_id = data.get(f"files[{i}][id]")
            if file_id is not None:
                file_dict["id"] = int(file_id)
                has_data = True

            file_obj = data.get(f"files[{i}][file]")
            if file_obj is not None:
                file_dict["file"] = file_obj
                has_data = True

            remove_val = data.get(f"files[{i}][remove]")
            if remove_val is not None:
                file_dict["remove"] = str(remove_val).lower() in ["true", "1", "yes"]
                has_data = True

            if not has_data:
                break

            files.append(file_dict)
            i += 1

        return {"experience_id": int(experience_id), "files": files}

    def validate_experience_id(self, value):
        user = self.context['request'].user
        profile = Profile.objects.filter(user_id=user, is_active=True).first()
        if not profile:
            raise serializers.ValidationError("User profile details are required")

        experience = Experience.objects.filter(profile_id=profile, id=value).first()
        if not experience:
            raise serializers.ValidationError(f"No experience found with id {value} for this user")

        return value

class UserProfileViewSerializer(serializers.ModelSerializer):
    first_name = serializers.CharField(source='user_id.first_name')
    phone_number = serializers.CharField(source='user_id.phone_number')
    email = serializers.EmailField(source='user_id.email')
    age = serializers.SerializerMethodField()
    location = serializers.SerializerMethodField()
    other_link = serializers.SerializerMethodField()
    # completion_percentage = serializers.SerializerMethodField()
    ctc = serializers.SerializerMethodField()
    experience = serializers.SerializerMethodField()
    job_title = serializers.SerializerMethodField()
    updated_at = serializers.DateTimeField(format="%Y-%m-%d")
    resume_uploaded_at = serializers.DateTimeField(format="%Y-%m-%d")
    open_to = serializers.CharField(source='get_open_to_display')
    badges = serializers.SerializerMethodField()
    streaks = serializers.SerializerMethodField()
    badges_to_unlock = serializers.SerializerMethodField()
    streaks_to_unlock = serializers.SerializerMethodField()
    dope_data = serializers.SerializerMethodField()
    
    class Meta:
        model = Profile
        fields = ['id','first_name','email','phone_number','profile_pic','location','age', 'gender','about_me', 'resume','linkedin_url','portfolio_url','other_link','completion_percentage','ctc','experience','job_title','resume','updated_at','resume_uploaded_at','open_to','streak_value','points','badges','streaks','badges_to_unlock','streaks_to_unlock','dope_data']

    def get_age(self, obj):
        dob = obj.date_of_birth
        if dob:
            today = date.today()
            age = today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))
            return age
        return None
    
    def get_location(self, obj):
        if obj.address_id:
            return f"{obj.address_id.city}, {obj.address_id.state}"
        return None
    
    def get_other_link(self, obj):
        try:
            return obj.meta_data['other_links']
        except:
            return None

    # def get_completion_percentage(self,obj):
    #     return obj.get_completion_percentage()
    
    def get_ctc(self,obj):
        try:
            return obj.meta_data['looking_for_new_role'].get('ctc')
        except:
            return None
        
    def get_experience(self,obj):
        try:
            return obj.meta_data['looking_for_new_role'].get('experience')
        except:
            return None
    
    def get_job_title(self,obj):
        try:
            return obj.meta_data['looking_for_new_role'].get('job_title')
        except:
            return None
        
    def get_badges(self, obj):
        request = self.context.get("request")
        return [{"name":b.name, "required_points":b.required_points,"description":b.description,"icon":request.build_absolute_uri(b.icon.url) if b.icon and hasattr(b.icon, "url") else None}for b in obj.badge.all()]
    
    def get_streaks(self, obj):
        return [{"streak_name":s.name,"points":s.points,"description":s.description,"type":s.choice} for s in obj.streak.all()]

    def get_badges_to_unlock(self, obj):
        request = self.context.get("request")
        # Get badges that the user has NOT achieved yet
        achieved_badge_ids = obj.badge.values_list('id', flat=True)
        unlocked_badges = Badge.objects.exclude(id__in=achieved_badge_ids)
        return [{
            "name": b.name, 
            "required_points": b.required_points,
            "description": b.description,
            "icon": request.build_absolute_uri(b.icon.url) if b.icon and hasattr(b.icon, "url") else None
        } for b in unlocked_badges]

    def get_streaks_to_unlock(self, obj):
        # request = self.context.get("request")
        # Get streaks that the user has NOT achieved yet
        achieved_streak_ids = obj.streak.values_list('id', flat=True)
        unlocked_streaks = Streak.objects.exclude(id__in=achieved_streak_ids)
        return [{
            "streak_name": s.name,
            "points": s.points,
            "description": s.description,
            "type": s.choice
        } for s in unlocked_streaks]

    def get_dope_data(self, obj):
        if obj.meta_data:
            return obj.meta_data.get("dope_data", {})
        return {}
    
        
class LookForNewRoleSerializer(serializers.ModelSerializer):
    job_title = serializers.CharField(required=False, allow_blank=True)
    preferred_industry = serializers.CharField(required=False,allow_blank=True)
    employment_type = serializers.CharField(required=False,allow_blank=True) 
    available_to_join = serializers.CharField(required=False,allow_blank=True)
    expected_salary = serializers.CharField(required=False,allow_blank=True)
    additional_notes = serializers.CharField(required=False,allow_blank=True)   
    ctc = serializers.CharField(required=False,allow_blank=True) 
    experience = serializers.CharField(required=False,allow_blank=True) 

    class Meta:
        model = Profile
        fields = ['job_title','preferred_industry','employment_type','expected_salary','additional_notes','available_to_join','ctc','experience']

    def create(self, validated_data):
        user = self.context['request'].user
        
        mandatory_fields = ['job_title','experience','ctc','preferred_industry','employment_type','available_to_join','expected_salary']
        missing_field = validate_mandatory_fields_in_patch(validated_data,mandatory_fields)
        if missing_field:
            if len(missing_field) == 1:
                    message = f"Please fill in the required field: {missing_field[0]}"
            else:
                formatted = ", ".join(missing_field)
                message = f"Please fill in all required fields: {formatted}"  
            raise Exception(message)

        # measure profile fetch with .only()
        user_profile = Profile.objects.only("id", "meta_data").get(user_id=user)
        # user_profile = user.profile
        if not user_profile:
            raise Exception("Please enter profile details first")
        
        # Initialize meta_data if it doesn't exist
        if not user_profile.meta_data:
            user_profile.meta_data = {}

        def to_int(value):
            try:
                return int(value)
            except (TypeError, ValueError):
                return 0  # fallback if not convertible

        

        # Get or initialize looking_for_new_role
        existing_meta_data = user_profile.meta_data
        existing_role_data = existing_meta_data.get('looking_for_new_role', {})

        experience = to_int(validated_data.get('experience', existing_role_data.get('experience', 0)))
        ctc = to_int(validated_data.get('ctc', existing_role_data.get('ctc', 0)))
        expected_salary = to_int(validated_data.get('expected_salary', existing_role_data.get('expected_salary', 0)))

        # Update or create looking_for_new_role data
        existing_meta_data['looking_for_new_role'] = {
            'job_title': validated_data.get('job_title', existing_role_data.get('job_title', '')),
            'preferred_industry': validated_data.get('preferred_industry', existing_role_data.get('preferred_industry', '')),
            'employment_type': validated_data.get('employment_type', existing_role_data.get('employment_type', '')),
            # 'expected_salary': validated_data.get('expected_salary', existing_role_data.get('expected_salary', '')),
            'additional_notes': validated_data.get('additional_notes', existing_role_data.get('additional_notes', '')),
            'available_to_join': validated_data.get('available_to_join', existing_role_data.get('available_to_join', '')),
            # 'ctc': validated_data.get('ctc', existing_role_data.get('ctc', '')),
            # 'experience': validated_data.get('experience', existing_role_data.get('experience', ''))
            'experience': experience,
            'ctc': ctc,
            'expected_salary': expected_salary

        }

        # Save and return the updated profile
        
        user_profile = Profile.objects.filter(pk=user_profile.pk).update(meta_data=existing_meta_data)
        # user_profile.meta_data = existing_meta_data
        # user_profile.save()
    

        return user_profile
    

#RESUME VIEW
class EducationViewSerializer(serializers.ModelSerializer):
    certificate_url = serializers.SerializerMethodField()
    start_date = serializers.DateField(format="%d/%m/%Y")
    end_date = serializers.DateField(format="%d/%m/%Y") 

    class Meta:
        model = EducationQualification
        fields = ['id', 'qualification', 'stream', 'specialization','institution', 'university', 'start_date', 'end_date', 'certificate_url']

   
    def get_certificate_url(self, obj):
        certs = getattr(obj, 'files', [])
        request = self.context.get('request')
        # if multiple certificates, pick the first one
        if certs:
            cert = certs[0]
            return request.build_absolute_uri(cert.file.url) if cert.file else None
        return None

class WorkProjectViewSerializer(serializers.ModelSerializer):
    class Meta:
        model = WorkProject
        fields = ['id', 'project_title', 'project_description', 'project_link']

class ExperienceViewSerializer(serializers.ModelSerializer):
    file = serializers.SerializerMethodField()
    work_projects = WorkProjectViewSerializer(source='projects',many=True, read_only=True)
    start_date = serializers.DateField(format="%b-%Y")
    end_date = serializers.DateField(format="%b-%Y") 
    employment_type = serializers.CharField(source='get_employment_type_display')

    class Meta:
        model = Experience
        fields = ['id', 'job_title', 'company_name', 'employment_type','salary','address', 'start_date', 'end_date','work_projects','file','i_currently_work_here']
    
    def get_file(self, obj):
        request = self.context.get('request')
        files = getattr(obj, 'files', [])
        return [
            {
                "file_id": f.id,
                "file_url": request.build_absolute_uri(f.file.url) if f.file else None
            }
            for f in files
        ]

# class SkillSerializer(serializers.ModelSerializer):
#     class Meta:
#         model = Skills
#         fields = ['id', 'skills_name',]

class UserDetailsSerializer(serializers.ModelSerializer):
    class Meta:
        model = CustomUser
        fields = ['first_name','email', 'phone_number']

class AcademicProjectViewSerializer(serializers.ModelSerializer):
    class Meta:
        model = AcademicProjects
        fields = ['id','title','description','link']

class ResumeViewSerializer(serializers.ModelSerializer):
    other_links = serializers.SerializerMethodField()
    looking_for_new_role = serializers.SerializerMethodField()
    education = EducationViewSerializer(source='education_qualification', many=True, read_only=True)
    address = LocationSaveSerializer(source='address_id', read_only=True)
    experience = ExperienceViewSerializer(many=True, read_only=True)
    skills = SkillSerializer(source='skill_id', many=True, read_only=True)
    user_details = UserDetailsSerializer(source='user_id', read_only=True)
    academic_project = AcademicProjectViewSerializer(many=True)
    date_of_birth = serializers.DateField(format="%d/%m/%Y")
    open_to = serializers.CharField(source='get_open_to_display')

    class Meta:
        model = Profile
        fields = ['user_details','gender','linkedin_url','portfolio_url','resume','profile_pic','about_me','cover_letter','cover_text','date_of_birth','willing_to_relocate','other_links','address','looking_for_new_role','education','experience','skills','academic_project','open_to']

    def get_other_links(self,obj):
        if obj.meta_data and obj.meta_data.get('other_links'):
            return obj.meta_data.get('other_links')
        
    def get_looking_for_new_role(self,obj):
        if obj.meta_data and obj.meta_data.get('looking_for_new_role'):
            return obj.meta_data.get('looking_for_new_role')
            
class ResendOTPSerializer(serializers.Serializer):
    email = serializers.EmailField(max_length=255,required=False)
    phone_number = serializers.CharField(max_length=20,required=False)

class CompanyListSerializer(serializers.ModelSerializer):
    job_names = serializers.SerializerMethodField()
    state = serializers.CharField(source="address_id.state", read_only=True)
    country = serializers.CharField(source="address_id.country", read_only=True)
    job_count = serializers.IntegerField(source="active_job_count", read_only=True)

    class Meta:
        model = Organization
        fields = [
            "id",
            "name",
            "description",
            "profile_pic",
            "location",
            "job_names",
            "job_count",
            "state",
            "country",
        ]

    def get_job_names(self, obj):
        job_names = [job.name for job in getattr(obj, "active_jobs", [])]  # DO NOT use obj.organization_job.all()
        return {"job_names": job_names, "count": len(job_names)}
    
class JobDetailSerializer(serializers.ModelSerializer):
    duties = serializers.SerializerMethodField()
    organization_name = serializers.CharField(source='org_id.name', read_only=True)
    org_id = serializers.CharField(source='org_id.id')
    company_pic = serializers.ImageField(source='org_id.profile_pic',read_only=True)
    is_saved = serializers.SerializerMethodField()
    is_applied = serializers.SerializerMethodField()
    languages = serializers.SerializerMethodField()
    skills = serializers.SerializerMethodField()
    job_type = serializers.CharField(source='get_job_type_display')
    education_level = serializers.CharField(source='get_education_level_display')
    work_mode = serializers.CharField(source='get_work_mode_display')
    shift = serializers.CharField(source='get_shift_display')

    class Meta:
        model = Jobs
        fields = ['id', 'name', 'description', 'job_type', 'min_salary','max_salary','work_mode','shift','location','expected_start_date','deadline','duties','created_at','organization_name','is_saved','is_applied','education_level','languages','required_from_experience','required_to_experience','skills','job_status','company_pic','org_id']

    def get_duties(self,obj):
        if obj.meta_data and obj.meta_data.get('duties'):
            return obj.meta_data.get("duties")
        
    def get_is_saved(self, obj):
        user = self.context['request'].user
        if user.is_authenticated:
            return SavedJob.objects.filter(user_id=user,job_id=obj,is_active=True).exists()
        return False  
    
    def get_is_applied(self,obj):
        user = self.context['request'].user
        if user.is_authenticated:
            return AppliedJobs.objects.filter(user_id=user,job_id=obj,is_active=True).exists()
        return False
    
    def get_languages(self,obj):
        return [language.language for language in obj.languages_id.all()]
    
    def get_skills(self, obj):
        return [skill.skills_name for skill in obj.skills_id.all()]
        
class CompanyProfileSerializer(serializers.ModelSerializer):
    year_founded = serializers.SerializerMethodField()

    class Meta:
        model = Organization
        fields = ['id', 'name', 'description', 'location','email','company_size','industry_type','ownership_type','tag_line','profile_pic','year_founded','profile_pic','linkedin_url','website_url']

    def get_year_founded(self,obj):
        try:
            return obj.meta_data['year_founded']
        except:
            return None

    
    
class JobApplicationSummarySerializer(serializers.Serializer):
    job_details = JobDetailSerializer(source='*')
    company = CompanyProfileSerializer(source='org_id')
    application_status = serializers.SerializerMethodField()
    applied_on = serializers.SerializerMethodField()
    user_details = serializers.SerializerMethodField()
    status_history = serializers.SerializerMethodField()
    job_dope_test = serializers.SerializerMethodField()

    class Meta:
        fields = ['job_details','company','application_status','applied_on','user_details','status_history','job_dope_test']

    def get_applied_on(self,obj):
        applied_job = self.context.get("applied_job")
        return applied_job.updated_at.date() if applied_job and applied_job.updated_at else None
    
    def get_application_status(self,obj):
        applied_job = self.context.get("applied_job")
        return applied_job.status if applied_job else None

    def get_user_details(self,obj):
        applied_job = self.context.get("applied_job")
        data = {
            "name": applied_job.user_id.first_name,
            "email": applied_job.user_id.email,
            "phone_number": applied_job.user_id.phone_number,
            
        }
        return data
    
    def get_status_history(self, obj):
        applied_job = self.context.get("applied_job")
        if applied_job:
            return applied_job.get_status_history()
        return []
    
    def get_job_dope_test(self,obj):    
        applied_job = self.context.get("applied_job")
        return applied_job.job_id.dope_test if applied_job else None
    
class UserSettingsDisplaySerializer(serializers.ModelSerializer):
    password_changed = serializers.SerializerMethodField()

    class Meta:
        model = CustomUser
        fields = ['sms_notification','email_notification','password_changed']

    def get_password_changed(self,obj):
        try:
            return timesince(obj.password_changed_at)
        except:
            return None
        
class OpenToUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Profile
        fields = ['open_to']





#---------------------------------------TEST----------------------------------------------------------------------------





class CustomLoginSerializerTest(serializers.Serializer):
    phone_number = serializers.CharField(max_length=155)
    password = serializers.CharField(required=False, allow_blank=True)  
    country_code = serializers.CharField(required=False, allow_blank=True)
    login_type = serializers.ChoiceField(choices=['otp', 'password'])

    def validate(self, data):
        phone_number = data.get('phone_number')
        country_code = data.get('country_code')
        login_type = data.get('login_type').lower()
        password = data.get('password')
        is_phone_login = bool(country_code)

        filters = (
            Q(phone_number=phone_number, country_code=country_code, is_deleted=False, is_active=True)
            if is_phone_login
            else Q(email=phone_number, is_active=True)
        )
        user = CustomUser.objects.only("id", "email", "phone_number", "country_code", "role", "password", "is_verified").filter(filters).first()

        if not user:
            raise Exception("Sorry, user does not exist or is inactive")
        
        if not user.is_verified:
            raise Exception("Sorry, user not verified yet. Please try OTP verification.")

        if login_type == "password":
            if not password or not user.check_password(password):
                raise Exception("Incorrect password")


        data.update({
            "user": user,
            "is_phone_login": is_phone_login,
            "country_code": country_code,
            "login_type": login_type
        })
        return data




class BadgeSerializer(serializers.ModelSerializer):
    choice_display = serializers.CharField(source="get_choice_display",read_only=True)
    class Meta:
        model = Badge
        fields = "__all__"

    def validate(self,attrs):
        if not attrs.get("name"):
            raise Exception("Badge name is required")
        if attrs.get("required_points") is None:
            raise Exception("Required points is mandatory")
        return attrs
        

class StreakSerializer(serializers.ModelSerializer):
    choice_display = serializers.SerializerMethodField()

    class Meta:
        model = Streak
        fields = ["id","name","description","criteria","points","choice","choice_display",]

    def get_choice_display(self, obj):
        return obj.get_choice_display()

    def validate(self, data):
        errors = {}

        if not data.get("choice"):
            errors["choice"] = "Choice is mandatory"

        if not data.get("name"):
            errors["name"] = "Streak name is required"

        if data.get("points") is None:
            errors["points"] = "Points is mandatory"

        if errors:
            raise serializers.ValidationError(errors)

        return data

    
class FubiaAuthSerializer(serializers.ModelSerializer):
    email = serializers.EmailField(required=True)
    first_name = serializers.CharField(required=False)
    phone_number = serializers.CharField(required=False)

    class Meta:
        model = CustomUser
        fields = ['email', 'first_name', 'phone_number','country_code']



class CandidateInterviewScheduleSerializer(serializers.ModelSerializer):
    # interview_type_display = serializers.CharField(source="get_interview_type_display",read_only=True)
    user = serializers.PrimaryKeyRelatedField(queryset=CustomUser.objects.all(),write_only=True )
    job = serializers.PrimaryKeyRelatedField(queryset=Jobs.objects.all(),write_only=True )

    user_id = serializers.IntegerField(source="user.id", read_only=True) #added user-id and job-id in request body
    job_id = serializers.IntegerField(source="job.id", read_only=True)
    user_name =serializers.CharField(source="user.first_name",read_only=True)
    job_name =serializers.CharField(source="job.name",read_only=True)

    # interview_type = serializers.CharField()

    class Meta:
        model = InterviewSchedule
        exclude = ["is_interview_active", "created_at","updated_at"]

    

    def validate_interview_date(self, value):    
        if value < timezone.localdate():
            raise Exception(
                "Interview date cannot be in the past."
            )

        return value

    def validate_interview_time(self, value):
        if value is None:
            raise serializers.ValidationError(
                "Interview time is required."
            )
        return value

    def validate(self,data):            
        interview_type = data.get("interview_type")

        if interview_type == "video":
            if not data.get("meeting_link"):
                raise Exception("Meeting link is required!")
            
        if interview_type == "in_person":
            if not data.get("office_address"):
                raise Exception("Office address is required!")
        
        return data
    
    def validate_interview_type(self,value):
        valid_types = dict(InterviewSchedule.INTERVIEW_TYPES).keys()
        if value not in valid_types:
            raise Exception(f"Invalid interview_type. Allowed values: {list(valid_types)}")
        return value


