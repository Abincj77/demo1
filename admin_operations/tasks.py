from celery import shared_task
from django.utils import timezone
from customer.models import Profile,Notification,CustomUser,Jobs
from customer.dependencies import create_log_db
from django.db import transaction
from datetime import timedelta

@shared_task
def NotificationCreation(user_id, job_id, skill_ids, job_name, sender_name):
    try:
        print("Entered notification creation task")
        matched_profiles = (
            Profile.objects.filter(skill_id__in=skill_ids, is_active=True)
            .select_related('user_id')
            .distinct()
        )

        notifications = [
            Notification(
                recipient=profile.user_id,
                sender_id=user_id,
                message=f"New job matching your skills posted by {sender_name}: {job_name}",
                job_id=job_id,
                notification_type='job_match'
            )
            for profile in matched_profiles
        ]

        if notifications:
            with transaction.atomic():
                Notification.objects.bulk_create(notifications)

        print(f"Completed notification creation task, total: {len(notifications)} notifications")

    except Exception as e:
        print("Error in NotificationCreation:", str(e))
        return str(e)
    
@shared_task
def notify_candidate_profile_view(employer_id,candidate_id):
    try:
        employer = CustomUser.objects.get(id=employer_id)
        candidate = CustomUser.objects.get(id=candidate_id)

        existing = Notification.objects.filter(sender=employer,recipient=candidate,notification_type='profile_view',created_at__gte=timezone.now() - timedelta(hours=24)).exists()

        if not existing:
            Notification.objects.create(sender=employer,recipient=candidate,notification_type='profile_view',
                                        message=f"{employer.first_name} has viewed your profile")
    except Exception as e:
        print(f"Notification creation failed : {e}")
        

