from django.urls import path

from core import views

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("tickets/", views.ticket_list, name="ticket_list"),
    path("tickets/<int:number>/", views.ticket_detail, name="ticket_detail"),
    path("tickets/<int:number>/log/", views.add_log, name="add_log"),
    path("tickets/<int:number>/status/", views.set_status, name="set_status"),
    path("tickets/<int:number>/star/", views.toggle_star, name="toggle_star"),
    path("markdown/preview/", views.markdown_preview, name="markdown_preview"),
]
