from django.conf import settings

from .models import Technician


def app_info(request):
    """Values every page needs: app version and the 'logged-in' technician.

    The proof of concept has no login; technician #1 plays the current user.
    """
    return {
        "app_version": settings.NOESIS_VERSION,
        "me": Technician.objects.order_by("id").first(),
    }
