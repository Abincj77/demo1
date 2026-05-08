from celery import shared_task
from django.utils import timezone
from .models import Jobs, Profile, Streak, Badge
from django.conf import settings
from django.core.mail import EmailMessage
from django.db import transaction
from customer.dependencies import create_log_db

@shared_task
def expire_old_jobs():
    """
    Automatically mark jobs as 'expired' if deadline is past and still active.
    """
    # create_log_db('from_celery','testing celery')
    print("entered celery task")
    now = timezone.now().date()
    expired_jobs = Jobs.objects.filter(deadline__lt=now, job_status='active',is_active=True,is_draft=False)
    
    print(f"expired-jobs : {[job.name for job in expired_jobs]}")
    count = expired_jobs.update(job_status='expired')

    print("completed the task")
    return f"{count} jobs marked as expired."

@shared_task
def send_email_otp(email,otp):
    """
    Sends an OTP to the user's email using SMTP with HTML body content directly in the function.
    """
    try:
        # Generate a 6-digit OTP
        otp=otp
        # Email content
        subject = "Jobzitr Login OTP"
        from_email = settings.EMAIL_HOST_USER  # Ensure this is configured in settings.py
        recipient_list = [email]
 
        # Email body with HTML
        email_body = f"""
        <!DOCTYPE html>
        <html lang="en">
        <head>
            <meta charset="UTF-8">
            <meta name="viewport" content="width=device-width, initial-scale=1.0">
            <title>OTP for Jobzitr Login</title>
            <style>
                body {{
                    font-family: Arial, sans-serif;
                    background-color: #f7f7f7;
                    color: #333;
                    padding: 20px;
                    margin: 0;
                }}
                .container {{
                    max-width: 600px;
                    background-color: #ffffff;
                    padding: 20px;
                    border-radius: 8px;
                    box-shadow: 0 4px 6px rgba(0, 0, 0, 0.1);
                    margin: 0 auto;
                }}
                .header {{
                    text-align: center;
                    margin-bottom: 20px;
                }}
                .header h1 {{
                    color: #4CAF50;
                }}
                .otp-code {{
                    font-size: 28px;
                    color: #4CAF50;
                    font-weight: bold;
                    text-align: center;
                    margin: 20px 0;
                }}
                .footer {{
                    text-align: center;
                    margin-top: 30px;
                    font-size: 12px;
                    color: #888;
                }}
                .footer a {{
                    color: #4CAF50;
                    text-decoration: none;
                }}
            </style>
        </head>
        <body>
            <div class="container">
                <div class="header">
                    <h1>Jobzitr</h1>
                </div>
                <p>Hi,</p>
                <p>We received a request to log in to your account. Please use the following One-Time Password (OTP) to complete your login:</p>
 
                <div class="otp-code">{otp}</div>
 
                <p>This OTP is valid for the next 5 minutes. If you did not request this, please ignore this email.</p>
 
                <p>If you need assistance, feel free to reach out to us at <a href="mailto:jobzitr@gksinfotech.co.in">jobzitr@gksinfotech.co.in</a>.</p>
 
                <div class="footer">
                    <p>Thank you,<br>The Jobzitr Team</p>
                </div>
            </div>
        </body>
        </html>
        """
 
        # Create the email message
        email_message = EmailMessage(subject, email_body, from_email, recipient_list)
        email_message.content_subtype = "html"  # Specify the email as HTML
 
        # Send the email
        email_message.send(fail_silently=False)
 
        print(f"OTP email sent to {email}")
    except Exception as e:
        print(f"Failed to send OTP email: {e}")

@shared_task
def update_profile_completion_streak():
    print("Entered profile-completion-streak")

    streak_obj = Streak.objects.filter(choice="profile_completion").first()
    if not streak_obj:
        return "Streak not found"

    # profiles = Profile.objects.filter(is_active=True)

    profiles = Profile.objects.filter(is_active=True,completion_percentage__gte=80).exclude(streak=streak_obj)

    updated_profiles = 0

    for profile in profiles:

        # Skip if completion < 80%
        # if profile.completion_percentage < 80:
        #     continue

        # # Skip if streak already given
        # if profile.streak.filter(id=streak_obj.id).exists():
        #     continue

        # Safe update
        with transaction.atomic():
            profile.streak.add(streak_obj)
            profile.points += streak_obj.points
            profile.streak_value += 1
            profile.save()

            updated_profiles += 1


    return f"Updated streak for {updated_profiles} profiles"

@shared_task
def assign_badges_to_profiles():
     print("entered badge assigner task")
     profiles = Profile.objects.filter(is_active=True).prefetch_related('badge')

     for profile in profiles:

        # IDs of already assigned badges (no DB hit because of prefetch)
        awarded_badge_ids = set(
            profile.badge.values_list('id', flat=True)
        )

        eligible_badges = Badge.objects.filter(required_points__lte=profile.points).exclude(
            id__in=awarded_badge_ids
        )

        for badge in eligible_badges:
            print(f"profile-points : {profile.points}, badge-points: {badge.required_points}")

            # Award badge
            with transaction.atomic():
                profile.badge.add(badge)
                profile.save()

@shared_task
def update_dope_test_streak():
    print("Entered dope-test streak")

    streak_obj = Streak.objects.filter(choice="dope").first()
    print(f"streak-obj : {streak_obj}")
    if not streak_obj:
        return "Streak not found"

    profiles = Profile.objects.filter(is_active=True,meta_data__dope_data__status="completed").exclude(streak=streak_obj)
    print(f"profiles : {profiles}")
    updated_profiles = 0
    for profile in profiles:
        with transaction.atomic():
            profile.streak.add(streak_obj)

            # Add streak points to user profile points
            profile.points += streak_obj.points
            
            # Increment streak value
            profile.streak_value += 1
            
            profile.save()

    return f"Streak updated for {updated_profiles} profiles"
        

        
        
        


    


