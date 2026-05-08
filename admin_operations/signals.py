from django.db.models.signals import post_delete
from django.dispatch import receiver
from admin_operations.models import Jobs, Skills
from customer.models import Applied_Jobs, Saved_Job, Profile
from django.db import connection

@receiver(post_delete, sender=Jobs)
def delete_related_jobs(sender, instance, **kwargs):
    # Switch to public schema
    connection.set_schema_to_public()
    
    # Clean Applied_Jobs
    Applied_Jobs.objects.filter(job_id__contains=[instance.uid]).delete()
    
    # Clean Saved_Job (if list of IDs stored in JSON)
    for saved in Saved_Job.objects.all():
        if instance.id in saved.job_id:
            saved.job_id.remove(instance.uid)
            saved.save()

@receiver(post_delete, sender=Skills)
def delete_related_skills(sender, instance, **kwargs):
    connection.set_schema_to_public()
    
    # removing skil_ids
    for profile in Profile.objects.all():
        if instance.id in profile.skill_id:
            profile.skill_id.remove(instance.uid)
            profile.save()
