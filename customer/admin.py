from django.contrib import admin

# Register your models here.

from .models import *

class UserAdmin(admin.ModelAdmin):
    list_display = ('id', 'first_name', 'phone_number')

class JobAdmin(admin.ModelAdmin):
    list_display = ('id', 'name', 'org_id')

class OrganizationAdmin(admin.ModelAdmin):
    list_display = ('id', 'name')

class SavedjobAdmin(admin.ModelAdmin):
    list_display = ('id', 'user_id', 'job_id')

class AppliedJobAdmin(admin.ModelAdmin):
    list_display = ('id', 'user_id', 'job_id')

class ProfileAdmin(admin.ModelAdmin):
    list_display = ('id', 'user_id', 'name')

class ExperienceAdmin(admin.ModelAdmin):
    list_display = ('id', 'profile_id')

class NotificationAdmin(admin.ModelAdmin):
    list_display = ('id','message', 'recipient', 'sender')

class LogDBAdmin(admin.ModelAdmin):
    list_display = ('id', 'error','created_at')




admin.site.register(Organization,OrganizationAdmin)
admin.site.register(AppliedJobs,AppliedJobAdmin)
admin.site.register(SavedJob,SavedjobAdmin)
admin.site.register(CustomUser,UserAdmin)
admin.site.register(UserAddress)
admin.site.register(Jobs,JobAdmin)
admin.site.register(Categories)
admin.site.register(Skills)
admin.site.register(Experience,ExperienceAdmin)
admin.site.register(EducationQualification)
admin.site.register(WorkProject)
admin.site.register(UploadFiles)
admin.site.register(Profile,ProfileAdmin)
admin.site.register(LogDB, LogDBAdmin)
admin.site.register(Notification,NotificationAdmin)
admin.site.register(Streak)
admin.site.register(Badge)
 
