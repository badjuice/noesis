from django.urls import path

from . import views

urlpatterns = [
    path("upload/", views.upload, name="upload"),
    path("preview/", views.preview, name="markdown_preview"),
    path("task/", views.toggle_task, name="toggle_task"),
    path("a/<int:pk>/", views.serve_attachment, name="attachment"),
    path("a/<int:pk>/preview/", views.serve_preview, name="attachment_preview"),
    path("a/<int:pk>/thumb/", views.serve_thumbnail, name="attachment_thumbnail"),
    path("a/<int:pk>/info/", views.file_info, name="attachment_info"),
    path("a/<int:pk>/<str:name>", views.serve_attachment, name="attachment_named"),
    path("<path:path>", views.serve_media, name="media"),
]
