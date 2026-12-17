from django.urls import path

from . import views

urlpatterns = [
    path("", views.equipment_list, name="equipment_list"),
    path("new/", views.equipment_edit, name="equipment_new"),
    path("picker/", views.equipment_picker, name="equipment_picker"),
    path("<int:pk>/", views.equipment_detail, name="equipment_detail"),
    path("<int:pk>/edit/", views.equipment_edit, name="equipment_edit"),
    path("<int:pk>/archive/", views.equipment_archive, name="equipment_archive"),
]
