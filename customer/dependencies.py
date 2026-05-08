from django.utils import timezone
from .models import LogDB, UploadFiles
from django.conf import settings
from django.core.mail import EmailMessage
from rest_framework.exceptions import ValidationError
from datetime import datetime
from collections import defaultdict
from rest_framework import serializers


def create_log_db(api, error):
    LogDB.objects.create(api=api,error=error)

def flatten_error_message(exc):
    """
    Flattens DRF ValidationError or general Exception into readable string(s).
    """
    if isinstance(exc, ValidationError):
        errors = exc.detail  # use .detail to get the dictionary
    else:
        return str(exc)

    flattened = []
    if isinstance(errors, dict):
        for field, messages in errors.items():
            for msg in messages:
                message = str(msg).replace("This field", field)
                flattened.append(message)
        return ", ".join(flattened)
    elif isinstance(errors, list):  # Sometimes it's a list of messages
        return ", ".join(str(msg) for msg in errors)
    else:
        return str(errors)
    

def time_ago(created_at):
    """Return a human-readable time ago string for the given timestamp."""
    if not created_at:
        return None

    now = timezone.now()
    delta = now - created_at
    seconds = delta.total_seconds()

    if seconds < 60:
        return "Just now"
    elif seconds < 3600:
        minutes = int(seconds // 60)
        return f"{minutes} minute{'s' if minutes > 1 else ''} ago"
    elif seconds < 86400:
        hours = int(seconds // 3600)
        return f"{hours} hour{'s' if hours > 1 else ''} ago"
    elif seconds < 604800:
        days = int(seconds // 86400)
        return f"{days} day{'s' if days > 1 else ''} ago"
    elif seconds < 2592000:
        weeks = int(seconds // 604800)
        return f"{weeks} week{'s' if weeks > 1 else ''} ago"
    else:
        months = int(seconds // 2592000)
        return f"{months} month{'s' if months != 1 else ''} ago"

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

# def validate_mandatory_fields(data,fields_list):
#     res = next((key for key in fields_list if data.get(key) is None or data.get(key) == ""), None)
#     if res:
#         return res.replace('_',' ')
    
# def validate_mandatory_fields_in_patch(data,fields_list):
#     res = next((key for key in fields_list if key in data and data.get(key) is None or data.get(key) == ""), None)
#     if res:
#         return res.replace('_',' ')

def validate_mandatory_fields(data, fields_list):
    field_name_map = {
        'categories_id': 'Category',
    }
    # missing = [key.replace('_', ' ').capitalize() for key in fields_list if not data.get(key)]
    # return missing if missing else None
    missing = []
    for key in fields_list:
        value = data.get(key)
        if value is None or value == "" or (isinstance(value, list) and len(value) == 0):
            display_name = field_name_map.get(key, key.replace('_', ' ').capitalize())
            missing.append(display_name)

    return missing if missing else None


# def validate_mandatory_fields_in_patch(data, fields_list):
#     missing = [
#         key.replace('_', ' ').capitalize()
#         for key in fields_list
#         if key in data and (data.get(key) is None or data.get(key) == "" or (isinstance(data.get(key), list) and len(data.get(key)) == 0))
#     ]
#     return missing if missing else None

def validate_mandatory_fields_in_patch(data, fields_list, nested_fields=None):
    missing = []

    # Field name mapping for specific fields
    field_name_map = {
        'address_one': 'Street address',
        'qualification' : 'Level of education',
        'address': 'City, State',
        'ctc': 'Current CTC',
        'categories_id': 'Category',
    }
    
    # Check top-level fields
    for key in fields_list:
        if key in data and (data.get(key) is None or data.get(key) == "" or  
                           (isinstance(data.get(key), list) and len(data.get(key)) == 0)):
            display_name = field_name_map.get(key, key.replace('_', ' ').capitalize())
            # missing.append(key.replace('_', ' ').capitalize())
            missing.append(display_name)
    
    # Check nested fields for specified keys
    if nested_fields:
        for parent_key, subfields in nested_fields.items():
            if parent_key in data and isinstance(data[parent_key], dict):
                parent_data = data[parent_key]
                for key in subfields:
                    if key not in parent_data or parent_data.get(key) is None or parent_data.get(key) == "":
                        # missing.append(f"{parent_key.replace('_', ' ').capitalize()} {key.replace('_', ' ').capitalize()}")
                        display_name = field_name_map.get(key, key.replace('_', ' ').capitalize())
                        missing.append(display_name)
    
    return missing if missing else None
    

def parse_month_year(value):
    if value:
        try:
            return datetime.strptime(value, "%Y-%m").date()
        except ValueError:
            raise Exception(f"Invalid date format. Expected YYYY-MM, got: {value}")
    return None

        # if value:
        #     return datetime.strptime(value, "%Y-%m").date()
        # return None

def get_choices(choices): 
    return [value for _, value in choices]

# def choice_from_label(value, choices):
#     """
#     Convert user-friendly label to Django model choice value.
    
#     Args:
#         value (str): The user-friendly label (case-insensitive match allowed).
#         choices (list/tuple): Choices from the Django model field.

#     Returns:
#         str: The internal DB value matching the label.

#     Raises:
#         ValidationError: If no matching choice is found.
#     """
#     if value is None:
#         return None

#     value = str(value).strip().lower()

#     for db_value, display_label in choices:
#         if str(display_label).strip().lower() == value:
#             return db_value

#     raise Exception(f"'{value}' is not a valid choice. Allowed: {[label for _, label in choices]}")

def choice_from_label(value, choices):
    """
    Convert user input (DB value or user-friendly label) to Django model choice value.
    
    Args:
        value (str): Either the DB value or user-friendly label (case-insensitive).
        choices (list/tuple): Django model choices.

    Returns:
        str: The internal DB value.

    Raises:
        ValidationError: If no match is found.
    """
    if value is None:
        return None

    value = str(value).strip().lower()

    for db_value, display_label in choices:
        # ✅ Match either DB value or display label
        if str(db_value).strip().lower() == value or str(display_label).strip().lower() == value:
            return db_value

    allowed = [f"{db} ({label})" for db, label in choices]
    raise Exception(f"'{value}' is not a valid choice. Allowed: {allowed}")

def attach_uploads(profile):
    """
    Efficiently attaches UploadFiles to experience and education records
    in the given Profile instance.

    - Performs only 2 queries for uploads (experience + education).
    - Attaches a `.files` attribute to each experience and education instance.
    """
    if not profile:
        return

    # Collect all IDs from related models
    edu_list = list(profile.education_qualification.all())
    exp_list = list(profile.experience.all())

    edu_ids = [edu.id for edu in edu_list]
    exp_ids = [exp.id for exp in exp_list]

    # Exit early if no related data
    if not edu_ids and not exp_ids:
        return

    # Fetch all related uploads in 1 query for each type
    uploads = UploadFiles.objects.filter(uploaded_to_id__in=(edu_ids + exp_ids))

    # Group uploads by uploaded_to_id
    uploads_map = defaultdict(list)
    for upload in uploads:
        uploads_map[upload.uploaded_to_id].append(upload)

    # Attach uploads to each instance
    for edu in edu_list:
        edu.files = uploads_map.get(edu.id, [])
    for exp in exp_list:
        exp.files = uploads_map.get(exp.id, [])


def choice_label(value, choices):
    if value is None:
        raise Exception("choice can't be null")

    for db_value, display_label in choices:
        if value == db_value or value == display_label:
            return db_value
    raise Exception(f"Invalid choice '{value}'")
