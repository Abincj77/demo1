from django.contrib import admin
from .models import *

# from .models import Jobs , Skills

# Register your models here.

# admin.site.register(Jobs)
# admin.site.register(Skills)

class InterviewScheduleAdmin(admin.ModelAdmin):
    list_display = ('id','job','user','interview_type')

admin.site.register(InterviewSchedule,InterviewScheduleAdmin)
