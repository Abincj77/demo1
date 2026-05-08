from django.db import models
import uuid
# from customer.models import Organization
from customer.models import *

# class Skills(models.Model):
#     skills_name = models.CharField(max_length=250, null=True, blank=True)
#     uid = models.CharField(max_length=300,editable=False)
    
#     class Meta:
#         verbose_name = "Skill"
#         verbose_name_plural = "Skills"

# class Categories(models.Model):
#     categorie_name = models.CharField(max_length=250, null=True, blank=True)
#     description = models.TextField(null=True, blank=True)
    
#     class Meta:
#         verbose_name = "Category"
#         verbose_name_plural = "Categories"

# class Jobs(models.Model):
#     org_id = models.IntegerField(editable=False)
#     skills_id = models.ManyToManyField(
#        Skills,
#         related_name='jobs',
#         blank=True
#     )
#     categories_id = models.ForeignKey(
#         Categories,
#         on_delete=models.CASCADE,
#         related_name='jobs'
#     )
#     name = models.CharField(max_length=350, null=True, blank=True)
#     description = models.TextField(null=True, blank=True)
#     job_type = models.CharField(max_length=250, null=True, blank=True)
#     location = models.CharField(max_length=300, null=True, blank=True)
#     meta_data = models.JSONField(blank=True, null=True)
#     is_active = models.BooleanField(default=True)
#     is_deleted = models.BooleanField(default=False)
#     created_at = models.DateTimeField(auto_now_add=True, null=True, editable=False)
#     updated_at = models.DateTimeField(auto_now=True, null=True)
#     created_by = models.CharField(max_length=40, null=True, blank=True, editable=False)
#     updated_by = models.CharField(max_length=40, null=True, blank=True, editable=False)
#     uid = models.CharField(max_length=300,editable=False)

#     class Meta:
#         verbose_name = "Job"
#         verbose_name_plural = "Jobs"

class BugReport(models.Model):
    org_id = models.ForeignKey('customer.Organization', on_delete=models.CASCADE, related_name='bug_report')
    bug_title = models.CharField(max_length=250,null=True,blank=True)
    bug_description = models.TextField(null=True, blank=True)
    file = models.FileField(upload_to='bug_reports/',null=True,blank=True)


class InterviewSchedule(models.Model):

    INTERVIEW_TYPES = (
        ("phone", "Phone Call"),
        ("video", "Video Call"),
        ("in_person", "In-Person"),
    )

    INTERVIEW_STATUS = (
        ("pending","Pending Confirmation"),
        ("confirmed","Confirmed"),
        ("reschedule_requested","Reschedule Requested"),
        ("rescheduled","Rescheduled"),
        ("rescheduled_confirmed","Rescheduled & Confirmed"),
        ("interview_cancelled","Interview Cancelled"),
        ("request_cancelled","Request Cancelled"),
        ("completed","Completed")
    )

    job = models.ForeignKey(Jobs, on_delete=models.CASCADE, related_name="interview_schedules")
    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name="interview_schedules")
    interview_type = models.CharField(max_length=20, choices=INTERVIEW_TYPES)
    interview_date = models.DateField()
    interview_time = models.TimeField()
    reschedule_reason = models.TextField(null=True, blank=True)
    is_interview_active = models.BooleanField(default=False) 
    contact_person_name = models.CharField(max_length=255)
    contact_person_role = models.CharField(max_length=255)
    interview_status = models.CharField(max_length=30, choices=INTERVIEW_STATUS,default="pending", null=True, blank=True)
    meeting_link = models.URLField(null=True, blank=True)
    joining_instructions = models.TextField(null=True, blank=True)
    office_address = models.CharField(max_length=500, null=True, blank=True)
    map_location_link = models.URLField(max_length=1000, null=True, blank=True)
    visitor_instructions = models.TextField(null=True, blank=True)
    additional_notes = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.interview_type} - {self.job} - {self.user}"
