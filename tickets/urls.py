from django.urls import path

from . import views

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("overview/", views.overview, name="overview"),
    path("tickets/", views.ticket_list, name="ticket_list"),
    path("tickets/new/", views.ticket_edit, name="ticket_new"),
    path("tickets/reuse/", views.reuse_text, name="ticket_reuse"),
    path("tickets/mention/", views.ticket_mention, name="ticket_mention"),
    path("tickets/<int:number>/", views.ticket_detail, name="ticket_detail"),
    path("tickets/<int:number>/edit/", views.ticket_edit, name="ticket_edit"),
    path("tickets/<int:number>/peek/", views.ticket_peek, name="ticket_peek"),
    path("tickets/<int:number>/print/", views.print_form, name="ticket_print"),
    path("tickets/<int:number>/log/", views.add_log, name="ticket_add_log"),
    path("tickets/<int:number>/log/<int:pk>/", views.edit_log, name="ticket_edit_log"),
    path("tickets/<int:number>/status/", views.set_status, name="ticket_status"),
    path("tickets/<int:number>/assign/", views.assign, name="ticket_assign"),
    path("tickets/<int:number>/star/", views.toggle_star, name="ticket_star"),
    path("tickets/<int:number>/links/", views.add_link, name="ticket_add_link"),
    path("tickets/<int:number>/links/<int:pk>/remove/", views.remove_link, name="ticket_remove_link"),
    path("tickets/<int:number>/articles/", views.link_article, name="ticket_link_article"),
    path("tickets/<int:number>/articles/<int:pk>/remove/", views.unlink_article, name="ticket_unlink_article"),
    path("tickets/<int:number>/files/", views.upload_file, name="ticket_upload"),
    path("tickets/<int:number>/files/<int:pk>/delete/", views.delete_file, name="ticket_delete_file"),
    path("tickets/<int:number>/files/edit/", views.edit_files, name="ticket_edit_files"),
    path("tickets/<int:number>/files/order/", views.order_files, name="ticket_order_files"),
    path("tickets/<int:number>/files/groups/<int:pk>/ungroup/", views.ungroup_files, name="ticket_ungroup_files"),
]
