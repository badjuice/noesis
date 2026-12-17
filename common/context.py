from django.conf import settings


def app_info(request):
    return {"app_version": settings.VERSION, "org_name": settings.ORG_NAME}
