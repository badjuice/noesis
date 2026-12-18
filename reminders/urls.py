from django.urls import path

from . import views

urlpatterns = [
    path("", views.reminder_list, name="reminder_list"),
    path("<int:pk>/", views.reminder_edit, name="reminder_edit"),
    path("<int:pk>/done/", views.reminder_done, name="reminder_done"),
    path("<int:pk>/snooze/", views.reminder_snooze, name="reminder_snooze"),
    path("<int:pk>/delete/", views.reminder_delete, name="reminder_delete"),
]
