from rest_framework import serializers
from .models import *
from customer.models import *
from datetime import date
from .dependencies import create_or_get_objects
from customer.dependencies import choice_from_label,validate_mandatory_fields_in_patch,choice_label
from .pagination import ApplicantPagination
from customer.serializers import SkillSerializer
from customer.dependencies import *
from .models import InterviewSchedule, Jobs
from django.db.models import Count, Q



class JobPostSerializer(serializers.ModelSerializer):
    duties = serializers.CharField(max_length=500,required=False,allow_blank=True)
    skills = serializers.ListField(child=serializers.DictField(child=serializers.CharField(allow_null=True)),allow_empty=True,required=False)
    tags = serializers.ListField(child=serializers.DictField(child=serializers.CharField(allow_null=True)),allow_empty=True,required=False)
    languages = serializers.ListField(child=serializers.DictField(child=serializers.CharField(allow_null=True)),allow_empty=True,required=False)
    expected_start_date = serializers.DateField(required=False, allow_null=True)
    deadline = serializers.DateField(required=False, allow_null=True)

    class Meta:
        model = Jobs
        fields = ['name','description','job_type','location','categories_id','skills','duties','tags','shift','expected_start_date','deadline','min_salary','max_salary','willing_to_relocate','work_mode','enable_chat','required_from_experience','required_to_experience','is_draft','education_level','languages','country','state','dope_test']

    def to_internal_value(self, data):
        # Convert "" to None before DRF field parsing
        for field in ["expected_start_date", "deadline","min_salary","max_salary"]:
            if field in data and data[field] == "":
                data[field] = None
        return super().to_internal_value(data)

    def validate(self, data):
        """
        Handles all cross-field validation.
        """     
        today = timezone.localdate()

        is_draft = data.get("is_draft", False)

        # Skip strict validation for drafts
        if is_draft:
            # Only perform minimal field cleanup (e.g., choice conversions if present)
            if data.get('job_type'):
                data['job_type'] = choice_from_label(data['job_type'], Jobs.JOB_TYPE_CHOICES)
            if data.get('work_mode'):
                data['work_mode'] = choice_from_label(data['work_mode'], Jobs.WORK_MODE_CHOICES)
            if data.get('shift'):
                data['shift'] = choice_from_label(data['shift'], Jobs.SHIFT_CHOICES)
            if data.get('education_level'):
                data['education_level'] = choice_from_label(data['education_level'], Jobs.EDUCATION_LEVEL_CHOICES)
            return data

        if data.get('min_salary') is not None and data.get('max_salary') is not None:
            if data['min_salary'] > data['max_salary']:
                raise Exception("Minimum salary should be less than maximum salary.")
        
        if data.get('required_from_experience') is not None and data.get('required_to_experience') is not None:
            if int(data['required_from_experience']) > int(data['required_to_experience']):
                raise Exception("Required from experience should be less than required to experience")

        if data.get('expected_start_date') is not None:
            if data['expected_start_date'] < today:
                raise Exception("Expected start date must be today or in the future.")
        
        if data.get('deadline') is not None:
            if data['deadline'] < today:
                raise Exception("The application deadline must be today or in the future.")
        
        if data.get('deadline') is not None and data.get('expected_start_date') is not None:
            if data['deadline'] >= data['expected_start_date']:
                raise Exception("The deadline cannot be equal or after the expected start date")
        
        # Now, call the utility function for each choice field within the main validate() method
        data['job_type'] = choice_from_label(data['job_type'], Jobs.JOB_TYPE_CHOICES)
        data['work_mode'] = choice_from_label(data['work_mode'], Jobs.WORK_MODE_CHOICES)
        data['shift'] = choice_from_label(data['shift'], Jobs.SHIFT_CHOICES)
        if 'education_level' in data:
            data['education_level'] = choice_from_label(data['education_level'], Jobs.EDUCATION_LEVEL_CHOICES)
            
        return data
    
class SkillsSerializer(serializers.ModelSerializer):
    class Meta:
        model = Skills
        fields = '__all__'

    def create(self, validated_data):
        request = self.context.get('request')
        domain = request.get_host() if request else 'unknown'
        subdomain = domain.split('.')[0] if domain else 'unknown'
        validated_data['uid'] = f"{subdomain}_S_{uuid.uuid4().hex[:2].upper()}"
        return super().create(validated_data)
    
class SkillsListSerializer(serializers.ModelSerializer):
    class Meta:
        model = Skills
        fields = ['id','skills_name']
    
class EmployerJobListSerializer(serializers.ModelSerializer):
    is_expired = serializers.SerializerMethodField()
    applicant_count = serializers.SerializerMethodField()
    closed_at = serializers.DateTimeField(format="%Y-%m-%d")
    # created_at = serializers.DateTimeField(format="%Y-%m-%d")
    class Meta:
        model = Jobs
        fields = ['id','name','deadline','created_at','location','work_mode','job_type','is_expired','applicant_count','is_draft','job_status','closed_at','enable_chat','min_salary','max_salary','hold_on']

    # def get_is_expired(self,obj):
    #     deadline = obj.deadline
    #     if not deadline:
    #         return False
    #     today = date.today()
    #     if today > deadline:
    #         return True
    #     return False
    def get_is_expired(self, obj):
        if obj.deadline and date.today() > obj.deadline:
            # if obj.job_status != "expired":
            #     obj.check_and_expire()   # <-- update DB
            return True
        return False
    
    def get_applicant_count(self,obj):
        valid_applicants = obj.applied_job.filter(user_id__is_active=True,user_id__is_deleted=False,is_active=True)
        return valid_applicants.count()
    
class TagsListSerializer(serializers.ModelSerializer):
    class Meta:
        model = Tags
        fields = ['id','tag_name']
    
# class SkillsListSerializer(serializers.ModelSerializer):
#     class Meta:
#         model = Skills
#         fields = ['id', 'skills_name']

class LanguagesListSerializer(serializers.ModelSerializer):
    class Meta:
        model = Languages
        fields = ['id', 'language']

class JobUpdateSerializer(serializers.ModelSerializer):
    skills_display = SkillsListSerializer(source="skills_id", many=True, read_only=True)
    tags_display = TagsListSerializer(source="tags_id", many=True, read_only=True)
    languages_display = LanguagesListSerializer(source="languages_id", many=True, read_only=True)
    skills = serializers.ListField(
        child=serializers.DictField(child=serializers.CharField(allow_null=True)),
        allow_empty=True,
        write_only=True,
        required=False
    )
    tags = serializers.ListField(
        child=serializers.DictField(child=serializers.CharField(allow_null=True)),
        allow_empty=True,
        write_only=True,
        required=False
    )
    languages = serializers.ListField(
        child=serializers.DictField(child=serializers.CharField(allow_null=True)),
        allow_empty=True,
        write_only=True,
        required=False
    )

    duties = serializers.CharField(max_length=500,required=False, allow_blank=True)
    job_type_display = serializers.CharField(source="get_job_type_display",read_only=True)
    work_mode_display = serializers.CharField(source="get_work_mode_display",read_only=True)
    shift_display = serializers.CharField(source="get_shift_display",read_only=True)
    education_level_display = serializers.CharField(source="get_education_level_display",read_only=True)

    job_type = serializers.CharField(write_only=True, required=False)
    shift = serializers.CharField(write_only=True, required=False)
    work_mode = serializers.CharField(write_only=True, required=False)
    education_level = serializers.CharField(write_only=True, required=False)


    class Meta:
        model = Jobs
        fields = [
            'name', 'description', 'job_type', 'location', 'work_mode','categories_id',
            'willing_to_relocate', 'enable_chat', 'shift', 'expected_start_date',
            'deadline', 'min_salary', 'max_salary', 'required_from_experience','country','state',
            'required_to_experience', 'skills_display', 'tags_display','languages_display','languages','is_draft', 'skills', 'tags','education_level','meta_data','job_status','duties','is_repost','created_at','job_type_display','work_mode_display','shift_display','education_level_display','job_status','dope_test'
        ]
        extra_kwargs = {
            'skills_id': {'write_only': True},
            'tags_id': {'write_only': True},
            'skills_display': {'read_only': True},
            'tags_display': {'read_only': True},
            'meta_data' : {'read_only': True},
            # 'job_status' : {'read_only': True},
            'created_at': {'read_only': True}
        }

    def to_internal_value(self, data):
        # Convert "" to None before DRF field parsing
        for field in ["expected_start_date", "deadline","required_from_experience","required_to_experience","min_salary","max_salary","job_type"]:
            if field in data and data[field] == "":
                data[field] = None
        return super().to_internal_value(data)

    def validate(self,data):
        today = date.today()
        instance = self.instance  # Available in update context

        # Salary range validation (handles partial updates)
        min_salary = data.get('min_salary', instance.min_salary if instance else None)
        max_salary = data.get('max_salary', instance.max_salary if instance else None)
        if min_salary is not None and max_salary is not None and max_salary < min_salary:
            raise Exception("Max salary should be greater than min salary")

        # # Experience range validation (added for completeness, handles partial)
        required_from_experience = data.get('required_from_experience', instance.required_from_experience if instance else None)
        required_to_experience = data.get('required_to_experience', instance.required_to_experience if instance else None)
        if required_from_experience is not None and required_to_experience is not None and int(required_to_experience) < int(required_from_experience):
            raise Exception("Required-to-experience should be greater than Required-from-experience")

        # Date validations (handles partial)
        expected_start_date = data.get('expected_start_date', instance.expected_start_date if instance else None)
        if expected_start_date is not None and expected_start_date < today:
            raise Exception("Expected start date should be greater than today")

        deadline = data.get('deadline', instance.deadline if instance else None)
        if deadline is not None and deadline < today:
            raise Exception("Deadline should be greater than today")
        
        if deadline is not None and expected_start_date is not None and expected_start_date < deadline:
            raise Exception("Deadline must be less than expected start date")
        
        return data

    def update(self, instance, validated_data):
        skills_data = validated_data.pop('skills', None)
        tags_data = validated_data.pop('tags', None)
        languages_data = validated_data.pop('languages',None)

        # Update regular fields
        for field, value in validated_data.items():
            setattr(instance, field, value)
        instance.save()

        # Handle skills
        if skills_data is not None:
            skills_obj = create_or_get_objects(Skills, skills_data, 'skills_name')
            instance.skills_id.set(skills_obj)
        else:
            instance.skills_id.clear()

        # Handle tags
        if tags_data is not None:
            tags_objs = create_or_get_objects(Tags, tags_data, 'tag_name')
            instance.tags_id.set(tags_objs)
        else:
            instance.tags_id.clear()

        if languages_data is not None:
            language_objs = create_or_get_objects(Languages, languages_data, 'language')
            instance.languages_id.set(language_objs)
        else:
            instance.languages_id.clear()

        return instance
    
class ApplicantDetailsSerializer(serializers.ModelSerializer):
    first_name = serializers.CharField(source='user_id.first_name')
    profile_pic = serializers.SerializerMethodField()
    location = serializers.SerializerMethodField()
    experience = serializers.SerializerMethodField()
    age = serializers.SerializerMethodField()
    job_title = serializers.SerializerMethodField()
    applied_date = serializers.DateTimeField(source='created_at')
    applied_job_id = serializers.IntegerField(source='job_id.id', read_only=True)
    applied_job_title = serializers.CharField(source='job_id.name', read_only=True)
    job_type = serializers.CharField(source='job_id.job_type', read_only=True)
    applied_job_status = serializers.CharField(source='job_id.get_job_status_display', read_only=True)

    class Meta:
        model = AppliedJobs
        fields = ['user_id','first_name', 'location', 'experience', 'age', 'job_title', 'applied_date','profile_pic','status','applied_job_id','applied_job_title','job_type','applied_job_status']

    def get_age(self, obj):
        dob = obj.user_id.profile.date_of_birth
        if dob:
            today = date.today()
            age = today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))
            return age
        return None
    
    def get_location(self, obj):
        if obj.user_id.profile.address_id:
            return f"{obj.user_id.profile.address_id.city}, {obj.user_id.profile.address_id.state}"
        return None
    
    def get_profile_pic(self, obj):
        request = self.context.get("request")
        pic = getattr(obj.user_id.profile, "profile_pic", None)
        if pic:
            if request:
                return request.build_absolute_uri(pic.url)
            return pic.url
        return None
    
    def get_experience(self, obj):
        try:
            return obj.user_id.profile.meta_data.get('looking_for_new_role', {}).get('experience')
        except:
            return None
    
    def get_job_title(self, obj):
        try:
            return obj.user_id.profile.meta_data.get('looking_for_new_role', {}).get('job_title')
        except:
            return None

#ORGINAL CODE
class ApplicantListSerializer(serializers.ModelSerializer):
    job = EmployerJobListSerializer(source='*')
    # applicants = ApplicantDetailsSerializer(many=True, source='applied_job')
    applicants = serializers.SerializerMethodField()

    class Meta:
        model = Jobs
        fields = ['job', 'applicants']

    def get_applicants(self, obj):
        request = self.context.get('request')
        job_id = request.query_params.get('job_id')
        
        if job_id:
            # The view now handles the pagination, so the serializer just returns the data
            # applicants_queryset = obj.applied_job.all()
            applicants_queryset = obj.applied_job.filter(is_active=True,user_id__is_active=True,user_id__is_deleted=False).select_related('user_id__profile__address_id').distinct('user_id') 
            
            serializer = ApplicantDetailsSerializer(applicants_queryset, many=True, context={'request': request})
            return serializer.data
        else:
            # This is the top-level list, so we show the first page of applicants as a preview
            # full_applicants_queryset = obj.applied_job.all()
            full_applicants_queryset = obj.applied_job.filter(is_active=True,user_id__is_active=True,user_id__is_deleted=False).select_related('user_id__profile__address_id').distinct('user_id') 
            paginated_applicants = full_applicants_queryset[:ApplicantPagination.page_size]
            
            serializer = ApplicantDetailsSerializer(paginated_applicants, many=True, context={'request': request})
            
            # Manually construct the nested pagination links as a preview
            base_url = request.build_absolute_uri(request.path)
            next_link = f"{base_url}?job_id={obj.id}&page=2" if full_applicants_queryset.count() > ApplicantPagination.page_size else None
            
            return {
                'count': full_applicants_queryset.count(),
                'next': next_link,
                'previous': None,
                'results': serializer.data
            }

# class ApplicantListSerializer(serializers.ModelSerializer):
#     job = EmployerJobListSerializer(source='*')  # Serialize the entire Jobs object
#     applicants = serializers.SerializerMethodField()

#     class Meta:
#         model = Jobs
#         fields = ['job', 'applicants']

#     def get_applicants(self, obj):
#         request = self.context.get('request')
#         # Get applicants queryset with optimized filtering
#         applicants_queryset = obj.applied_job.filter(
#             is_active=True,
#             user_id__is_active=True,
#             user_id__is_deleted=False
#         ).select_related('user_id__profile__address_id')

#         # Check if queryset is empty to avoid unnecessary pagination
#         if not applicants_queryset.exists():
#             return {
#                 'count': 0,
#                 'next': None,
#                 'previous': None,
#                 'results': []
#             }

#         # Apply pagination to applicants
#         paginator = ApplicantPagination()
#         try:
#             # Pass job_id in the context to ensure correct link generation
#             paginated_applicants = paginator.paginate_queryset(applicants_queryset, request)
#             serializer = ApplicantDetailsSerializer(paginated_applicants, many=True, context={'request': request})
#             return paginator.get_paginated_response(serializer.data).data
#         except Exception as e:
#             # Handle pagination errors (e.g., invalid page)
#             return {
#                 'count': applicants_queryset.count(),
#                 'next': None,
#                 'previous': None,
#                 'results': []
#             }

    
class CompanyOverviewSaveSerializer(serializers.ModelSerializer):
    class Meta:
        model = Organization
        fields = ['description']

class CompanyLocationSerializer(serializers.ModelSerializer):
    class Meta:
        model = UserAddress
        fields = ['address_one','country','city','state','pin_type','pin']

class CompanyDetailSaveSerializer(serializers.ModelSerializer):
    other_links = serializers.DictField(required=False, allow_null=True,write_only=True)
    other_links_display = serializers.SerializerMethodField(read_only=True)
    address = CompanyLocationSerializer(required=False,write_only=True)

    class Meta:
        model = Organization
        fields = ['name','email','phone_number','linkedin_url','website_url','other_links','other_links_display','tag_line','address']

    def get_other_links_display(self,obj):
        try:
            return obj.meta_data["other_links"]
        except Exception:
            return None
        

class EmployerCompanyProfileViewSerializer(serializers.ModelSerializer):
    address = CompanyLocationSerializer(source='address_id')
    class Meta:
        model = Organization
        fields = ['name','phone_number','email','industry_type','ownership_type','company_size','location','description','linkedin_url','website_url','tag_line','meta_data','address','profile_pic']


class CompanyMoreinformationSaveSerializer(serializers.ModelSerializer):
    # ownership_type = serializers.CharField(max_length=150,required=False,write_only=True)
    year_founded = serializers.CharField(required=False,write_only=True) 
    # address = CompanyLocationSerializer(required=False)
    
    class Meta:
        model = Organization
        fields = ['company_size','industry_type','location','ownership_type','year_founded']

    def create(self, validated_data):
        """
        Create or update Organization for the current user.
        """
        user = self.context['request'].user
        org, created = Organization.objects.get_or_create(user_id=user)

        # Update organization fields
        org.industry_type = validated_data.get('industry_type', org.industry_type)
        org.company_size = validated_data.get('company_size', org.company_size)
        org.location = validated_data.get('location',org.location)
        org.ownership_type = validated_data.get('ownership_type', org.ownership_type)

        # Handle metadata safely
        org.meta_data = org.meta_data or {}
        if 'year_founded' in validated_data:
            org.meta_data['year_founded'] = validated_data.get('year_founded',org.meta_data.get('year_founded'))

        org.save()
        return org
    
class ReportBugSerializer(serializers.ModelSerializer):
    class Meta:
        model = BugReport
        fields = ['bug_title','bug_description','file','org_id']

class CategoryListSerializer(serializers.ModelSerializer):
    class Meta:
        model = Categories
        fields = ['id','categorie_name']
    
class EmployerDashboardSerializer(serializers.Serializer):
    job_count = serializers.SerializerMethodField()
    applicant_count = serializers.SerializerMethodField()
    closed_job_count = serializers.SerializerMethodField()
    hired_success_percentage = serializers.SerializerMethodField()

    def _get_jobs(self, obj):
        """Fetch jobs for this org, cache in context to avoid repeated queries"""
        if not hasattr(self, "_jobs_cache"):
            self._jobs_cache = Jobs.objects.filter(org_id=obj, is_active=True, is_draft=False)
        return self._jobs_cache

    def get_hired_success_percentage(self, obj):
        job_ids = self._get_jobs(obj).values_list("id", flat=True)
        
        stats = AppliedJobs.objects.filter(
            job_id__in=job_ids,
            is_active=True,
            user_id__is_active=True,
            user_id__is_deleted=False
        ).aggregate(
            total=Count('id'),
            hired=Count('id', filter=Q(status='hired'))
        )
        
        total = stats['total'] or 0
        hired = stats['hired'] or 0
        
        if total == 0:
            return 0.0
        
        return round((hired / total) * 100, 2)

    def get_job_count(self, obj):
        return self._get_jobs(obj).count()

    def get_applicant_count(self, obj):
        job_ids = self._get_jobs(obj).values_list("id", flat=True)
        return AppliedJobs.objects.filter(job_id__in=job_ids, is_active=True,user_id__is_active=True,user_id__is_deleted=False).count()

    def get_closed_job_count(self, obj):
        # today = date.today()
        # return self._get_jobs(obj).filter(deadline__lt=today).count()
        return Jobs.objects.filter(job_status='closed',org_id=obj,is_active=True).count()
    
class UserSettingsSaveSerializer(serializers.ModelSerializer):
    class Meta:
        model = CustomUser
        fields = ['sms_notification','email_notification']

class JobFeaturesUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Jobs
        fields = ['enable_chat','job_status']

    def update(self,instance, validated_data):
        status = validated_data.pop('job_status',None)
        # if status:
        #     instance.job_status = status
        #     if status == 'draft':
        #         instance.is_draft = True
        #     else:
        #         instance.is_draft = False
        #     if status == 'closed':
        #         instance.closed_at = timezone.now()
        #     else:
        #         instance.closed_at = None
        if status != instance.job_status:
            instance.job_status = status
            if status == 'hold':
                instance.hold_on = timezone.now()
            elif status == 'closed':
                instance.closed_at = timezone.now()
            else:
                instance.closed_at = None
        instance.enable_chat = validated_data.get('enable_chat', instance.enable_chat)
        instance.save(update_fields=['is_draft','job_status','enable_chat','closed_at','created_at','hold_on'])
        return instance
    
class NotificationListSerializer(serializers.ModelSerializer):
    job_id = serializers.SerializerMethodField()
    notification_type = serializers.CharField(source="get_notification_type_display")
    job_status = serializers.SerializerMethodField()
    user_id = serializers.SerializerMethodField()
    user_active = serializers.SerializerMethodField()
    org_id = serializers.SerializerMethodField()

    class Meta:
        model = Notification
        fields = ['id','message','notification_type','created_at','job_id','job_status','user_id','user_active','org_id']

    def get_job_id(self, obj):
        return obj.job.id if obj.job else None
    
    def get_job_status(self,obj):
        return obj.job.job_status if obj.job else None
    
    def get_user_id(self, obj):
        return obj.sender.id if obj.sender else None
    
    def get_user_active(self, obj):
        return obj.sender.is_active if obj.sender else None
    
    def get_org_id(self, obj):
        if obj.sender:
            org = obj.sender.organization_user.first()
            return org.id if org else None  
        return None
    
class JobDropdownSerializer(serializers.ModelSerializer):
    class Meta:
        model = Jobs
        fields = ['id','name']

class CandidateListSerializer(serializers.ModelSerializer):
    employment_type = serializers.SerializerMethodField()
    job_title = serializers.SerializerMethodField()
    age = serializers.SerializerMethodField()
    experience = serializers.SerializerMethodField()
    location = serializers.SerializerMethodField()
    skills = SkillSerializer(source='skill_id', many=True, read_only=True)
    open_to = serializers.CharField(source='get_open_to_display')
    
    class Meta:
        model = Profile
        fields = ['user_id','name','gender','job_title','employment_type','skills','profile_pic','open_to','age','experience','location']

    def get_job_title(self, obj):
        return (
            obj.meta_data.get('looking_for_new_role', {}).get('job_title')
            if obj.meta_data else None
        )

    def get_employment_type(self, obj):
        return (
            obj.meta_data.get('looking_for_new_role', {}).get('employment_type')
            if obj.meta_data else None
        )
    
    def get_age(self, obj):
        dob = obj.date_of_birth
        if dob:
            today = date.today()
            age = today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))
            return age
        return None
    
    def get_experience(self,obj):
        try:
            return obj.meta_data['looking_for_new_role'].get('experience')
        except:
            return None
        
    def get_location(self, obj):
        if obj.address_id:
            return f"{obj.address_id.city}, {obj.address_id.state}"
        return None
    

    
##-------------------------------------TEST----------------------------------------------------------------------



class JobPostSerializerTest(serializers.ModelSerializer):

    duties = serializers.CharField(max_length=500,required=False,allow_blank=True)
    skills = serializers.ListField(child=serializers.DictField(child=serializers.CharField(allow_null=True)),allow_empty=True,required=False)
    tags = serializers.ListField(child=serializers.DictField(child=serializers.CharField(allow_null=True)),allow_empty=True,required=False)
    languages = serializers.ListField(child=serializers.DictField(child=serializers.CharField(allow_null=True)),allow_empty=True,required=False)
    expected_start_date = serializers.DateField(required=False, allow_null=True)
    deadline = serializers.DateField(required=False, allow_null=True)

    class Meta:
        model = Jobs
        fields = ['name','description','job_type','location','categories_id','skills','duties','tags','shift','expected_start_date','deadline','min_salary','max_salary','willing_to_relocate','work_mode','enable_chat','required_from_experience','required_to_experience','is_draft','education_level','languages','country','state']

    def to_internal_value(self, data):
        # Convert "" to None before DRF field parsing
        for field in ["expected_start_date", "deadline","min_salary","max_salary"]:
            if field in data and data[field] == "":
                data[field] = None
        return super().to_internal_value(data)

    def validate(self, data):
        """
        Handles all cross-field validation.
        """     
        today = timezone.localdate()

        is_draft = data.get("is_draft", False)


        # STRICT VALIDATION ONLY WHEN NOT DRAFT
        if is_draft:

            # def validate_categories_id(self,value):
            #     if not value:
            #         raise serializers.ValidationError("Category is mandatory.")
            #     return value

            # Only perform minimal field cleanup (e.g., choice conversions if present)
            if data.get('job_type'):
                data['job_type'] = choice_from_label(data['job_type'], Jobs.JOB_TYPE_CHOICES)
            if data.get('work_mode'):
                data['work_mode'] = choice_from_label(data['work_mode'], Jobs.WORK_MODE_CHOICES)
            if data.get('shift'):
                data['shift'] = choice_from_label(data['shift'], Jobs.SHIFT_CHOICES)
            if data.get('education_level'):
                data['education_level'] = choice_from_label(data['education_level'], Jobs.EDUCATION_LEVEL_CHOICES)
            return data

        # if data.get('categories_id') is not None:
        #     if data['categories_id'] < 1:
        #         raise Exception("categories is madatory")

        if data.get('min_salary') is not None and data.get('max_salary') is not None:
            if data['min_salary'] > data['max_salary']:
                raise Exception("Minimum salary should be less than maximum salary.")
        
        if data.get('required_from_experience') is not None and data.get('required_to_experience') is not None:
            if int(data['required_from_experience']) > int(data['required_to_experience']):
                raise Exception("Required from experience should be less than required to experience")

        if data.get('expected_start_date') is not None:
            if data['expected_start_date'] < today:
                raise Exception("Expected start date must be today or in the future.")
        
        if data.get('deadline') is not None:
            if data['deadline'] < today:
                raise Exception("The application deadline must be today or in the future.")
        
        if data.get('deadline') is not None and data.get('expected_start_date') is not None:
            if data['deadline'] >= data['expected_start_date']:
                raise Exception("The deadline cannot be equal or after the expected start date")
        
        # Now, call the utility function for each choice field within the main validate() method
        data['job_type'] = choice_from_label(data['job_type'], Jobs.JOB_TYPE_CHOICES)
        data['work_mode'] = choice_from_label(data['work_mode'], Jobs.WORK_MODE_CHOICES)
        data['shift'] = choice_from_label(data['shift'], Jobs.SHIFT_CHOICES)
        if 'education_level' in data:
            data['education_level'] = choice_from_label(data['education_level'], Jobs.EDUCATION_LEVEL_CHOICES)
            
        return data



class InterviewScheduleSerializer(serializers.ModelSerializer):
    
    user = serializers.PrimaryKeyRelatedField(queryset=CustomUser.objects.all(),write_only=True )
    job = serializers.PrimaryKeyRelatedField(queryset=Jobs.objects.all(),write_only=True )
    # interview_time = serializers.TimeField(format="%I:%M %p",input_formats=["%I:%M %p"])


    # interview_type = serializers.CharField()

    class Meta:
        model = InterviewSchedule
        fields = [
            "user",
            "job",
            "interview_type",
            "interview_date",
            "interview_time",
            "contact_person_name",
            "contact_person_role",
            "meeting_link",
            "joining_instructions",
            "office_address",
            "map_location_link",
            "visitor_instructions",
            "additional_notes",
        ]    
    def get_application_status(self, obj):
        """
        Get the application status of the candidate for the job.
        """
        try:
            applied_job = AppliedJobs.objects.filter(user_id=obj.user,job_id=obj.job,is_active=True).first()
            if applied_job:
                return applied_job.status
            return None
        except Exception:
            return None


    def create(self, validated_data):
        validated_data["is_interview_active"] = True
        
        # Update the application status to 'interviewscheduled' and track history
        user = validated_data.get('user')
        job = validated_data.get('job')
        
        if user and job:
            applied_job = AppliedJobs.objects.filter(
                user_id=user,
                job_id=job,
                is_active=True
            ).first()
            
            if applied_job:
                # Use the helper function to update status and track history
                applied_job.add_status_change('interviewscheduled')
                applied_job.save()
        
        return super().create(validated_data)

    def update(self, instance, validated_data):
        instance.is_interview_active = True
        return super().update(instance, validated_data)
 

    def validate_interview_date(self, value):    
        if value < timezone.localdate():
            raise Exception(
                "Interview date cannot be in the past."
            )

        return value


    def validate(self,data):            
        interview_type = data.get("interview_type")
        interview_date = data.get("interview_date") 
        interview_time = data.get("interview_time")

        if interview_date and interview_time:
            interview_datetime = timezone.localtime(
                timezone.make_aware(
                    datetime.combine(interview_date, interview_time)
                )
            )
            now = timezone.localtime()

            if interview_datetime < now:
                raise Exception(
                    "Interview time cannot be in the past."
                )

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




class InterviewScheduleListSerializer(serializers.ModelSerializer):
    interview_type_display = serializers.CharField(source="get_interview_type_display",read_only=True)
    interview_status_display = serializers.CharField(source="get_interview_status_display",read_only=True)

    user_id = serializers.IntegerField(source="user.id", read_only=True) #added user-id and job-id in request body
    job_id = serializers.IntegerField(source="job.id", read_only=True)
    user_name =serializers.CharField(source="user.first_name",read_only=True)
    job_name =serializers.CharField(source="job.name",read_only=True)
    application_status = serializers.SerializerMethodField(read_only=True)
    interview_time = serializers.TimeField(format="%I:%M %p",input_formats=["%I:%M %p"])


    # interview_type = serializers.CharField()

    class Meta:
        model = InterviewSchedule
        exclude = ["interview_type","interview_status","is_interview_active","meeting_link","joining_instructions","office_address","map_location_link","visitor_instructions","additional_notes","updated_at"]
    
    def get_application_status(self, obj):
        """
        Get the application status of the candidate for the job.
        """
        try:
            applied_job = AppliedJobs.objects.filter(user_id=obj.user,job_id=obj.job,is_active=True).first()
            if applied_job:
                return applied_job.status
            return None
        except Exception:
            return None


    def create(self, validated_data):
        validated_data["is_interview_active"] = True
        
        # Update the application status to 'interviewscheduled' and track history
        user = validated_data.get('user')
        job = validated_data.get('job')
        
        if user and job:
            applied_job = AppliedJobs.objects.filter(
                user_id=user,
                job_id=job,
                is_active=True
            ).first()
            
            if applied_job:
                # Use the helper function to update status and track history
                applied_job.add_status_change('interviewscheduled')
                applied_job.save()
        
        return super().create(validated_data)

    def update(self, instance, validated_data):
        instance.is_interview_active = True
        return super().update(instance, validated_data)
 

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



    
#----------------------------v2-------------------------------------------------------------------

class CandidateListSerializerTest(serializers.ModelSerializer):
    employment_type = serializers.SerializerMethodField()
    job_title = serializers.SerializerMethodField()
    skills = SkillSerializer(source='skill_id', many=True, read_only=True)
    open_to = serializers.CharField(source='get_open_to_display')
    experience = serializers.SerializerMethodField()
    
    class Meta:
        model = Profile
        fields = ['user_id','name','gender','job_title','employment_type','skills','profile_pic','open_to', 'experience']

    def get_job_title(self, obj):
        return (
            obj.meta_data.get('looking_for_new_role', {}).get('job_title')
            if obj.meta_data else None
        )

    def get_employment_type(self, obj):
        return (
            obj.meta_data.get('looking_for_new_role', {}).get('employment_type')
            if obj.meta_data else None
        )

    def get_experience(self, obj):
        return (
            obj.meta_data.get('looking_for_new_role', {}).get('experience')
            if obj.meta_data else None
        )

class JobCandidateMatchSerializer(CandidateListSerializer):
    match_score = serializers.FloatField(read_only=True)
    match_details = serializers.DictField(read_only=True)

    class Meta(CandidateListSerializer.Meta):
        fields = CandidateListSerializer.Meta.fields + ['match_score', 'match_details']



class ApplicantListSerializerTest(serializers.ModelSerializer):
    job = EmployerJobListSerializer(source='*')
    # applicants = ApplicantDetailsSerializer(many=True, source='applied_job')
    applicants = serializers.SerializerMethodField()

    class Meta:
        model = Jobs
        fields = ['job', 'applicants']

    def get_applicants(self, obj):
        request = self.context.get('request')
        job_id = request.query_params.get('job_id')
        
        if job_id:
            # The view now handles the pagination, so the serializer just returns the data
            # applicants_queryset = obj.applied_job.all()
            applicants_queryset = obj.applied_job.filter(is_active=True,user_id__is_active=True,user_id__is_deleted=False).select_related('user_id__profile__address_id').distinct('user_id') 
            
            serializer = ApplicantDetailsSerializer(applicants_queryset, many=True, context={'request': request})
            return serializer.data
        else:
            # This is the top-level list, so we show the first page of applicants as a preview
            # full_applicants_queryset = obj.applied_job.all()
            full_applicants_queryset = obj.applied_job.filter(is_active=True,user_id__is_active=True,user_id__is_deleted=False).select_related('user_id__profile__address_id').distinct('user_id') 
            paginated_applicants = full_applicants_queryset[:ApplicantPagination.page_size]
            
            serializer = ApplicantDetailsSerializer(paginated_applicants, many=True, context={'request': request})
            
            # Manually construct the nested pagination links as a preview
            base_url = request.build_absolute_uri(request.path)
            next_link = f"{base_url}?job_id={obj.id}&page=2" if full_applicants_queryset.count() > ApplicantPagination.page_size else None
            
            return {
                'count': full_applicants_queryset.count(),
                'next': next_link,
                'previous': None,
                'results': serializer.data
            }



    
class ApplicantDetailsSerializerTest(serializers.ModelSerializer):
    first_name = serializers.CharField(source='user_id.first_name')
    profile_pic = serializers.SerializerMethodField()
    location = serializers.SerializerMethodField()
    experience = serializers.SerializerMethodField()
    age = serializers.SerializerMethodField()
    job_title = serializers.SerializerMethodField()
    applied_date = serializers.DateTimeField(source='created_at')
    applied_job_id = serializers.IntegerField(source='job_id.id', read_only=True)
    applied_job_title = serializers.CharField(source='job_id.name', read_only=True)
    job_type = serializers.CharField(source='job_id.job_type', read_only=True)
    applied_job_status = serializers.CharField(source='job_id.get_job_status_display', read_only=True)

    class Meta:
        model = AppliedJobs
        fields = ['user_id','first_name', 'location', 'experience', 'age', 'job_title', 'applied_date','profile_pic','status','applied_job_id','applied_job_title','job_type','applied_job_status']

    def get_age(self, obj):
        dob = obj.user_id.profile.date_of_birth
        if dob:
            today = date.today()
            age = today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))
            return age
        return None
    
    def get_location(self, obj):
        if obj.user_id.profile.address_id:
            return f"{obj.user_id.profile.address_id.city}, {obj.user_id.profile.address_id.state}"
        return None
    
    def get_profile_pic(self, obj):
        request = self.context.get("request")
        pic = getattr(obj.user_id.profile, "profile_pic", None)
        if pic:
            if request:
                return request.build_absolute_uri(pic.url)
            return pic.url
        return None
    
    def get_experience(self, obj):
        try:
            return obj.user_id.profile.meta_data.get('looking_for_new_role', {}).get('experience')
        except:
            return None
    
    def get_job_title(self, obj):
        try:
            return obj.user_id.profile.meta_data.get('looking_for_new_role', {}).get('job_title')
        except:
            return None

class CandidateProfileViewSerializer(serializers.ModelSerializer):
    first_name = serializers.CharField(source='user_id.first_name')
    phone_number = serializers.CharField(source='user_id.phone_number')
    email = serializers.EmailField(source='user_id.email')
    age = serializers.SerializerMethodField()
    location = serializers.SerializerMethodField()
    other_link = serializers.SerializerMethodField()
    ctc = serializers.SerializerMethodField()
    experience = serializers.SerializerMethodField()
    job_title = serializers.SerializerMethodField()
    updated_at = serializers.DateTimeField(format="%Y-%m-%d")
    resume_uploaded_at = serializers.DateTimeField(format="%Y-%m-%d")
    open_to = serializers.CharField(source='get_open_to_display')
    interview_details = serializers.SerializerMethodField()
    applied_job = serializers.SerializerMethodField()
    dope_status = serializers.SerializerMethodField()

    class Meta:
        model = Profile
        fields = ['id','first_name','email','phone_number','profile_pic','location','age', 'gender','about_me', 'resume','linkedin_url','portfolio_url','other_link','ctc','experience','job_title','resume','updated_at','resume_uploaded_at','open_to','applied_job','interview_details','dope_status']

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

    def get_interview_details(self, obj):
        if not self.context.get('interview_instance'):
            return None
        interview_instances = self.context.get('interview_instance')
        data = []
        for interview in interview_instances:
            data.append({
                'id': interview.id,
                'interview_type': interview.interview_type,
                'interview_date': interview.interview_date,
                'interview_time': interview.interview_time,
                'contact_person_name': interview.contact_person_name,
                'contact_person_role': interview.contact_person_role,
                'additional_notes': interview.additional_notes,
                'meeting_link': interview.meeting_link,
                'status': interview.interview_status,
                "reschedule_reason": interview.reschedule_reason if interview.reschedule_reason else None,

            })

        return data

    def get_applied_job(self, obj):
        job_instance = self.context.get('job_instance')
        application_instance = AppliedJobs.objects.filter(job_id=job_instance, user_id=obj.user_id).first()
        if job_instance:
            return {"name":job_instance.name, "application_status":application_instance.status}
        return None
        
        
    def get_dope_status(self, obj):
        return obj.meta_data.get('dope_data', {}).get('status') if obj.meta_data else None 



class InterviewStatusSeralizer(serializers.Serializer):
    # interview_status = serializers.ChoiceField(choices=InterviewSchedule.INTERVIEW_STATUS)
    interview_status = serializers.CharField()
    job_id = serializers.IntegerField(required=False)
    reschedule_reason = serializers.CharField(required=False, allow_blank=True)

    def validate_interview_status(self, value):
        status_value = choice_label(value,InterviewSchedule.INTERVIEW_STATUS)
        allowed = [choice[0] for choice in InterviewSchedule.INTERVIEW_STATUS]
        if status_value not in allowed:
            raise Exception(
                f"Invalid interview status. Allowed values: {allowed}"
            )
        return status_value

    def validate_job_id(self, value):
        if not Jobs.objects.filter(id=value).exists():
            raise Exception("Job not found")

        return value
    
    def validate(self,value):
        interview_status = value.get("interview_status")
        reschedule_reason = value.get("reschedule_reason")

        if interview_status == "reschedule_requested":
            if not reschedule_reason or not reschedule_reason.strip():
                raise Exception(
            "Reschedule reason cannot be empty"
        )

        return value

class HiredCandidateSerializer(serializers.ModelSerializer):
    candidate = serializers.CharField(source='user_id.first_name')
    canidate_mail = serializers.CharField(source='user_id.email')
    job = serializers.CharField(source='job_id.name')
    job_type = serializers.CharField(source='job_id.job_type')
    
    class Meta:
        model = AppliedJobs
        fields = ['id','user_id', 'candidate', 'canidate_mail', 'job_id','job', 'status', 'applied_at','job_type']

class HiredDetailSerializer(serializers.Serializer):
    hired_success_percentage = serializers.SerializerMethodField()
    shortlisted_success_percentage = serializers.SerializerMethodField()
    interviewed_success_percentage = serializers.SerializerMethodField()
    hired_count = serializers.SerializerMethodField()
    shortlisted_count = serializers.SerializerMethodField()
    total_applicants = serializers.SerializerMethodField()
    interviewed_count = serializers.SerializerMethodField()
    job_breakdown = serializers.SerializerMethodField()

    def success_percentage_calc(self, obj, status):
        stats = obj.aggregate(
            total=Count('id'),
            status_count=Count('id', filter=Q(status=status))
        )
        
        total = stats['total'] or 0
        status_count = stats['status_count'] or 0
        
        if total == 0:
            return 0.0
        
        return round((status_count / total) * 100, 2)

    def get_hired_success_percentage(self, obj):
        return self.success_percentage_calc(obj, 'hired')

    def get_shortlisted_success_percentage(self, obj):
        return self.success_percentage_calc(obj, 'shortlisted')

    def get_interviewed_success_percentage(self, obj):
        return self.success_percentage_calc(obj, 'interviewscheduled')

    
    def get_hired_count(self, obj):
        return obj.filter(status='hired').count()
    
    def get_shortlisted_count(self, obj):
        return obj.filter(status='shortlisted').count()
    
    def get_total_applicants(self, obj):
        return obj.count()
    
    def get_interviewed_count(self, obj):
        return obj.filter(status='interviewscheduled').count()
    
    def get_job_breakdown(self, obj):
        """Get job-wise breakdown of candidates"""
        
        # Group by job and calculate stats
        job_stats = obj.values(
            'job_id',
            'job_id__name',
            'job_id__job_status'
        ).annotate(
            total_candidates=Count('id'),
            hired_candidates=Count('id', filter=Q(status='hired'))
        ).order_by('-total_candidates')
        
        # Calculate hired percentage for each job
        breakdown = []
        for job in job_stats:
            total = job['total_candidates']
            hired = job['hired_candidates']
            hired_percentage = round((hired / total) * 100, 2) if total > 0 else 0.0
            
            breakdown.append({
                'job_id': job['job_id'],
                'job_name': job['job_id__name'],
                'job_status': job['job_id__job_status'],
                'total_candidates': total,
                'hired_candidates': hired,
                'hired_percentage': hired_percentage
            })
        
        return breakdown
class JobBreakdownSerializer(serializers.ModelSerializer):
    total_candidates = serializers.IntegerField(read_only=True)
    hired_candidates = serializers.IntegerField(read_only=True)
    hired_percentage = serializers.SerializerMethodField()

    class Meta:
        model = Jobs
        fields = ['id', 'name','total_candidates', 'hired_candidates', 'hired_percentage']

    def get_hired_percentage(self, obj):
        if not obj.total_candidates:
            return 0
        return round((obj.hired_candidates / obj.total_candidates) * 100, 2)
    

    # def get_total_candidates(self, obj):
    #     # obj is a Jobs instance, access related AppliedJobs through reverse relationship
    #     return obj.applied_job.filter(
    #         is_active=True,
    #         user_id__is_active=True,
    #         user_id__is_deleted=False
    #     ).count()

    # def get_hired_candidates(self, obj):
    #     return obj.applied_job.filter(status='hired',is_active=True,user_id__is_active=True,user_id__is_deleted=False).count()

    # def get_hired_percentage(self, obj):
    #     stats = obj.applied_job.filter(
    #         is_active=True,
    #         user_id__is_active=True,
    #         user_id__is_deleted=False
    #     ).aggregate(
    #         total=Count('id'),
    #         hired_candidates=Count('id', filter=Q(status='hired'))
    #     )
        
    #     total = stats['total'] or 0
    #     hired = stats['hired_candidates'] or 0
        
    #     if total == 0:
    #         return 0.0
        
    #     return round((hired / total) * 100, 2)


    

# class ShortlistRejectSerializer(serializers.Serializer):
#     job_id = serializers.IntegerField()
#     status = serializers.ChoiceField(
#         choices=[choice[0] for choice in AppliedJobs.STATUS_CHOICES]
#     )
#     def validate_job_id(self, value):
#         if value <= 0:
#             raise serializers.ValidationError("job_id must be a positive integer")

#         if not Jobs.objects.filter(id=value, is_active=True).exists():
#             raise serializers.ValidationError("Invalid or inactive job")

#         return value


class InterviewRoundSerializer(serializers.ModelSerializer):

    user_id = serializers.IntegerField(source="user.id", read_only=True) #added user-id and job-id in request body
    job_id = serializers.IntegerField(source="job.id", read_only=True)
    

    # interview_type = serializers.CharField()

    class Meta:
        model = InterviewSchedule
        fields = [
            "id","job_id","user_id",
            "interview_type","interview_date",
            "interview_time","contact_person_name",
            "interview_status","additional_notes"
            ]

    
    def validate_interview_date(self, value):    
        if value is None:
            raise Exception(
                "Interview date is required."
            )

        return value

    def validate_interview_time(self, value):
        if value is None:
            raise Exception(
                "Interview time is required."
            )
        return value

    
    def validate_interview_type(self,value):
        valid_types = dict(InterviewSchedule.INTERVIEW_TYPES).keys()
        if value not in valid_types:
            raise Exception(f"Invalid interview_type. Allowed values: {list(valid_types)}")
        return value
    