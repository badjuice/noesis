from django.urls import path

from . import views

urlpatterns = [
    path("", views.data_page, name="data"),
    path("export/", views.data_export, name="data_export"),
    path("import/", views.data_import, name="data_import"),
    path("import/confirm/", views.data_import_confirm, name="data_import_confirm"),
    path("clear/", views.data_clear, name="data_clear"),
    path("snapshot/", views.snapshot_download, name="snapshot_download"),
    path("snapshot/restore/", views.snapshot_restore, name="snapshot_restore"),
]
