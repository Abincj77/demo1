from celery.schedules import crontab

CUSTOMER_SCHEDULE = {
    'expire-jobs-daily': {
        'task': 'customer.tasks.expire_old_jobs',
        # 'schedule': crontab(hour=0, minute=0),
        'schedule': crontab(minute='*/1'),  # runs every 1 minute
    },
    'profile-completion-streak': {
        'task': 'customer.tasks.update_profile_completion_streak',
        'schedule': crontab(minute='*/1'),  # runs every 1 minute
    },
    'badge_assigner': {
        'task': 'customer.tasks.assign_badges_to_profiles',
        'schedule': crontab(minute='*/1'),  # runs every 1 minute
    },
    'dope_test_streak': {
        'task': 'customer.tasks.update_dope_test_streak',
        'schedule': crontab(minute='*/1'),  # runs every 1 minute
    },

}




BEAT_SCHEDULE = {
    **CUSTOMER_SCHEDULE
}