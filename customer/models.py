from django.db import models
from django.contrib.auth.models import AbstractUser, Group, Permission
from django.utils import timezone
from .managers import CustomUserManager
import uuid

# Create your models here.


# USER_ROLES = ( 
#     ("customer", "customer"), 
#     ("agency", "agency"),
#     ("organization", "organization")
# )

class CustomUser(AbstractUser):
    USER_ROLES = ( 
        ("candidate", "Candidate"), 
        ("agency", "agency"),
        ("employer", "Employer")
)
    country_code = models.CharField(max_length=15,null=True,blank=True)
    phone_number = models.CharField(max_length=15, unique=True,null=True,blank=True)
    is_verified = models.BooleanField(default=False)
    otp = models.IntegerField(null=True,blank=True)
    is_active = models.BooleanField(default=True)
    is_deleted = models.BooleanField(default=False)
    profile_pic = models.ImageField(upload_to='customer_images/',null=True,blank=True)
    # domain = models.CharField(max_length=500,null=True,blank=True)
    role = models.CharField(max_length=250,choices=USER_ROLES)
    date_joined = models.DateTimeField(default=timezone.now)
    meta_data = models.JSONField(null=True,blank=True)
    password_changed_at = models.DateTimeField(null=True, blank=True)
    email_notification = models.BooleanField(default=True)
    sms_notification = models.BooleanField(default=True) 
   

    groups = models.ManyToManyField(    
        Group,
        related_name="customuser_set",  # Change related_name to avoid conflict
        blank=True
    )
    user_permissions = models.ManyToManyField(
        Permission,
        related_name="customuser_permissions_set",  # Change related_name to avoid conflict
        blank=True
    )
    username = None 

    objects = CustomUserManager()

    USERNAME_FIELD = 'phone_number'
    REQUIRED_FIELDS = []

    def __str__(self):
        return self.phone_number
    

class BlacklistedAccessToken(models.Model):
    token_jti = models.CharField(max_length=500)
    blacklisted_at = models.DateTimeField(auto_now_add=True)

class PasswordResetToken(models.Model):
    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE)
    token = models.CharField(max_length=500)
    created_at = models.DateTimeField(auto_now_add=True)

class CommonFields(models.Model):
    uuid = models.UUIDField(default=uuid.uuid4, editable=False)
    is_active = models.BooleanField(default=True)
    is_deleted = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True, null=True, editable=False)
    updated_at = models.DateTimeField(auto_now=True, null=True)
    created_by = models.CharField(max_length=40, null=True, blank=True, editable=False)
    updated_by = models.CharField(max_length=40, null=True, blank=True, editable=False)

    class Meta:
        abstract = True

class UserAddress(CommonFields):
    TYPE = [('DPIN','Digi pin'),('PIN','Pin Code')]
    
    address_one = models.TextField(null=True, blank=True)
    address_two = models.TextField(null=True, blank=True)
    pin_type = models.CharField(max_length=100,choices=TYPE ,null=True, blank=True)
    pin = models.CharField(max_length=50, null=True, blank=True)
    state = models.CharField(max_length=200, null=True, blank=True)
    country = models.CharField(max_length=200, null=True, blank=True)
    city = models.CharField(max_length=200, null=True, blank=True)
    lat = models.FloatField(null=True, blank=True)
    lon = models.FloatField(null=True, blank=True)
    landmark = models.CharField(max_length=500, null=True, blank=True)
    
class Skills(models.Model):
    skills_name = models.CharField(max_length=250, null=True, blank=True)
    uid = models.CharField(max_length=300,editable=False)
    
    class Meta:
        verbose_name = "Skill"
        verbose_name_plural = "Skills"

class Languages(models.Model):
    language = models.CharField(max_length=250, null=True, blank=True)

class Tags(models.Model):
    tag_name = models.CharField(max_length=250,null=True,blank=True)

class Streak(models.Model):
    CHOICES = [("dope", "Dope"), ("profile_completion", "Profile Completion" )]

    name = models.CharField(max_length=250, null=True, blank=True)
    description =  models.TextField(null=True, blank=True)
    criteria = models.TextField(null=True, blank=True)
    points = models.FloatField(default=0)
    choice = models.CharField(max_length=50, choices=CHOICES, null=True, blank=True)

class Badge(models.Model):
    name = models.CharField(max_length=250, null=True, blank=True)
    description =  models.TextField(null=True, blank=True)
    icon = models.ImageField(upload_to='profile_images/', null=True, blank=True)
    required_points = models.FloatField(default=0)

class Profile(CommonFields):
    GENDER = [("Male", "Male"), ("Female", "Female"), ("Prefer not to say", "Prefer not to say")]
    OPEN_TO_CHOICES = [
        ('work', 'Open to Work'),
        ('internship', 'Open to Internship'),
    ]

    user_id = models.OneToOneField(CustomUser,on_delete=models.CASCADE,related_name='profile')
    name = models.CharField(max_length=250, null=True, blank=True)
    address_id = models.OneToOneField(UserAddress,on_delete=models.CASCADE,related_name='profile_address',null=True,blank=True)
    skill_id = models.ManyToManyField(Skills, blank=True, related_name='user_skills')
    streak = models.ManyToManyField(Streak, related_name='profile_streak', blank=True)
    badge = models.ManyToManyField(Badge, related_name='profile_badge', blank=True)
    about_me = models.TextField(null=True, blank=True)
    # qualification = models.JSONField(default=list, blank=True)
    # experience = models.JSONField(default=list, blank=True)
    gender = models.CharField(max_length=20, choices=GENDER, null=True, blank=True)
    linkedin_url = models.TextField(null=True, blank=True)
    portfolio_url = models.TextField(null=True, blank=True)
    resume = models.FileField(upload_to='resumes/', null=True, blank=True)
    cover_letter = models.FileField(upload_to='coverletter/',null=True,blank=True)
    cover_text = models.TextField(null=True,blank=True)
    date_of_birth = models.DateField(null=True, blank=True)
    profile_pic = models.ImageField(upload_to='profile_images/', null=True, blank=True)
    meta_data = models.JSONField(blank=True, null=True)
    willing_to_relocate = models.BooleanField(default=False)
    resume_uploaded_at = models.DateTimeField(null=True, blank=True)
    completion_percentage = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    open_to = models.CharField(max_length=20, choices=OPEN_TO_CHOICES, null=True, blank=True)
    points = models.FloatField(default=0)
    streak_value = models.FloatField(default=0)

    def get_completion_percentage(self):
        total = 0
        completed = 0

        # ---- 1. Basic Info (15%) ----
        basic_weight = 15
        if all([self.user_id.first_name, self.user_id.phone_number, self.user_id.email]):
            completed += basic_weight
        total += basic_weight

        # ---- 2. Address (15%) ----
        address_weight = 15
        if self.address_id and all([
            self.address_id.address_one,
            self.address_id.pin_type,
            self.address_id.pin,
            self.address_id.state,
            self.address_id.country,
            self.address_id.city,
        ]):
            completed += address_weight
        total += address_weight

        # ---- 3. Profile Details (20%) ----
        # profile_weight = 20
        # skills = list(self.skill_id.all())  # single query for skills
        # if skills and self.about_me and self.date_of_birth:
        #     completed += profile_weight
        # total += profile_weight

        # ---- 3. skills Details (20%) ----
        skills_weight = 20
        skills = list(self.skill_id.all())  # single query for skills
        if skills:
            completed += skills_weight
        total += skills_weight

        # ---- 4. Experience (20%) ----
        exp_weight = 20
        experiences = list(getattr(self, "experience").all()[:1])  # only 1 query
        if experiences:
            exp = experiences[0]
            if all([exp.job_title, exp.company_name, exp.start_date, exp.end_date]):
                completed += exp_weight
        total += exp_weight

        # ---- 5. Education (20%) ----
        edu_weight = 20
        educations = list(getattr(self, "education_qualification").all()[:1])
        if educations:
            edu = educations[0]
            if all([edu.qualification, edu.institution, edu.start_date, edu.end_date]):
                completed += edu_weight
        total += edu_weight

        # ---- 6. Extras (10%) ----
        # extra_weight = 10
        # projects = list(getattr(self, "academic_project").all()[:1])
        # if projects:
        #     academic = projects[0]
        #     if academic.title:
        #         completed += extra_weight
        # total += extra_weight

        # ---- 7. Extra weight (10%) ----
        extra_weight = 10
        if self.about_me and self.date_of_birth:
            completed += extra_weight
        total += extra_weight

        return round((completed / total) * 100)
    
    def save(self, *args, **kwargs):
        # Save first — ensures ID exists
        super().save(*args, **kwargs)

        # NOW safe to read M2M relations
        completion = self.get_completion_percentage()

        # Only update if changed to avoid save loop
        if self.completion_percentage != completion:
            Profile.objects.filter(id=self.id).update(completion_percentage=completion)



class Experience(models.Model):
    EMPLOYMENT_TYPE_COICES = [
    ("full_time", "Full time"),
    ("part_time", "Part time"),
    ("freelancer", "Freelancer"),
    ("internship", "Internship"),
    ('contract', 'Contract'),
    ]

    profile_id = models.ForeignKey(Profile, on_delete=models.CASCADE, related_name='experience')
    job_title = models.CharField(max_length=250, null=True, blank=True)
    company_name = models.CharField(max_length=250, null=True, blank=True)
    address = models.TextField(null=True, blank=True)
    employment_type = models.CharField(max_length=15, choices=EMPLOYMENT_TYPE_COICES, null=True, blank=True)
    salary = models.FloatField(default=0)
    start_date = models.DateField(null=True, blank=True)
    end_date = models.DateField(null=True, blank=True)
    i_currently_work_here = models.BooleanField(default=False)
    description = models.TextField(null=True, blank=True)
    meta_data = models.JSONField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True, null=True, editable=False)
    updated_at = models.DateTimeField(auto_now=True, null=True)
    is_active = models.BooleanField(default=True)
    is_deleted = models.BooleanField(default=False)

    def calculate_and_update_profile_experience(self):
        """
        Helper function to calculate total years of experience and update Profile meta_data.
        Calculates from all active Experience entries for this profile.
        """
        from datetime import date
        from dateutil.relativedelta import relativedelta
        
        profile = self.profile_id
        
        # Get all active experience entries for this profile (excluding internships)
        experiences = profile.experience.filter(is_active=True, is_deleted=False).exclude(employment_type='internship')
        
        total_months = 0
        for exp in experiences:
            start = exp.start_date
            # If currently working, use today as end date
            end = date.today() if exp.i_currently_work_here else exp.end_date
            
            if start and end:
                delta = relativedelta(end, start)
                months = delta.years * 12 + delta.months
                total_months += months
        
        # Convert to years (with decimal)
        total_years = round(total_months / 12, 1)
        
        # Update profile meta_data
        if not profile.meta_data:
            profile.meta_data = {}
        
        if 'looking_for_new_role' not in profile.meta_data:
            profile.meta_data['looking_for_new_role'] = {}
        
        profile.meta_data['looking_for_new_role']['experience'] = total_years
        
        # Save profile (use update to avoid triggering save signals)
        Profile.objects.filter(id=profile.id).update(meta_data=profile.meta_data)
    
    def save(self, *args, **kwargs):
        """
        Override save to automatically update profile's total experience in meta_data
        and profile completion percentage
        """
        super().save(*args, **kwargs)
        
        # Update the profile's experience in meta_data
        try:
            self.calculate_and_update_profile_experience()
        except Exception as e:
            # Log error but don't fail the save operation
            print(f"Error updating profile experience: {e}")
        
        # Update profile completion percentage
        try:
            profile = self.profile_id
            completion = profile.get_completion_percentage()
            if profile.completion_percentage != completion:
                Profile.objects.filter(id=profile.id).update(completion_percentage=completion)
        except Exception as e:
            print(f"Error updating profile completion percentage: {e}")
    
    def delete(self, *args, **kwargs):
        """
        Override delete to recalculate profile's experience and completion percentage after deletion
        """
        profile = self.profile_id
        super().delete(*args, **kwargs)
        
        # Recalculate experience after deletion
        try:
            # Get any remaining experience entry to trigger recalculation
            remaining_exp = profile.experience.filter(is_active=True, is_deleted=False).first()
            if remaining_exp:
                remaining_exp.calculate_and_update_profile_experience()
            else:
                # No experience left, set to 0
                if not profile.meta_data:
                    profile.meta_data = {}
                if 'looking_for_new_role' not in profile.meta_data:
                    profile.meta_data['looking_for_new_role'] = {}
                profile.meta_data['looking_for_new_role']['experience'] = 0
                Profile.objects.filter(id=profile.id).update(meta_data=profile.meta_data)
        except Exception as e:
            print(f"Error updating profile experience after deletion: {e}")
        
        # Update profile completion percentage
        try:
            completion = profile.get_completion_percentage()
            if profile.completion_percentage != completion:
                Profile.objects.filter(id=profile.id).update(completion_percentage=completion)
        except Exception as e:
            print(f"Error updating profile completion percentage: {e}")


class EducationQualification(models.Model):
    QUALIFICATION_CHOICES = [
        ('sslc', 'SSLC'),
        ('+2', '+2'),
        ('ug', 'UG'),
        ('pg', 'PG'),
        ('diploma', 'Diploma'),
        ('other','Other')
    ]


    profile_id = models.ForeignKey(Profile, on_delete=models.CASCADE, related_name='education_qualification')
    qualification = models.CharField(max_length=250, choices=QUALIFICATION_CHOICES, null=True, blank=True)
    stream = models.CharField(max_length=250, null=True, blank=True)
    specialization = models.CharField(max_length=250, null=True, blank=True)
    institution = models.CharField(max_length=250, null=True, blank=True)
    university = models.CharField(max_length=250, null=True, blank=True)
    start_date = models.DateField(null=True, blank=True)
    end_date = models.DateField(null=True, blank=True)
    description = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, null=True, editable=False)
    updated_at = models.DateTimeField(auto_now=True, null=True)
    is_active = models.BooleanField(default=True)
    is_deleted = models.BooleanField(default=False)

    def save(self, *args, **kwargs):
        """
        Override save to update profile completion percentage
        """
        super().save(*args, **kwargs)
        
        # Update profile completion percentage
        try:
            profile = self.profile_id
            completion = profile.get_completion_percentage()
            if profile.completion_percentage != completion:
                Profile.objects.filter(id=profile.id).update(completion_percentage=completion)
        except Exception as e:
            print(f"Error updating profile completion percentage: {e}")
    
    def delete(self, *args, **kwargs):
        """
        Override delete to update profile completion percentage
        """
        profile = self.profile_id
        super().delete(*args, **kwargs)
        
        # Update profile completion percentage
        try:
            completion = profile.get_completion_percentage()
            if profile.completion_percentage != completion:
                Profile.objects.filter(id=profile.id).update(completion_percentage=completion)
        except Exception as e:
            print(f"Error updating profile completion percentage: {e}")

class AcademicProjects(models.Model):
    profile_id = models.ForeignKey(Profile, on_delete=models.CASCADE, related_name='academic_project')
    title = models.CharField(max_length=250,null=True,blank=True)
    description = models.TextField(null=True, blank=True)
    link = models.URLField(null=True, blank=True)

class WorkProject(models.Model):
    experience_id = models.ForeignKey(Experience, on_delete=models.CASCADE, related_name='projects')
    project_title = models.CharField(max_length=250,null=True,blank=True)
    project_link = models.URLField(null=True, blank=True)
    project_description = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, null=True, editable=False)
    updated_at = models.DateTimeField(auto_now=True, null=True)
    is_active = models.BooleanField(default=True)
    is_deleted = models.BooleanField(default=False)

class Internship(models.Model):
    profile_id = models.ForeignKey(Profile, on_delete=models.CASCADE, related_name='internship')
    internship_title = models.CharField(max_length=250, null=True, blank=True)
    description = models.TextField(null=True, blank=True)
    company_name = models.CharField(max_length=250, null=True, blank=True)
    location = models.TextField(null=True, blank=True)
    start_date = models.DateField(null=True, blank=True)
    end_date = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, null=True, editable=False)
    updated_at = models.DateTimeField(auto_now=True, null=True)
    is_active = models.BooleanField(default=True)
    is_deleted = models.BooleanField(default=False)


UPLOADED_TO_CHOICES = [
    ("education", "education"),
    ("experience", "experience"),
    ("projects", "projects"),
    ("internship", "internship"),
    ]

class UploadFiles(models.Model):    
    uploaded_to = models.CharField(max_length=10, choices=UPLOADED_TO_CHOICES, null=True, blank=True)
    uploaded_to_id = models.IntegerField(null=True, blank=True)
    file = models.FileField(upload_to='uploaded_files/', null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, null=True, editable=False)
    updated_at = models.DateTimeField(auto_now=True, null=True)
    is_active = models.BooleanField(default=True)
    is_deleted = models.BooleanField(default=False)



class Organization(models.Model):
    COMPANY_SIZE_CHOICES = [
    ('1-10', '1–10'),
    ('11-50', '11–50'),
    ('51-200', '51–200'),
    ('200+', '200+'),
]
    OWNERSHIP_CHOICES = [
        ("sole_proprietorship", "Sole Proprietorship"),
        ("partnership", "Partnership"),
        ("private_limited", "Private Limited Company"),
        ("public_limited", "Public Limited Company"),
        ("llp", "Limited Liability Partnership (LLP)"),
        ("ngo", "Non-Governmental Organization (NGO)"),
        ("trust", "Trust"),
        ("cooperative", "Co-operative Society"),
        ("government", "Government Owned"),
        ("other", "Other"),
    ]

    INDUSTRY_TYPE_CHOICES = [
        ('it','Information Technology'),
        ("telecom", "Telecommunications"),
        ("automobile", "Automobile"),
        ("construction", "Construction"),
        ("other", "Other"),

    ]
    
    user_id = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name='organization_user')
    name = models.CharField(max_length=250, null=True, blank=True)
    industry_type = models.CharField(max_length=250,choices=INDUSTRY_TYPE_CHOICES, null=True,blank=True)
    company_size = models.CharField(max_length=20,choices=COMPANY_SIZE_CHOICES,null=True,blank=True)
    location = models.CharField(max_length=250, null=True,blank=True)
    address_id = models.OneToOneField(UserAddress,on_delete=models.CASCADE,related_name='organization_address',null=True,blank=True)
    description = models.TextField(null=True, blank=True)
    phone_number = models.CharField(max_length=15, unique=True,null=True,blank=True)
    email = models.EmailField(null=True, blank=True)
    linkedin_url = models.TextField(null=True, blank=True)
    website_url = models.TextField(null=True, blank=True)
    meta_data = models.JSONField(blank=True, null=True)
    ownership_type = models.CharField(max_length=50, choices=OWNERSHIP_CHOICES,null=True,blank=True)
    tag_line = models.CharField(max_length=255,null=True,blank=True)
    profile_pic = models.ImageField(upload_to='profile_images/', null=True, blank=True) 
    # domain = models.ForeignKey('tenants.Domain', on_delete=models.CASCADE, related_name='domain_organization')
    is_active = models.BooleanField(default=True)
    is_deleted = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True, null=True, editable=False)
    updated_at = models.DateTimeField(auto_now=True, null=True)
    created_by = models.CharField(max_length=40, null=True, blank=True, editable=False)
    updated_by = models.CharField(max_length=40, null=True, blank=True, editable=False)
    


class Categories(models.Model):
    categorie_name = models.CharField(max_length=250, null=True, blank=True)
    description = models.TextField(null=True, blank=True)
    
    class Meta:
        verbose_name = "Category"
        verbose_name_plural = "Categories"

class Jobs(models.Model):
    WORK_MODE_CHOICES = [
        ('onsite' , 'Onsite'),
        ('remote', 'Remote'),
        ('hybrid', 'Hybrid'), 
    ]

    SHIFT_CHOICES = [
        ('morning', 'Morning Shift'),
        ('day', 'Day Shift'),
        ('evening', 'Evening Shift'),
        ('night-shift', 'Night Shift'),
        ('flexible', 'Flexible Shift'),
    ]

    JOB_TYPE_CHOICES = [
        ('full-time', 'Full-time'),
        ('part-time', 'Part-time'),
        ('internship', 'Internship'),
        ('freelance', 'Freelance'),
        ('contract', 'Contract'),
    ]

    EDUCATION_LEVEL_CHOICES = [
        ('sslc', 'SSLC'),
        ('+2', '+2'),
        ('ug', 'UG'),
        ('pg', 'PG'),
        ('diploma', 'Diploma'),
        ('other','Other')
    ]

    JOB_STATUS_CHOICES =[
        ('active','Active'),
        ('expired','Expired'),
        ('draft','Draft'),
        ('closed','Closed'),
        ('hold','Hold'),
        ('deleted','Deleted'),
    ]

    org_id = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name='organization_job')
    skills_id = models.ManyToManyField(Skills,related_name='jobs',blank=True)
    tags_id = models.ManyToManyField(Tags,related_name='job_tags',blank=True)
    categories_id = models.ForeignKey(Categories,on_delete=models.SET_NULL,related_name='jobs',null=True,blank=True)
    name = models.CharField(max_length=350, null=True, blank=True)
    description = models.TextField(null=True, blank=True)
    job_type = models.CharField(max_length=250, choices=JOB_TYPE_CHOICES, null=True, blank=True)
    location = models.CharField(max_length=300, null=True, blank=True)
    meta_data = models.JSONField(default=dict,blank=True, null=True) 
    is_active = models.BooleanField(default=True)
    is_deleted = models.BooleanField(default=False)
    # created_at = models.DateTimeField(auto_now_add=True, null=True, editable=False)
    created_at = models.DateTimeField(default=timezone.now, null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True, null=True)
    created_by = models.CharField(max_length=40, null=True, blank=True, editable=False)
    updated_by = models.CharField(max_length=40, null=True, blank=True, editable=False)
    uid = models.CharField(max_length=300,editable=False)
    work_mode = models.CharField(max_length=100,choices=WORK_MODE_CHOICES,null=True,blank=True)
    willing_to_relocate = models.BooleanField(default=False)
    enable_chat = models.BooleanField(default=True)
    shift = models.CharField(max_length=100,choices=SHIFT_CHOICES,null=True,blank=True)
    expected_start_date = models.DateField(null=True, blank=True)
    deadline = models.DateField(null=True,blank=True)
    min_salary = models.FloatField(null=True, blank=True, default=None)
    max_salary = models.FloatField(null=True, blank=True, default=None)
    # tags_field = models.JSONField(blank=True, null=True)
    required_from_experience = models.CharField(max_length=300,null=True,blank=True)
    required_to_experience = models.CharField(max_length=300,null=True,blank=True)
    is_draft = models.BooleanField(default=False)
    education_level = models.CharField(max_length=250, choices=EDUCATION_LEVEL_CHOICES,null=True,blank=True)
    languages_id = models.ManyToManyField(Languages,related_name='languages',blank=True)
    job_status = models.CharField(max_length=100,choices=JOB_STATUS_CHOICES,null=True,blank=True)
    closed_at = models.DateTimeField(null=True, blank=True)
    hold_on = models.DateTimeField(null=True, blank=True)
    state = models.CharField(max_length=200, null=True, blank=True)
    country = models.CharField(max_length=200, null=True, blank=True)
    is_repost = models.BooleanField(default=False)
    dope_test = models.BooleanField(default=False)

    class Meta:
        verbose_name = "Job"
        verbose_name_plural = "Jobs"

    def check_and_expire(self):
        """Check if deadline passed and expire job"""
        if self.deadline and self.deadline < timezone.now().date():
            self.job_status = "expired"
            self.save(update_fields=["job_status", "updated_at"])

class AppliedJobs(models.Model):
    STATUS_CHOICES = [
        ('applied', 'Applied'),
        ('review', 'Under Review'), 
        ('shortlisted', 'Shortlisted'),
        ('interviewscheduled', 'Interview Scheduled'),
        ('hired', 'Hired'),
        ('rejected', 'Rejected'),  
    ]

    user_id = models.ForeignKey(
        CustomUser,
        on_delete=models.CASCADE,
        related_name='applied_jobs'
    )
    job_id = models.ForeignKey(Jobs, on_delete=models.CASCADE, related_name='applied_job')
    status = models.CharField(max_length=20,choices=STATUS_CHOICES,null=True,blank=True)
    reason = models.JSONField(default=True,null=True,blank=True)
    status_history = models.JSONField(default=list, null=True,blank=True)
    uuid = models.UUIDField(default=uuid.uuid4, editable=False)
    is_active = models.BooleanField(default=True)
    is_deleted = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True, null=True, editable=False)
    updated_at = models.DateTimeField(auto_now=True, null=True)
    created_by = models.CharField(max_length=40, null=True, blank=True, editable=False)
    updated_by = models.CharField(max_length=40, null=True, blank=True, editable=False)
    applied_at = models.DateTimeField(null=True, blank=True)
    
    def add_status_change(self, new_status,reason=None):
        """
        Add a status change to the history.
        
        Args:
            new_status: The new status value
            changed_by: User ID or identifier who made the change
            notes: Optional notes about the status change
        """
        if self.status_history is None:
            self.status_history = []
            
        history_entry = {
            'status': new_status,
            'timestamp': timezone.now().isoformat()
        }
       
        if reason:
            history_entry["details"] = reason

        self.status_history.append(history_entry)
        self.status = new_status
    
    def get_status_history(self):
        """
        Get the complete status history with parsed timestamps.
        
        Returns:
            List of status change dictionaries
        """
        return self.status_history if self.status_history else []

class SavedJob(CommonFields):
    user_id = models.ForeignKey(CustomUser,on_delete=models.CASCADE,related_name='saved_jobs')
    job_id = models.ForeignKey(Jobs, on_delete=models.CASCADE,null=True,blank=True,related_name="customuser_set")
    uuid = models.UUIDField(default=uuid.uuid4, editable=False)

class LogDB(models.Model):
    api = models.CharField(max_length=500)
    error = models.TextField()  
    created_at = models.DateTimeField(auto_now_add=True,null=True,blank=True)

class Notification(models.Model):
    NOTIFICATION_TYPES = (
        ('job_application', 'Job Application'),
        ('application_update', 'Application Status Update'),
        ('job_match','Job Match'),
        ('profile_view','Profile View')
    )
    
    recipient = models.ForeignKey('CustomUser',on_delete=models.CASCADE,related_name='notifications_received')
    sender = models.ForeignKey('CustomUser',on_delete=models.CASCADE,related_name='notifications_sent')
    notification_type = models.CharField(max_length=150,choices=NOTIFICATION_TYPES)
    message = models.TextField()
    job = models.ForeignKey('Jobs', on_delete=models.CASCADE, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, null=True, editable=False)
    is_read = models.BooleanField(default=False)


    

