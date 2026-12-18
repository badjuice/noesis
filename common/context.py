from django.conf import settings


def app_info(request):
    user = getattr(request, "user", None)

    def reminders_due():
        """For the sidebar badge; counted only when a template asks."""
        from reminders.models import Reminder

        return Reminder.objects.filter(owner=user).due().count() if user and user.is_authenticated else 0

    return {"app_version": settings.VERSION, "org_name": settings.ORG_NAME, "reminders_due": reminders_due}
