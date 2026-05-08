from django.shortcuts import render
from rest_framework import generics, status
from .models import *
from .serializers import *
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from drf_yasg.utils import swagger_auto_schema
from customer.models import Jobs
from .permissions import IsEmployer
from customer.dependencies import *
from .dependencies import *
from customer.serializers import *
from django.shortcuts import get_object_or_404
from rest_framework.views import APIView
from rest_framework.pagination import PageNumberPagination
from .pagination import ApplicantPagination
from django.core.paginator import InvalidPage
from django.db.models import Q, Func, IntegerField, F
from django.db import transaction

from datetime import datetime, timedelta
from .tasks import NotificationCreation, notify_candidate_profile_view
import threading
from rest_framework.generics import GenericAPIView

# Create your views here.



from .views import *
from customer.models import *


class JobCreateAPIView(generics.CreateAPIView):
    permission_classes = [IsEmployer]
    queryset = Jobs.objects.all()
    serializer_class = JobPostSerializer

    def get(self,request,*args,**kwargs):
        work_mode = get_choices(Jobs.WORK_MODE_CHOICES)
        shift = get_choices(Jobs.SHIFT_CHOICES)
        job_type = get_choices(Jobs.JOB_TYPE_CHOICES)
        data = {"work_mode":work_mode,"shift":shift,"job_type":job_type}
        return Response({"status": "success","response_code": status.HTTP_200_OK,"data": data})
    
    def create(self, request, *args, **kwargs): 
        try:
            data = request.data.copy()  

            # Map name → title for validation and model
            
            is_draft = data.get("is_draft", True)
            if not is_draft:
                mandatory_fields = ['name','job_type','description','location','categories_id','skills','duties','shift','expected_start_date','deadline','min_salary','max_salary','work_mode','enable_chat','required_from_experience','required_to_experience','education_level','languages']
            else:
                mandatory_fields = ['name','categories_id']
                # print("first categories_id",mandatory_fields)

            missing_fields = validate_mandatory_fields(data,mandatory_fields)
            # print("secound categories_id",missing_fields)

            if missing_fields:
                                
                if "Name" in missing_fields:
                    missing_fields[missing_fields.index("Name")] = "title"

                if len(missing_fields) == 1:
                    message = f"Please fill in the required field: {missing_fields[0]}"
                else:
                    formatted = ", ".join(missing_fields)
                    message = f"Please fill in all required fields: {formatted}"

                return Response({
                    "status":"failed",
                    "response_code":status.HTTP_400_BAD_REQUEST,
                    "message":message
                    })
            # print("categories_id",request.data['categories_id'])
            # try:
            #     Categories.objects.get(id=request.data['categories_id'])
            # except Categories.DoesNotExist:
            #     raise Exception("Sorry, the given category was not found")

            category_id = data.get("categories_id",None) 

            if category_id is not None:
                if not Categories.objects.filter(pk=category_id).exists():
                    raise Exception("categories does not exist")
            else:
                data["categories_id"] = None

                
            serializer = self.get_serializer(data=request.data)
            serializer.is_valid(raise_exception=True)

            validated_data = serializer.validated_data
            user = request.user
            organization = user.organization_user.first()

            # Extract M2M and custom fields
            skills_data = validated_data.pop('skills', [])
            tags_data = validated_data.pop('tags', [])
            languages_data = validated_data.pop('languages', [])
            duties = validated_data.pop('duties', None)
            is_draft = validated_data.get('is_draft', False)

            # Assign organization and meta_data
            validated_data['org_id'] = organization
            if duties:
                validated_data['meta_data'] = {'duties': duties}

            # Determine job_status before creation
            job_status = 'draft' if is_draft else 'active'
            validated_data['job_status'] = job_status


            with transaction.atomic():
                # Create related M2M objects
                try:
                    skills_objs = create_or_get_objects(Skills, skills_data, 'skills_name')
                except Exception:
                    return Response({
                        "status": "failed",
                        "response_code": status.HTTP_400_BAD_REQUEST,
                        "message": "Skill format is invalid."
                    })    
                            
                tags_objs = create_or_get_objects(Tags, tags_data, 'tag_name')
                languages_objs = create_or_get_objects(Languages, languages_data, 'language')
                
                # Create the job object with validated_data
                job = Jobs.objects.create(**validated_data)

                # Set M2M fields after creation
                job.skills_id.set(skills_objs)
                job.tags_id.set(tags_objs)
                job.languages_id.set(languages_objs)

                job_skills = job.skills_id.all()
            if not job.is_draft:
                matched_profiles = Profile.objects.filter(skill_id__in=job_skills,is_active=True).select_related('user_id').prefetch_related('skill_id').distinct()

                # for profile in matched_profiles:
                #     Notification.objects.create(recipient=profile.user_id,sender=request.user,message=(
                #     f"New job matching your skills posted by {request.user.first_name}: {job.name}"    
                # ),job=job,notification_type='job_match')
                notifications = [
                    Notification(
                        recipient=profile.user_id,
                        sender=request.user,
                        message=f"New job matching your skills posted by {request.user.first_name}: {job.name}",
                        job=job,
                        notification_type='job_match'
                    )
                    for profile in matched_profiles
                ]
                Notification.objects.bulk_create(notifications, ignore_conflicts=True)

                # skill_ids = [skill.id for skill in job.skills_id.all()]
                # NotificationCreation.delay(user_id=request.user.id, job_id=job.id, skill_ids=skill_ids, job_name=job.name, sender_name=request.user.first_name)

            return Response({"status": "success","response_code": status.HTTP_200_OK,"message": "Job created successfully"})

        except Exception as e:
            create_log_db(request.path,str(e))
            return Response({"status": "error","response_code": status.HTTP_500_INTERNAL_SERVER_ERROR,"error": str(e)})

        
class SkillsAPIView(generics.CreateAPIView):
    queryset = Skills.objects.all()
    serializer_class = SkillsSerializer
    permission_classes = [IsAuthenticated]

class SkillsListView(generics.ListAPIView):
    queryset = Skills.objects.all().order_by('skills_name')
    serializer_class = SkillsListSerializer
    
    def get(self,request,*args,**kwargs):
        try:
            context = request.query_params.get('context')
            if context:
                self.queryset = self.queryset.filter(skills_name__icontains=context)
            response = super().get(request,*args,**kwargs)
            return Response({"status":"success","response_code":status.HTTP_200_OK,"data":response.data})
        except Exception as e:
            message = str(e)
            create_log_db(request.path,message)
            return Response({"status":"failed","response_code":status.HTTP_500_INTERNAL_SERVER_ERROR,"error":message})
        
class TagsListView(generics.ListAPIView):
    queryset = Tags.objects.all().order_by('tag_name')
    serializer_class = TagsListSerializer

    def get(self,request,*args,**kwargs):
        try:
            context = request.query_params.get('context')
            if context:
                self.queryset = self.queryset.filter(tag_name__icontains=context)
            response = super().get(request,*args,**kwargs)
            return Response({"status":"success","response_code":status.HTTP_200_OK,"data":response.data})
        except Exception as e:
            message = str(e)
            create_log_db(request.path,message)
            return Response({"status":"failed","response_code":status.HTTP_500_INTERNAL_SERVER_ERROR,"error":message})
        
class LanguageListView(generics.ListAPIView):
    queryset = Languages.objects.all().order_by('language')
    serializer_class = LanguagesListSerializer

    def get(self,request,*args,**kwargs):
        try:
            context = request.query_params.get('context')
            if context:
                self.queryset = self.queryset.filter(language__icontains=context)
            response = super().get(request,*args,**kwargs)
            return Response({"status":"success","response_code":status.HTTP_200_OK,"data":response.data})
        except Exception as e:
            message = str(e)
            create_log_db(request.path,message)
            return Response({"status":"failed","response_code":status.HTTP_500_INTERNAL_SERVER_ERROR,"error":message})


# class EmployerJobListView(generics.ListAPIView):
#     permission_classes = [IsEmployer]
#     queryset = Jobs.objects.filter(is_active=True).order_by('-id')
#     serializer_class = EmployerJobListSerializer

#     def get(self,request,*args,**kwargs):
#         try:
#             user = request.user
#             draft = request.query_params.get('draft')
#             context = request.query_params.get('context')
#             job_type = request.query_params.get('job_type')
#             if draft:
#                 self.queryset = self.queryset.filter(org_id__user_id=user,is_draft=True)
#             if context:
#                 self.queryset = self.queryset.filter(org_id__user_id=user,is_draft=True).filter(Q(name__icontains=context) | Q(tags_id__tag_name__icontains=context) | Q(location__icontains=context)).distinct()
#             if job_type:
#                 self.queryset.filter(org_id__user_id=user,is_draft=True,job_type=job_type)
#             else:
#                 self.queryset = self.queryset.filter(org_id__user_id=user,is_draft=False)
#             response = super().get(self,*args,**kwargs)
#             return Response({"status":"success","response_code":status.HTTP_200_OK,"data":response.data})
#         except Exception as e:
#             message = str(e)
#             create_log_db(request.path, message)
#             return Response({"status":"failed","response_code":status.HTTP_500_INTERNAL_SERVER_ERROR, "error":message})

class EmployerJobListView(generics.ListAPIView):
    # permission_classes = [IsEmployer]
    serializer_class = EmployerJobListSerializer

    def get_queryset(self):
        # user = self.request.user
        user = CustomUser.objects.filter(id="5")
        draft = self.request.query_params.get('draft')
        context = self.request.query_params.get('context')
        job_type = self.request.query_params.get('job_type')
        job_status = self.request.query_params.get('job_status')
        start_date = self.request.query_params.get('start_date')
        end_date = self.request.query_params.get('end_date')


        queryset = Jobs.objects.filter(is_active=True, org_id__user_id=user).order_by('-created_at')

        # Draft filter
        # if draft is not None and draft.lower() == "true":
        #     queryset = queryset.filter(is_draft=True)
        # else:
        #     queryset = queryset.filter(is_draft=False)
        if draft is not None:
            queryset = queryset.filter(is_draft=draft.lower() == "true")

        # Context search (applies to draft or non-draft based on above condition)
        if context:
            queryset = queryset.filter(
                Q(name__icontains=context) |
                Q(tags_id__tag_name__icontains=context) |
                Q(location__icontains=context) |
                Q(state__icontains=context) |
                Q(country__icontains=context) 
            ).distinct()

        # Job type filter
        if job_type:
            queryset = queryset.filter(job_type__icontains=job_type)

        if job_status:
            queryset = queryset.filter(job_status__icontains=job_status)

        start_dt = timezone.make_aware(datetime.strptime(start_date, "%Y-%m-%d")) if start_date else None
        # add 1 day to end_date so it includes the entire end day
        end_dt = timezone.make_aware(datetime.strptime(end_date, "%Y-%m-%d")) + timedelta(days=1) if end_date else None    

        if start_dt and end_dt:
            queryset = queryset.filter(created_at__range=[start_dt, end_dt])
        elif start_dt:
            queryset = queryset.filter(created_at__gte=start_dt)
        elif end_dt:
            queryset = queryset.filter(created_at__lte=end_dt)

        return queryset

    def list(self, request, *args, **kwargs):
        try:
            response = super().list(request, *args, **kwargs)
            return Response({"status": "success","response_code": status.HTTP_200_OK,"data": response.data})
        except Exception as e:
            message = str(e)
            create_log_db(request.path, message)
            return Response({"status": "failed","response_code": status.HTTP_500_INTERNAL_SERVER_ERROR,"error": message})
     
class JobEditView(generics.RetrieveUpdateAPIView):
    permission_classes = [IsEmployer]
    queryset = Jobs.objects.filter(is_active=True)
    serializer_class = JobUpdateSerializer

    def get(self, request, *args, **kwargs):
        try:
            user = request.user
            org = user.organization_user.first()
            if not org:
                raise Exception("User is not associated with an organization")

            # Apply the same filter for retrieve
            self.queryset = self.queryset.filter(is_active=True, org_id=org)
            instance = self.get_object()

            serializer = self.get_serializer(instance)
            return Response({"status": "success","response_code": status.HTTP_200_OK,"data": serializer.data})
        except Exception as e:
            message = str(e)
            create_log_db(request.path, message)
            return Response({"status": "failed","response_code": status.HTTP_500_INTERNAL_SERVER_ERROR,"error": message})
        
    def update(self, request, *args, **kwargs):
        try:
            user = request.user
            data = request.data
            org = user.organization_user.first()
            if not org:
                raise Exception("User is not associated with an organization")
            self.queryset = self.queryset.filter(is_active=True, org_id=org)
            instance = self.get_object()  

            was_draft = instance.is_draft
            is_draft_now = data.get("is_draft", instance.is_draft)
            is_repost_now = data.get("is_repost", False)

            is_draft = data.get("is_draft", False)
            if not is_draft:            
                fields = ['name','job_type','description','location','categories_id','skills','duties','shift','expected_start_date','deadline','min_salary','max_salary','work_mode','enable_chat','required_from_experience','required_to_experience','education_level','languages']
                missing_field = validate_mandatory_fields_in_patch(data,fields)
                if missing_field:
                    if len(missing_field) == 1:
                        message = f"Please fill in the required field: {missing_field[0]}"
                    else:
                        formatted = ", ".join(missing_field)
                        message = f"Please fill in all required fields: {formatted}"
                    raise Exception(message)

                if 'categories_id' in data:
                    category = Categories.objects.filter(id=data['categories_id']).first()
                    if not category:
                        return Response({"status": "failed","response_code": status.HTTP_400_BAD_REQUEST,"error": "Sorry, given category not found"})
                                
                if 'shift' in data:
                    #convert choice into db choice and raise exception if the choices doesn't match
                    data['shift'] = choice_from_label(data['shift'], Jobs.SHIFT_CHOICES)
                    
                if 'work_mode' in data:
                    #convert choice into db choice and raise exception if the choices doesn't match
                    data['work_mode'] = choice_from_label(data['work_mode'], Jobs.WORK_MODE_CHOICES)

                if 'job_type' in data:
                    data['job_type'] = choice_from_label(data['job_type'], Jobs.JOB_TYPE_CHOICES)

                if 'education_level' in data:
                    data['education_level'] = choice_from_label(data['education_level'], Jobs.EDUCATION_LEVEL_CHOICES)

            duties_data = data.pop('duties', None)
            
            serializer = self.get_serializer(instance, data=data, partial=kwargs.get('partial', False))
            serializer.is_valid(raise_exception=True)
            updated_instance = serializer.save()

            if duties_data is not None:
                meta_data = updated_instance.meta_data or {}
                meta_data['duties'] = duties_data
                updated_instance.meta_data = meta_data
                updated_instance.save(update_fields=['meta_data'])

            # Determine job status
            # updated_instance.job_status = "draft" if is_draft_now else "active"

            # --- Handle created_at logic ---
            if was_draft and not is_draft_now:
                # Case 1: Draft → Active
                updated_instance.created_at = timezone.now()
            elif is_repost_now:
                # Case 2: Repost
                updated_instance.created_at = timezone.now()
            elif was_draft and is_draft_now:
                # Case 3: Still draft (re-saved)
                updated_instance.created_at = timezone.now()
            elif updated_instance.job_status == 'hold':
                updated_instance.hold_on = timezone.now()

            updated_instance.save(update_fields=["job_status", "created_at", "hold_on"])

            #create notification for the candidate if the job skill matches the candidate skill and the job is not draft
            if not updated_instance.is_draft:
                job_skills = updated_instance.skills_id.all()
                matched_profiles = Profile.objects.filter(skill_id__in=job_skills,is_active=True).select_related('user_id').prefetch_related('skill_id').distinct()
   
                notifications = [
                    Notification(
                        recipient=profile.user_id,
                        sender=request.user,
                        message=f"Job matching your skills updated by {request.user.first_name}: {updated_instance.name}",
                        job=updated_instance,
                        notification_type='job_match'
                    )
                    for profile in matched_profiles
                ]
                Notification.objects.bulk_create(notifications, ignore_conflicts=True)

            return Response({"status": "success","response_code": status.HTTP_200_OK,"message": "Job updated successfully"})
        except Exception as e:
            message = str(e)
            create_log_db(request.path, message)
            return Response({"status": "failed","response_code": status.HTTP_500_INTERNAL_SERVER_ERROR,"error": message})
        
#ORIGINAL
class ApplicantListView(generics.ListAPIView):
    permission_classes = [IsEmployer]
    serializer_class = ApplicantListSerializer
    # pagination_class = ApplicantPagination

    def get_queryset(self):
        user = self.request.user
        org = Organization.objects.filter(user_id=user, is_active=True).first()
        queryset = Jobs.objects.filter(org_id=org, is_active=True, is_draft=False)
        return queryset.prefetch_related('applied_job__user_id__profile__address_id').order_by('-created_at')

    def get(self, request, *args, **kwargs):
        try:
            job_id = request.query_params.get('job_id')
            
            if job_id:
                # Case 1: Paginate applicants for a specific job
                job_instance = self.get_queryset().filter(id=job_id).first()
                if not job_instance:
                    return Response({"status": "failed", "response_code": status.HTTP_404_NOT_FOUND, "error": "Job not found."})

                # applied_jobs_queryset = AppliedJobs.objects.filter(job_id=job_instance)
                applied_jobs_queryset = AppliedJobs.objects.filter(job_id=job_instance,user_id__is_active=True,user_id__is_deleted=False,is_active=True).select_related('user_id__profile__address_id').distinct('user_id') 
                
                paginator = ApplicantPagination()
                paginated_applicants = paginator.paginate_queryset(applied_jobs_queryset, request)

                experience = request.query_params.get('experience')
                if experience:
                        # print(f"experience:{experience}")
                        if experience == '10':
                            applied_jobs_queryset = applied_jobs_queryset.filter(
                                user_id__profile__meta_data__looking_for_new_role__experience__gte=10
                                )
                        else:
                            start,end = experience.split("-")
                            start = int(start)
                            end = int(end)
                            applied_jobs_queryset = applied_jobs_queryset.filter(
                                    user_id__profile__meta_data__looking_for_new_role__experience__gte=start,
                                    user_id__profile__meta_data__looking_for_new_role__experience__lte=end
                                    )
                            
                        paginated_applicants = paginator.paginate_queryset(applied_jobs_queryset, request)
                        
                
                serializer = ApplicantDetailsSerializer(paginated_applicants, many=True, context={"request": request})
                paginated_response = paginator.get_paginated_response(serializer.data)

                return Response({
                    "status": "success",
                    "response_code": status.HTTP_200_OK,
                    "data": paginated_response.data
                    })
            else:
                # Case 2: Paginate the list of jobs
                queryset = self.get_queryset()
                page = self.paginate_queryset(queryset)
                
                serializer = self.get_serializer(page, many=True)
                # return self.get_paginated_response(serializer.data)
                paginated_response = self.get_paginated_response(serializer.data)
                return Response({"status": "success","response_code": status.HTTP_200_OK,"data": paginated_response.data})
        except Exception as e:
            message = str(e)
            create_log_db(request.path, message)
            return Response({"status":"failed","response_code": status.HTTP_500_INTERNAL_SERVER_ERROR,"error": message})

class ReadCandidateProfileView(generics.RetrieveAPIView):
    permission_classes = [IsEmployer]
    serializer_class = CandidateProfileViewSerializer
    queryset = Profile.objects.filter(is_active=True)

    def get(self,request,*args,**kwargs):
        try:
            user = get_object_or_404(CustomUser, id=kwargs['pk'])
            job_id = request.query_params.get('job_id')
            if job_id:
                job_instance = Jobs.objects.filter(id=job_id,is_active=True).first()
                if not job_instance:
                    return Response({"status": "failed", "response_code": status.HTTP_404_NOT_FOUND, "error": "Job not found."})

                interview_instance = InterviewSchedule.objects.filter(job_id=job_instance,user_id=user)
                
            profile = Profile.objects.select_related('user_id', 'address_id').filter(user_id=user.id).first()
            serializer = self.get_serializer(profile, context={"job_instance": job_instance,"interview_instance": interview_instance} if job_id else {})
            # notify_candidate_profile_view.delay(request.user.id, user.id)
            threading.Thread(
                target=fire_task_async,
                args=(request.user.id, user.id),
                daemon=True
            ).start()
            return Response({"status":"success","response_code":status.HTTP_200_OK,"data":serializer.data})
        except Exception as e:
            message = str(e)
            create_log_db(request.path,message)
            return Response({"status":"failed","response_code":status.HTTP_500_INTERNAL_SERVER_ERROR,"error":message})

class ReadCandidateResume(generics.RetrieveAPIView):
    permission_classes = [IsEmployer]
    serializer_class = ResumeViewSerializer
    queryset = Profile.objects.filter(is_active=True)

    def get(self,request,*args,**kwargs):
        try:
            user = get_object_or_404(CustomUser, id=kwargs['pk'])
            job_id = request.query_params.get('job_id')
            profile = Profile.objects.select_related('user_id', 'address_id').prefetch_related('skill_id').filter(user_id=user).first()

            # AppliedJobs.objects.filter(user_id=user,job_id__org_id__user_id=request.user,status="applied").update(status='review')  #AppliedJobs(job_id)->Jobs(org_id)->Organization(user_id)
            if job_id:
                application = AppliedJobs.objects.filter(user_id=user,job_id=job_id,status="applied").first()
                if application:
                    application.add_status_change(new_status="review")
                    application.save(update_fields=["status_history","status"])

            serializer = self.get_serializer(profile)
            
            return Response({"status":"success","response_code":status.HTTP_200_OK,"data":serializer.data})
        except Exception as e:
            message = str(e)
            create_log_db(request.path,message)
            return Response({"status":"failed","response_code":status.HTTP_500_INTERNAL_SERVER_ERROR,"error":message})




class CompanyDetailsSaveView(generics.CreateAPIView):
    permission_classes = [IsEmployer]
    serializer_class = CompanyDetailSaveSerializer

    def get(self,request,*args,**kwargs):
        user = request.user
        org = Organization.objects.filter(user_id=user).first()
        if org: 
            serializer = self.get_serializer(org)
            return Response({"status":"success","response_code":status.HTTP_200_OK,"data":serializer.data})
        else:
            return Response({"status":"failed","response_code":status.HTTP_500_INTERNAL_SERVER_ERROR,"error":"No organization found for this user"})

    def post(self,request,*args,**kwargs):
        try:
            user = request.user
            data = request.data
            
            mandatory_fields = ['name','email','phone_number','linkedin_url','website_url','other_links','address']
            nested_fields = {
            'address': ['address_one', 'country', 'city', 'state', 'pin_type', 'pin']
            # Add more nested fields here if needed, e.g., 'contact_person': ['first_name', 'last_name']
        }
            missing_field = validate_mandatory_fields_in_patch(data,mandatory_fields,nested_fields=nested_fields)
            if missing_field:
                if len(missing_field) == 1:
                    message = f"Please fill in the required field: {missing_field[0]}"
                else:
                    formatted = ", ".join(missing_field)
                    message = f"Please fill in all required fields: {formatted}"
                return Response({"status":"failed","response_code":status.HTTP_400_BAD_REQUEST,"message":message})
            
            loc_data = data.pop('address',None)
            if loc_data:
                if 'pin_type' in loc_data:
                    #convert choice into db choice and raise exception if the choices doesn't match
                    loc_data['pin_type'] = choice_from_label(loc_data['pin_type'], UserAddress.TYPE)
                if 'pin_type' in loc_data and 'pin' in loc_data:
                    if loc_data['pin_type'] == 'PIN' and len(loc_data['pin']) != 6:
                            raise Exception('Invalid Pincode')
                    if loc_data['pin_type'] == 'DPIN' and len(loc_data['pin']) != 10:
                        raise Exception('Invalid Digipin') 
                
            user.email = data.get("email", user.email)
            user.phone_number = data.get("phone_number", user.phone_number)
            user.save()

            # Update Organization
            org = Organization.objects.filter(user_id=user).first()
            if org:
                org.name = data.get("name", org.name)
                org.email = user.email  
                org.phone_number = user.phone_number 
                org.linkedin_url = data.get("linkedin_url", org.linkedin_url)
                org.website_url = data.get("website_url", org.website_url)
                org.tag_line = data.get("tag_line", org.tag_line)
                org.meta_data = org.meta_data or {}
                org.meta_data["other_links"] = data.get("other_links",None)
                org.save()

                if loc_data:
                    if org.address_id:
                        # update existing
                        for field, value in loc_data.items():
                            setattr(org.address_id, field, value or getattr(org.address_id, field))
                        org.address_id.save()
                    else:
                        # create new
                        address = UserAddress.objects.create(**loc_data)
                        org.address_id = address
                        org.save()
            else:
                with transaction.atomic():
                    # Organization.objects.create(user_id=user,name = data.get("name", None),email=user.email,phone_number=user.phone_number,linkedin_url=data.get('linkedin_url',None),webiste_url=data.get('webisite_ur',None),meta_data={"other_links": data.get("other_links", {})})
                    other_links = data.pop("other_links", None)
                    org = super().create(request, *args, **kwargs)
                    if other_links is not None:
                        org.meta_data = org.meta_data or {}
                        org.meta_data["other_links"] = other_links
                        org.save()

                    if loc_data:
                        address = UserAddress.objects.create(**loc_data)
                        org.address_id = address
                        org.save()

            return Response({"status":"success","response_code":status.HTTP_200_OK,"message":"Details saved successfully"})
        except Exception as e:
            message = str(e)
            create_log_db(request.path,message)
            return Response({"status":"failed","response_code":status.HTTP_500_INTERNAL_SERVER_ERROR,"error":message})
        
class CompanyOverviewSave(generics.CreateAPIView):
    permission_classes = [IsEmployer]
    serializer_class = CompanyOverviewSaveSerializer

    def get(self,request,*args,**kwargs):
        user = request.user
        org = Organization.objects.filter(user_id=user).first()
        if org: 
            serializer = self.get_serializer(org)
            return Response({"status":"success","response_code":status.HTTP_200_OK,"data":serializer.data})
        else:
            return Response({"status":"failed","response_code":status.HTTP_500_INTERNAL_SERVER_ERROR,"error":"No organization found for this user"})


    def post(self,request,*args,**kwargs):
        try:
            user = request.user
            data = request.data
        
            org = Organization.objects.filter(user_id=user).first()
            if org:
                org.description = data.get("description", org.description)
                org.save(update_fields=['description'])
            else:
                if 'description' in data and data['description'] is not None:
                    Organization.objects.create(user_id=user,description=data["description"])
            return Response({"status":"success","response_code":status.HTTP_200_OK,"message":"Overview saved successfully"})
        except Exception as e:
            message = str(e)
            create_log_db(request.path,message)
            return Response({"status":"failed","response_code":status.HTTP_500_INTERNAL_SERVER_ERROR,"error":message})
        
class EmployerCompanyProfileView(APIView):
    permission_classes = [IsEmployer]

    def get(self,request,*args,**kwargs):
        user = request.user
        org = Organization.objects.filter(user_id=user).first()
        if org:
            serializer = EmployerCompanyProfileViewSerializer(org,context={'request': request})
            return Response({"status":"success","response_code":status.HTTP_200_OK,"data":serializer.data})
        else:
            return Response({"status":"failed","response_code":status.HTTP_500_INTERNAL_SERVER_ERROR,"error":"No organization found for this user"})
        
class MoreinformationSaveView(generics.CreateAPIView):
    permission_classes = [IsEmployer]
    serializer_class = CompanyMoreinformationSaveSerializer

    def create(self,request,*args,**kwargs):
        try:
            data = request.data
            fields = ['company_size','industry_type','location','ownership_type','year_founded']
            missing_field = validate_mandatory_fields_in_patch(data,fields)
            if missing_field:
                if len(missing_field) == 1:
                    message = f"Please fill in the required field: {missing_field[0]}"
                else:
                    formatted = ", ".join(missing_field)
                    message = f"Please fill in all required fields: {formatted}"
                raise Exception(message)

            if 'company_size' in data:
                data['company_size'] = choice_from_label(data['company_size'],Organization.COMPANY_SIZE_CHOICES)

            if 'ownership_type' in data:
                data['ownership_type'] = choice_from_label(data['ownership_type'],Organization.OWNERSHIP_CHOICES)

            serializer = self.get_serializer(data=data)
            serializer.is_valid(raise_exception=True)
            serializer.save()
            return Response({"status":"success","response_code":status.HTTP_200_OK,"message":"More information saved successfully"})
        except Exception as e:
            message = str(e)
            create_log_db(request.path,message)
            return Response({"status":"failed","response_code":status.HTTP_500_INTERNAL_SERVER_ERROR,"error":message})
        
class ReportBugView(generics.CreateAPIView):
    permission_classes = [IsEmployer]
    serializer_class = ReportBugSerializer
    queryset = BugReport.objects.all()

    def create(self, request, *args, **kwargs):
        try:
            org = Organization.objects.filter(user_id=request.user).first()
            if not org:
                raise Exception("Organization not found")

            data = request.data.copy()  # Make a mutable copy
            if 'bug_title' not in data or not data['bug_title']:
                raise Exception("Sorry, please enter a title")

            data['org_id'] = org.id

            serializer = self.get_serializer(data=data)
            serializer.is_valid(raise_exception=True)
            serializer.save()

            return Response({
                "status": "success",
                "response_code": status.HTTP_201_CREATED,
                "message": "Bug reported successfully"
            })
        except Exception as e:
            create_log_db(request.path, str(e))
            return Response({
                "status": "failed",
                "response_code": status.HTTP_500_INTERNAL_SERVER_ERROR,
                "message": str(e)
            })

        
class CategoryListAPIView(APIView):
    permission_classes = [IsEmployer]

    def get(self,request,*args,**kwargs):
        try:
            queryset = Categories.objects.all()
            response = CategoryListSerializer(queryset,many=True)
            return Response({"status":"success","response_code":status.HTTP_200_OK,"data":response.data})
        except Exception as e:
            message = str(e)
            create_log_db(request.path,message)
            return Response({"status":"failed","response_code":status.HTTP_500_INTERNAL_SERVER_ERROR,"message":message})
        
class EmployerDashboardView(generics.ListAPIView):
    permission_classes = [IsEmployer]
    queryset = Organization.objects.filter(is_active=True)
    serializer_class = EmployerDashboardSerializer

    def get(self,request,*args,**kwargs):
        try:
            org = self.queryset.filter(user_id=request.user).first()
            serializer = self.get_serializer(org)
            return Response({"status":"success","response_code":status.HTTP_200_OK,"data":serializer.data})
        except Exception as e:
            message = str(e)
            create_log_db(request.path,message)
            return Response({"status":"failed","response_code":status.HTTP_500_INTERNAL_SERVER_ERROR,"message":message})
        
class UserSettingsSaveView(APIView):
    permission_classes = [IsAuthenticated]
    serializer_class = UserSettingsSaveSerializer

    def post(self,request,*args,**kwargs):
        try:
            data = request.data
            user = request.user

            serializer = self.serializer_class(user,data=data,partial=True)
            serializer.is_valid(raise_exception=True)
            serializer.save()

            return Response({"status":"success","response_code":status.HTTP_200_OK,"message":"User preference saved successfully"})
        except Exception as e:
            message = str(e)
            create_log_db(request.path,message)
            return Response({"status":"failed","response_code":status.HTTP_500_INTERNAL_SERVER_ERROR,"message":message})
        
class JobFeaturesUpdateView(generics.RetrieveUpdateDestroyAPIView):
    permission_classes = [IsEmployer]
    serializer_class = JobFeaturesUpdateSerializer
    queryset = Jobs.objects.filter(is_active=True)

    def update(self,request,*args,**kwargs):
        try:
            job_status = request.data.get('job_status')
            job = self.queryset.filter(id=kwargs['pk']).first()
            if not job:
                raise Exception("Sorry, Job not found")
            if job_status:
                request.data["job_status"] = choice_from_label(job_status, Jobs.JOB_STATUS_CHOICES)
            super().update(request, *args, **kwargs)
            return Response({"status": "success","response_code": status.HTTP_200_OK,"message": "Job features updated successfully"})
        except Exception as e:
            message = str(e)
            create_log_db(request.path,message)
            return Response({"status":"failed","response_code":status.HTTP_500_INTERNAL_SERVER_ERROR,"message":message})
        
    def delete(self,request,**kwargs):
        try:
            instance = self.queryset.filter(id=kwargs['pk']).first()
            if not instance:
                raise Exception("Job does not exist")
            instance.is_active = False
            instance.is_deleted = True
            instance.job_status = 'deleted'
            instance.save(update_fields=['is_active','is_deleted','job_status'])
            return Response({"status": "success","response_code": status.HTTP_200_OK,"message": "Job deleted successfully"})
        except Exception as e:
            message = str(e)
            create_log_db(request.path,message)
            return Response({"status":"failed","response_code":status.HTTP_500_INTERNAL_SERVER_ERROR,"message":message})
        
class NotificationListView(generics.GenericAPIView):
    permission_classes = [IsAuthenticated]
    queryset = Notification.objects.all().order_by('-id')
    serializer_class = NotificationListSerializer

    def get(self, request, *args, **kwargs):
        try:
            user = request.user
            notification_type = request.query_params.get('type')
            
            filters = {"recipient":user}
            # self.queryset = self.queryset.filter(recipient=user)
            if notification_type:
                # self.queryset = self.queryset.filter(notification_type=notification_type)
                filters["notification_type"] = notification_type
            self.queryset = self.queryset.filter(**filters)
            # serializer = self.get_serializer(self.queryset, many=True)

            # Apply pagination manually
            page = self.paginate_queryset(self.queryset)
            if page is not None:
                serializer = self.get_serializer(page, many=True)
                paginated_response = self.get_paginated_response(serializer.data)
                paginated_data = paginated_response.data
            else:
                serializer = self.get_serializer(self.queryset, many=True)
                paginated_data = serializer.data

            self.queryset.update(is_read=True)
            return Response({"status":"success","response_code":status.HTTP_200_OK,"data":paginated_data})
        except Exception as e:
            message = str(e)
            create_log_db(request.path,message)
            return Response({"status":"failed","response_code":status.HTTP_500_INTERNAL_SERVER_ERROR,"error":message})
        
    def delete(self, request, *args, **kwargs):
        try:
            user = request.user
            notification_ids = request.data.get('notification_id',None)
            if notification_ids:  # delete only selected notifications
                deleted_count, _ = self.queryset.filter(recipient=user,id__in=notification_ids).delete()
                message = f"{deleted_count} selected notifications deleted successfully."
            else:
                deleted_count, _ = self.queryset.filter(recipient=user).delete()
                message = f"All ({deleted_count}) notifications deleted successfully."

            return Response({"status": "success","response_code": status.HTTP_200_OK,"message": message})
        except Exception as e:
            message = str(e)
            create_log_db(request.path, message)
            return Response({"status": "failed","response_code": status.HTTP_500_INTERNAL_SERVER_ERROR,"error": message})
        
class NotificationCountView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, *args, **kwargs):
        try:
            user = request.user
            unread_count = Notification.objects.filter(recipient=user, is_read=False).count()
            return Response({"status": "success","response_code": status.HTTP_200_OK,"unread_count": unread_count})
        except Exception as e:
            message = str(e)
            create_log_db(request.path, message)
            return Response({"status": "failed","response_code": status.HTTP_500_INTERNAL_SERVER_ERROR,"error": message})
        
class Applicantdetails(generics.ListAPIView):
    queryset = AppliedJobs.objects.filter(is_active=True).order_by('-id')
    permission_classes = [IsEmployer]
    serializer_class = ApplicantDetailsSerializer

    def get(self, request, *args, **kwargs):
        try:
            org = Organization.objects.filter(user_id=request.user, is_active=True).first()
            self.queryset = self.queryset.filter(job_id__org_id=org,job_id__is_active=True,job_id__is_draft=False,user_id__is_active=True,user_id__is_deleted=False).select_related("user_id", "job_id__org_id")

            name = request.query_params.get('name')
            job_type = request.query_params.get('job_type')
            posted_jobs = request.query_params.get('posted_jobs')
            job_status = request.query_params.get('job_status')
            start_date = request.query_params.get('start_date')
            end_date = request.query_params.get('end_date')

            if name:
                self.queryset = self.queryset.filter(Q(user_id__first_name__icontains=name) | Q(job_id__name__icontains=name) | Q(user_id__profile__address_id__city__icontains=name) | Q(user_id__profile__address_id__country__icontains=name) | Q(user_id__profile__address_id__state__icontains=name))   

            if job_type:
                self.queryset = self.queryset.filter(job_id__job_type__icontains=job_type)

            if posted_jobs:
                self.queryset = self.queryset.filter(job_id__name__icontains=posted_jobs) 

            if job_status:
                self.queryset = self.queryset.filter(job_id__job_status__icontains=job_status)

            start_dt = timezone.make_aware(datetime.strptime(start_date, "%Y-%m-%d")) if start_date else None
            # add 1 day to end_date so it includes the entire end day
            end_dt = timezone.make_aware(datetime.strptime(end_date, "%Y-%m-%d")) + timedelta(days=1) if end_date else None    

            if start_dt and end_dt:
                self.queryset = self.queryset.filter(created_at__range=[start_dt, end_dt])
            if start_dt:
                self.queryset = self.queryset.filter(created_at__gte=start_dt)
            if end_dt:
                self.queryset = self.queryset.filter(created_at__lte=end_dt)

            response = super().get(request, **kwargs)
            return Response({"status":"success","response_code":status.HTTP_200_OK,"data":response.data})
        except Exception as e:
            message = str(e)
            create_log_db(request.path, message)
            return Response({"status": "failed","response_code": status.HTTP_500_INTERNAL_SERVER_ERROR,"error": message})
        
class JobDropdownList(generics.ListAPIView):
    permission_classes = [IsAuthenticated]
    queryset = Jobs.objects.filter(is_active=True).only('id', 'name').order_by('name').values('id','name')
    serializer_class = JobDropdownSerializer

    def get(self,request,*args,**kwargs):
        org = Organization.objects.filter(user_id=request.user,is_active=True).first()
        self.queryset = self.queryset.filter(org_id=org)
        response = super().get(request, **kwargs)
        return Response({"status":"success","response_code":status.HTTP_200_OK,"data":response.data})

class AllCandidateListView(generics.ListAPIView):
    permission_classes = [IsEmployer]
    queryset = Profile.objects.filter(is_active=True).only('id', 'name', 'gender', 'profile_pic', 'meta_data').prefetch_related('skill_id').select_related('').order_by('-created_at')
    serializer_class = CandidateListSerializer

    def get(self,request, *args, **kwargs):
        try:
            self.queryset = self.queryset.filter(completion_percentage__gte=80)
            employment_type = request.query_params.get('type')
            name = request.query_params.get('name')
            open_to = request.query_params.get('open_to')
            experience = request.query_params.get('experience')


            if open_to:
                self.queryset = self.queryset.filter(open_to__icontains=open_to)
            if employment_type:
                self.queryset = self.queryset.filter(meta_data__looking_for_new_role__employment_type__iexact=employment_type) 
            if name:
                self.queryset = self.queryset.filter(Q(name__icontains=name) | Q(meta_data__looking_for_new_role__job_title__icontains=name) | Q(address_id__city__icontains=name) | Q(address_id__country__icontains=name) | Q(address_id__state__icontains=name)) 
            if experience:
                self.queryset = self.queryset.filter(meta_data__looking_for_new_role__experience__gte=experience)

            response = super().get(request,*args,**kwargs)
            return Response({"status":"success","response_code": status.HTTP_200_OK, "data": response.data})
        except Exception as e:
            message = str(e)
            create_log_db(request.path, message)
            return Response({"status":"failed","response_code": status.HTTP_500_INTERNAL_SERVER_ERROR,"error": message})
        
class JobApplicantsList(generics.ListAPIView):
    serializer_class = ApplicantDetailsSerializer
    permission_classes = [IsEmployer]

    def get_queryset(self):
        # users = CustomUser.objects.filter(id="5").first()
        # print(f"users: {users}")

        org = Organization.objects.filter(user_id=self.request.user, is_active=True).first()
        queryset = AppliedJobs.objects.filter(
            job_id__org_id=org,
            is_active=True
        ).select_related('user_id','job_id','user_id__profile','user_id__profile__address_id').prefetch_related('user_id__profile__skill_id').order_by('-created_at')

        request = self.request
        job_id = request.data.get('job_id') or request.query_params.get('job_id')
        location = request.data.get('location') or request.query_params.get('location')
        skills = request.data.get('skills') or request.query_params.get('skills')
        experience = request.data.get('experience') or request.query_params.get('experience')

        if job_id:
            queryset = queryset.filter(job_id=job_id,is_active=True,user_id__is_active=True,user_id__is_deleted=False)

        if location:
            queryset = queryset.filter(Q(user_id__profile__address_id__city__icontains=location) | Q(user_id__profile__address_id__state__icontains=location) | Q(user_id__profile__address_id__country__icontains=location))

        if skills:
            queryset = queryset.filter(user_id__profile__skill_id__skills_name__icontains=skills).distinct()

        # if experience:
        #     queryset = queryset.annotate(
        #         exp_num=Func(
        #             F("user_id__profile__meta_data"),
        #             function="CAST",
        #             template=(
        #                 "CAST(COALESCE(NULLIF((%(expressions)s #>> "
        #                 "'{looking_for_new_role,experience}'), ''), '0') AS INTEGER)"
        #             ),
        #             output_field=IntegerField(),
        #         )
        #     ).filter(exp_num__gte=experience)
        if experience:
            queryset = queryset.filter(user_id__profile__meta_data__looking_for_new_role__experience__gte=experience)

        return queryset
    
    def get(self, request, *args, **kwargs):
        try:
            response = super().get(request, *args, **kwargs)
            return Response({"status":"success","response_code":status.HTTP_200_OK,"data":response.data})
        except Exception as e:
            create_log_db(request.path, str(e))
            return Response({"status":"failed","response_code":status.HTTP_500_INTERNAL_SERVER_ERROR,"error":str(e)})
    


#----------------------------------v2--------------------------------------------------


class AllCandidateListViewV2(generics.ListAPIView):
    permission_classes = [IsEmployer]
    queryset = Profile.objects.filter(is_active=True).select_related('user_id').prefetch_related('skill_id').only('id', 'user_id','name', 'gender', 'profile_pic','open_to','meta_data').order_by('-created_at')
    serializer_class = CandidateListSerializerTest

    def post(self,request, *args, **kwargs):
        try:
            self.queryset = self.queryset.filter(completion_percentage__gte=80)
            
            employment_type = request.data.get('type')
            name = request.data.get('name')
            open_to = request.data.get('open_to')
            experience = request.data.get('experience')


            if open_to:
                self.queryset = self.queryset.filter(open_to__icontains=open_to)
            if employment_type:
                self.queryset = self.queryset.filter(meta_data__looking_for_new_role__employment_type__iexact=employment_type) 
            if name:
                self.queryset = self.queryset.filter(
                    Q(name__icontains=name) |
                    Q(meta_data__looking_for_new_role__job_title__icontains=name) | 
                    Q(address_id__city__icontains=name) | 
                    Q(address_id__country__icontains=name) | 
                    Q(address_id__state__icontains=name)
                    ) 
            
            if experience:
                if experience == '10':
                    self.queryset.filter(meta_data__looking_for_new_role__experience__gte=10)
                else:
                    
                    start,end = experience.split("-")
                    start = int(start)
                    end = int(end)

                    self.queryset = self.queryset.filter(
                    meta_data__looking_for_new_role__experience__gte=start,
                    meta_data__looking_for_new_role__experience__lte=end
                    )

            response = super().get(request,*args,**kwargs)
            
            return Response({"status":"success","response_code": status.HTTP_200_OK, "data": response.data})
        except Exception as e:
            message = str(e)
            create_log_db(request.path, message)
            return Response({"status":"failed","response_code": status.HTTP_500_INTERNAL_SERVER_ERROR,"error": message})
   
    

class InterviewScheduleCreateView(generics.CreateAPIView):
    permission_classes = [IsEmployer]
    queryset = InterviewSchedule.objects.all()
    serializer_class = InterviewScheduleSerializer

    MANDATORY_FIELDS = {
        "phone": [
            "interview_type","interview_date",
            "interview_time","contact_person_name",
            "contact_person_role"
        ],
        "video": [
            "interview_type","interview_date",
            "interview_time","contact_person_name","contact_person_role",
            "meeting_link"
        ],
        "in_person": [
            "interview_type","interview_date",
            "interview_time","contact_person_name","contact_person_role",
            "office_address"
              ],
        }

    def get(self,request,*args,**kwargs):
        interview_type = get_choices(InterviewSchedule.INTERVIEW_TYPES)
        data = {"interview_type":interview_type}
        interview_id = request.query_params.get("id")

        if interview_id: # for showing data in the time of edit.
            instance = InterviewSchedule.objects.filter(id=interview_id,job__org_id__user_id=request.user).select_related("user", "job").first()
            serializer_data = InterviewScheduleSerializer(instance).data
            data["interview"] = serializer_data
        return Response({"status": "success","response_code": status.HTTP_200_OK,"data": data})
    
              
    def create(self, request, *args, **kwargs):
        try:
            data = request.data
            interview_id = data.get("id")

            interview_type = data.get("interview_type")

            interview_type = choice_label(interview_type,InterviewSchedule.INTERVIEW_TYPES)
            if not interview_type:
                raise Exception(
                    "sorry, interview type is invalid")
            data['interview_type'] = interview_type
            missing_fields = validate_mandatory_fields(data, self.MANDATORY_FIELDS[interview_type])
    

            if missing_fields:
                return Response({
                    "status": "failed",
                    "response_code": 400,
                    "message": f"Please enter: {', '.join(missing_fields)}"
                })
            
            # Wrap database operations in atomic transaction
            with transaction.atomic():
                if interview_id:
                    instance=InterviewSchedule.objects.filter(id=interview_id).first()
                    if not instance:
                        return Response({
                            "status": "failed",
                            "response_code": 404,
                            "message": "Interview not found"
                        })
                      
                    serializer = self.get_serializer(instance,data=data,partial=True) # allow partial updates
                    serializer.is_valid(raise_exception=True)
                    serializer.save()
                    return Response({
                        "status": "success",
                        "response_code": 200,
                        "data": serializer.data
                    })
                
                else:
                    serializer = self.get_serializer(data=data)
                    serializer.is_valid(raise_exception=True)
                    serializer.save()

                return Response({
                    "status": "success",
                    "message": "Interview scheduled successfully",
                    "response_code": 201,
                        
                    })
        
        except Exception as e:
            return Response({
                "status": "failed",
                "response_code": 500,
                "error": str(e)
            })

class JobCandidateMatchView(generics.ListAPIView):
    permission_classes = [IsEmployer]
    serializer_class = JobCandidateMatchSerializer

    def calculate_score(self, candidate, job):
        score = 0
        details = {}
        
        # 1. Skills Match (30%)
        job_skills = set(s.skills_name.lower() for s in job.skills_id.all())
        candidate_skills = set(s.skills_name.lower() for s in candidate.skill_id.all())
        
        if job_skills:
            intersection = job_skills.intersection(candidate_skills)
            skill_score = (len(intersection) / len(job_skills)) * 30
            score += skill_score
            details['skills_match'] = f"{len(intersection)}/{len(job_skills)}"
        else:
            score += 30 
            details['skills_match'] = "N/A"

        # 2. Experience Match (25%)
        # Extract experience years from metadata or experience relation
        candidate_exp_years = 0
        try:
            # Try to get integer from metadata first
            candidate_exp_years = int(candidate.meta_data.get('looking_for_new_role', {}).get('experience', 0))
        except:
             # Fallback to calculating from distinct experience entries
             pass
        
        required_min = int(job.required_from_experience) if job.required_from_experience else 0
        required_max = int(job.required_to_experience) if job.required_to_experience else 100
        
        if required_min <= candidate_exp_years <= required_max:
             score += 25
             details['experience_match'] = "Yes"
        else:
             # Partial credit?
            dist = min(abs(candidate_exp_years - required_min), abs(candidate_exp_years - required_max))
            if dist <= 2: # close match
                score += 10
                details['experience_match'] = "Close"
            else:
                details['experience_match'] = "No"

        # 3. Education Match (15%)
        job_edu = (job.education_level or "").lower()
        
        # Define hierarchy
        edu_hierarchy = {
            'sslc': 1,
            '+2': 2,
            'diploma': 2, 
            'ug': 3,
            'pg': 4,
            'other': 0
        }
        
        if job_edu:
            job_rank = edu_hierarchy.get(job_edu, 0)
            candidate_edus = candidate.education_qualification.all()
            max_cand_rank = 0
            has_exact = False
            
            for edu in candidate_edus:
                 q = (edu.qualification or "").lower()
                 rank = edu_hierarchy.get(q, 0)
                 if rank > max_cand_rank:
                     max_cand_rank = rank
                 if q == job_edu:
                     has_exact = True
            
            if has_exact or max_cand_rank >= job_rank:
                score += 15
                details['education_match'] = "Yes"
            elif max_cand_rank > 0 and max_cand_rank >= job_rank - 1:
                # One step below (e.g. required PG, has UG) - partial?
                score += 5
                details['education_match'] = "Partial"
            else:
                details['education_match'] = "No"
        else:
            score += 15 # No education req
            details['education_match'] = "N/A"


        # 4. Location Match (10%)
        job_loc = (job.location or "").lower()
        cand_loc = ""
        if candidate.address_id:
             cand_loc = f"{candidate.address_id.city} {candidate.address_id.state} {candidate.address_id.country}".lower()
        
        if job_loc and job_loc in cand_loc:
             score += 10
             details['location_match'] = "Yes"
        else:
             details['location_match'] = "No"

        # 5. Profile Completeness (10%)
        score += (float(candidate.completion_percentage) / 100) * 10
        details['profile_completeness'] = f"{candidate.completion_percentage}%"

        # 6. Text Match (10%) - Simple Jaccard on About Me/Description
        job_text = set((job.description or "").lower().split())
        cand_text = set((candidate.about_me or "").lower().split())
        if job_text:
             intersection = job_text.intersection(cand_text)
             union = job_text.union(cand_text)
             if union:
                 text_score = (len(intersection) / len(union)) * 10
                 score += text_score
        
        return round(score, 2), details

    def get(self, request, *args, **kwargs):
        try:
            job_id = kwargs.get('job_id')
            if not job_id:
                 return Response({"status":"failed", "response_code": status.HTTP_400_BAD_REQUEST, "error": "Job ID is required"})

            job = Jobs.objects.get(id=job_id)
            
            # Get user IDs of candidates who have already applied to this job
            applied_user_ids = AppliedJobs.objects.filter(
                job_id=job_id,
                is_active=True
            ).values_list('user_id', flat=True)
            
            # Pre-filter candidates to avoid scoring everyone
            # E.g. Require at least one matching skill or just Active candidates
            # Exclude candidates who have already applied
            candidates = Profile.objects.filter(
                is_active=True,
                completion_percentage__gte=80
            ).exclude(
                user_id__in=applied_user_ids
            ).select_related('address_id').prefetch_related('skill_id', 'education_qualification')
            
            # Apply Experience Filter
            experience = request.query_params.get('experience')
            if experience:
                if experience == '10':
                    candidates = candidates.filter(meta_data__looking_for_new_role__experience__gte=10)
                else:
                    try:
                        start, end = experience.split("-")
                        start = int(start)
                        end = int(end)
                        candidates = candidates.filter(
                            meta_data__looking_for_new_role__experience__gte=start,
                            meta_data__looking_for_new_role__experience__lte=end
                        )
                    except ValueError:
                         pass # Ignore invalid format

            scored_candidates = []
            for cand in candidates:
                score, details = self.calculate_score(cand, job)
                if score > 0: # Only show candidates with some match
                    cand.match_score = score
                    cand.match_details = details
                    scored_candidates.append(cand)
            
            # Sort by score descending
            scored_candidates.sort(key=lambda x: x.match_score, reverse=True)
            self.queryset = scored_candidates
            serializer = super().get(request,*args,**kwargs)
            return Response({"status":"success", "response_code": status.HTTP_200_OK, "data": serializer.data})

        except Jobs.DoesNotExist:
            return Response({"status":"failed", "response_code": status.HTTP_404_NOT_FOUND, "error": "Job not found"})
        except Exception as e:
            create_log_db(request.path, str(e))
            return Response({"status":"failed", "response_code": status.HTTP_500_INTERNAL_SERVER_ERROR, "error": str(e)})




# class ShortlistOrRejectedAPIView(generics.GenericAPIView):
#     permission_classes = [IsEmployer]
#     serializer_class = ShortlistRejectSerializer
#     queryset = AppliedJobs.objects.filter(is_active=True)  # priventing Swagger error

#     def post(self, request, pk):
#         try:
#             data = request.data
#             new_status =  choice_label(data['status'],AppliedJobs.STATUS_CHOICES)
        
#             user = get_object_or_404(CustomUser, id=pk)

#             updated = AppliedJobs.objects.filter(
#                 user_id=user,
#                 job_id=request.data['job_id'],
#                 job_id__org_id__user_id=request.user
#             ).first()

#             if not applied_job:
#                 return Response({
#                     "status": "failed",
#                     "response_code": 400,
#                     "message": "No application found"
#                 })

#             # Use the helper function to update status and track history
#             applied_job.add_status_change(new_status)
#             applied_job.save()

#             return Response({
#                 "status": "success",
#                 "response_code": 200,
#                 "message": f"Candidate {new_status} successfully"
#             })

#         except Exception as e:
#             message = str(e)
#             create_log_db(request.path, message)
#             return Response({
#                 "status": "failed",
#                 "response_code": status.HTTP_500_INTERNAL_SERVER_ERROR,
#                 "error": message
#             })


class ShortlistOrRejectedAPIView(APIView):
    permission_classes = [IsEmployer]

    STATUS_NOTIFICATION_MESSAGES = {
        "interviewscheduled":"Interview Scheduled successfully: {job}",
        "shortlisted": "You have been shortlisted for the job: {job}",
        "rejected": "We regret to inform you that you were not selected for the job: {job}",
        "hired": "Congratulations! You have been hired for the job: {job}",
    }

    def post(self, request, pk):
        try:
            data = request.data

            if 'status' not in data or 'job_id' not in data:
                return Response({
                    "status": "failed",
                    "response_code": 400,
                    "message": "status and job id are required"
                })

            new_status = choice_label(data['status'], AppliedJobs.STATUS_CHOICES)

            candidate = get_object_or_404(CustomUser, id=pk)
            with transaction.atomic():
                applied_job = AppliedJobs.objects.filter(
                    user_id=candidate,
                    job_id=data['job_id'],
                    job_id__org_id__user_id=request.user,
                    is_active=True
                ).first()

                if not applied_job:
                    return Response({
                        "status": "failed",
                        "response_code": 400,
                        "message": "No application found"
                    })
                reason = {}
                if new_status == "rejected":
                    rejected_data = data.get("reject_feedback", {})

                    reason["reject_feedback"] = {
                        "selected_reasons": rejected_data.get("selected_reasons", []),
                        "additional_note":rejected_data.get("additional_note"),
                        "share_with_candidate": rejected_data.get("share_with_candidate", False)
                    }
                if new_status == "hired":
                    hired_data = data.get("hire_feedback", {})
                    reason["hire_feedback"] = {
                        "selected_reasons": hired_data.get("selected_reasons", []),
                        "additional_note": hired_data.get("additional_note"),
                        "share_with_candidate": hired_data.get("share_with_candidate", False)
                    }

                applied_job.add_status_change(
                    new_status=new_status,
                    reason=reason if reason else None
                    )
                applied_job.save()

                Notification.objects.create(
                    recipient=candidate,
                    sender=request.user,
                    notification_type="application_status",
                    job=applied_job.job_id,
                    message=self.STATUS_NOTIFICATION_MESSAGES[new_status].format(
                        job=applied_job.job_id.name
                    )
                )
                return Response({
                    "status": "success",
                    "response_code": 200,
                    "message": f"Candidate {new_status} successfully",
                    "data": {
                        "candidate_id": candidate.id,
                        "job_id": applied_job.job_id.id,
                        "application_status": new_status
                    }
                })

        except Exception as e:
            create_log_db(request.path, str(e))
            return Response({
                "status": "failed",
                "response_code": status.HTTP_500_INTERNAL_SERVER_ERROR,
                "error": str(e)
            })  



class InterviewScheduleList(generics.ListAPIView):
    permission_classes = [IsEmployer]
    serializer_class = InterviewScheduleListSerializer
    queryset = InterviewSchedule.objects.select_related("user","job",).prefetch_related("job__applied_job").order_by("interview_date","interview_time")
    

    def post(self,request, *args, **kwargs):
        try:
            interview_type = self.request.data.get("interview_type")
            from_date = self.request.data.get("from_date")
            to_date = self.request.data.get("to_date")
            interview_status = self.request.data.get("interview_status")
            name = self.request.data.get("name")
            posted_jobs = self.request.data.get("posted_jobs")

            # user = CustomUser.objects.filter(id="5").first()
            # print(f"user {user}")
            
            # self.queryset = self.queryset.filter(job__org_id__user_id=user) 
            self.queryset = self.queryset.filter(job__org_id__user_id=request.user) 
            #handle error! Any employer could see interview schedules of ALL employers

            if name:
                self.queryset = self.queryset.filter(
                    Q(user__first_name__icontains=name)|Q(job__name__icontains=name)
                    )
                
            if posted_jobs:
                self.queryset = self.queryset.filter(job__name__icontains=posted_jobs)

            if interview_status:
                interview_status = choice_label(interview_status,InterviewSchedule.INTERVIEW_STATUS)
            
                self.queryset = self.queryset.filter(interview_status=interview_status)
            
            if interview_type:
                interview_type = choice_label(interview_type,InterviewSchedule.INTERVIEW_TYPES)
                self.queryset = self.queryset.filter(interview_type=interview_type)

            if from_date:
                from_date = datetime.strptime(from_date, "%Y-%m-%d").date()
            if to_date:    
                to_date = datetime.strptime(to_date, "%Y-%m-%d").date()
            

            if from_date and to_date:
                if from_date > to_date:
                    from_date, to_date = to_date, from_date
                self.queryset = self.queryset.filter(
                    interview_date__range=(from_date, to_date)
                )
            elif from_date:
                self.queryset = self.queryset.filter(
                    interview_date__gte=from_date
                )
            elif to_date:
                self.queryset = self.queryset.filter(
                    interview_date__lte=to_date
                )
        
        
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



class EmployerInterviewStatusUpdate(generics.GenericAPIView):
    permission_classes = [IsEmployer]
    queryset = InterviewSchedule.objects.all()
    serializer_class = InterviewStatusSeralizer


    EMPLOYER_STATUS_FLOW = {
    "confirmed": [
        "completed",
        "interview_cancelled",
        "pending",
    ],
    "reschedule_requested": [
        "rescheduled",
        "interview_cancelled",
        "request_cancelled",
    ],
    "pending": [
        "rescheduled",
        "interview_cancelled",
    ],
    "rescheduled_confirmed": [
        "completed",
        "interview_cancelled",
        "rescheduled",
        ],
    "rescheduled": [
        "completed",
        "interview_cancelled",
        ],
    }

    def post(self, request,*args,**kwargs):
        try:
            data = request.data
            print(f"datat : {data}")
            interview_id = kwargs["pk"]
            

            serializer = InterviewStatusSeralizer(data=data)
            serializer.is_valid(raise_exception=True)


            interview_status = serializer.validated_data.get("interview_status")
            job_id = serializer.validated_data.get("job_id")

            if not interview_status:
                return Response({
                    "status": "failed",
                    "response_code": 400,
                    "message": "interview status is required"
                })
            
            interview = InterviewSchedule.objects.filter(id=interview_id).first()

            if not interview:
                return Response({
                    "status": "failed",
                    "response_code": 404,
                    "message": "Interview not found"
                })
            # DEBUG: Check the job and organization structure
            
            if interview.job.org_id.user_id != request.user:
                return Response({
                    "status": "failed",
                    "response_code": 403,
                    "message": "You are not allowed to update this interview"
                })
            

            if job_id and interview.job_id != job_id:
                return Response({
                    "status": "failed",
                    "response_code": 400,
                    "message": "job id does not match interview"
                })
            
            current_status = interview.interview_status
           

            allowed_statuses = self.EMPLOYER_STATUS_FLOW.get(current_status,[])
            if interview_status not in allowed_statuses:
                return Response({
                    "status": "failed",
                    "response_code": 400,
                    "message": (
                        f"Employer cannot change status from "
                        f"{current_status} to {interview_status}"
                    )
                })
            
            interview.interview_status = interview_status
            
            interview.save()
            return Response({
                "status": "success",
                "response_code": 200,
                "message": f"Status updated to {interview_status}"
            })

        except Exception as e:
            message = str(e)
            create_log_db(request.path, message)
            return Response({
                "status": "failed",
                "response_code": status.HTTP_500_INTERNAL_SERVER_ERROR,
                "error": message
            })   

class HiredCandidateList(generics.ListAPIView):
   # permission_classes = [IsEmployer]
    queryset = AppliedJobs.objects.filter(is_active=True,status="hired").order_by('-id')
    serializer_class = HiredCandidateSerializer

    def get(self, request, *args, **kwargs):
         return Response({"status":"failed","response_code":status.HTTP_400_BAD_REQUEST, "message":"sorry, get method not using here try post method"})

    def post(self, request, *args, **kwargs):
        try:
            data = request.data
            context = data.get("context")
            job_type = data.get("job_type")
            status = data.get("status")
            start_date = data.get('start_date')
            end_date = data.get('end_date')

            user = CustomUser.objects.filter(id="5").first()
            org = Organization.objects.filter(user_id=user, is_active=True).first()
            # org = Organization.objects.filter(user_id=request.user, is_active=True).first()
            self.queryset = self.queryset.filter(job_id__org_id=org,job_id__is_active=True,job_id__is_draft=False,user_id__is_active=True,user_id__is_deleted=False).select_related("user_id", "job_id__org_id")

            if context:
                self.queryset = self.queryset.filter(Q(job_id__name__icontains=context) | Q(user_id__first_name__icontains=context) | Q(user_id__email__icontains=context))
            if job_type:
                self.queryset = self.queryset.filter(job_id__job_type=job_type)
            if status:
                self.queryset = self.queryset.filter(status=status)

            start_dt = timezone.make_aware(datetime.strptime(start_date, "%Y-%m-%d")) if start_date else None
            # add 1 day to end_date so it includes the entire end day
            end_dt = timezone.make_aware(datetime.strptime(end_date, "%Y-%m-%d")) + timedelta(days=1) if end_date else None    

            if start_dt and end_dt:
                self.queryset = self.queryset.filter(applied_at__range=[start_dt, end_dt])
            if start_dt:
                self.queryset = self.queryset.filter(applied_at__gte=start_dt)
            if end_dt:
                self.queryset = self.queryset.filter(applied_at__lte=end_dt)

            response = super().get(request,*args,**kwargs)
            return Response({"status":"success","response_code":200,"message":"success","data":response.data})

        except Exception as e:
            message = str(e)
            create_log_db(request.path, message)
            return Response({"status": "failed","response_code": status.HTTP_500_INTERNAL_SERVER_ERROR,"error": message})

class HiredDetailView(generics.ListAPIView):
    permission_classes = [IsEmployer]
    queryset = AppliedJobs.objects.filter(is_active=True)
    serializer_class = HiredDetailSerializer

    def get(self,request,*args,**kwargs):
        try:
            start_date = request.query_params.get('start_date')
            end_date = request.query_params.get('end_date')
            # Filter queryset by the logged-in employer's organization
            queryset = self.queryset.filter(
                job_id__org_id__user_id=request.user,
                job_id__is_active=True,
                job_id__is_draft=False,
                user_id__is_active=True,
                user_id__is_deleted=False
            )

            start_dt = timezone.make_aware(datetime.strptime(start_date, "%Y-%m-%d")) if start_date else None
            # add 1 day to end_date so it includes the entire end day
            end_dt = timezone.make_aware(datetime.strptime(end_date, "%Y-%m-%d")) + timedelta(days=1) if end_date else None    

            if start_dt and end_dt:
                queryset = queryset.filter(applied_at__range=[start_dt, end_dt])
            if start_dt:
                queryset = queryset.filter(applied_at__gte=start_dt)
            if end_dt:
                queryset = queryset.filter(applied_at__lte=end_dt)
            
            # Pass the queryset directly to the serializer
            serializer = HiredDetailSerializer(queryset)
            
            return Response({"status":"success","response_code":status.HTTP_200_OK,"data":serializer.data})
        except Exception as e:
            message = str(e)
            create_log_db(request.path,message)
            return Response({"status":"failed","response_code":status.HTTP_500_INTERNAL_SERVER_ERROR,"message":message})

from django.db.models import Prefetch

# class JobBreakdownListView(generics.ListAPIView):
#     #permission_classes = [IsEmployer]
#     queryset = Jobs.objects.filter(is_active=True, is_draft=False).order_by('-id')
#     serializer_class = JobBreakdownSerializer

#     def get(self,request,*args,**kwargs):
#         try:
#             # Get the employer's organization
#             user = CustomUser.objects.filter(id='5').first()
#             org = Organization.objects.filter(user_id=user, is_active=True).first()
            
#             # Filter jobs by organization and only include jobs with at least one active applicant
#             self.queryset = self.queryset.filter(
#                 org_id=org
#             ).annotate(
#                 applicant_count=Count(
#                     'applied_job',
#                     filter=Q(
#                 applied_job__is_active=True,
#                 applied_job__user_id__is_active=True,
#                 applied_job__user_id__is_deleted=False
#             ),
#             distinct=True
            
#                 )
#             ).filter(
#                 applicant_count__gt=0  # Only jobs with at least 1 applicant
#             ).prefetch_related(
#                 Prefetch(
#                     "applied_job",
#                     queryset=AppliedJobs.objects.select_related("user_id")
#                 )
#             )
            
#             response = super().get(request,*args,**kwargs)
#             return Response({"status":"success","response_code":200,"message":"success","data":response.data})
#         except Exception as e:
#             message = str(e)
#             create_log_db(request.path,message)
#             return Response({"status":"failed","response_code":status.HTTP_500_INTERNAL_SERVER_ERROR,"message":message})
     



class JobBreakdownListView(generics.ListAPIView):
    #permission_classes = [IsEmployer]
    # queryset = Jobs.objects.filter(is_active=True, is_draft=False).order_by('-id')
    serializer_class = JobBreakdownSerializer

    def get_queryset(self):
    
        # Get the employer's organization
        user = CustomUser.objects.filter(id='5').first()
        org = Organization.objects.filter(user_id=user, is_active=True).first()    
        # Filter jobs by organization and only include jobs with at least one active applicant


        return (
            Jobs.objects.filter(
                is_active = True,
                is_draft = False,
                org_id = org
            )
            .annotate(
                total_candidates=Count(
                    "applied_job",
                    filter=Q(
                        applied_job__is_active=True,
                        applied_job__user_id__is_active=True,
                        applied_job__user_id__is_deleted=False
                    ),
                    distinct=True
                    ),
                hired_candidates=Count(
                    "applied_job",
                    filter=Q(
                        applied_job__status="hired",
                        applied_job__is_active=True,
                        applied_job__user_id__is_active=True,
                        applied_job__user_id__is_deleted=False
                        ),
                        distinct=True
                    )
                )
                .filter(total_candidates__gt=0)
                .order_by("-id")
            )
    
    def list(self, request, *args, **kwargs):
        try:
            response = super().list(request, *args, **kwargs)
            data = response.data
            status_code = status.HTTP_200_OK
            message = "success"
        except Exception as e:
            message = str(e)
            create_log_db(request.path, message)
            data = None
            status_code = status.HTTP_500_INTERNAL_SERVER_ERROR

        return Response(
            {
                "status": "success" if status_code == 200 else "failed",
                "response_code": status_code,
                "message": message,
                "data": data,
            },
            status=status_code
        )

class interviewStatusList(APIView):
    permission_classes = [IsAuthenticated]

    def get(self,request,*args,**kwargs):
        interview_type = get_choices(InterviewSchedule.INTERVIEW_TYPES)
        interview_status = get_choices(InterviewSchedule.INTERVIEW_STATUS)
        data = {
            "interview_status":interview_status,
            "interview_type":interview_type
                }
        return Response({
            "status":"success",
            "status_code":200,
            "data":data
        })

class ReadCandidateDopeResult(APIView):
    permission_classes = [IsEmployer]

    def get(self,request,pk):
        try:
            user = get_object_or_404(CustomUser,id=pk)
            profile = Profile.objects.select_related('user_id', 'address_id').filter(user_id=user.id).first()
            dope_data = profile.meta_data.get('dope_data', {}) if profile.meta_data else {}
            return Response({"status":"success","status_code":200,"data":dope_data})
        except Exception as e:
            message = str(e)
            create_log_db(request.path,message)
            return Response({"status":"failed","response_code":status.HTTP_500_INTERNAL_SERVER_ERROR,"message":message})
            