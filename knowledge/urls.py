from django.urls import path

from . import views

urlpatterns = [
    path("", views.article_list, name="article_list"),
    path("new/", views.article_edit, name="article_new"),
    path("<int:pk>/", views.article_detail, name="article_detail"),
    path("<int:pk>/edit/", views.article_edit, name="article_edit"),
    path("<int:pk>/delete/", views.article_delete, name="article_delete"),
    path("<int:pk>/history/", views.article_history, name="article_history"),
    path("<int:pk>/history/<int:rev>/restore/", views.article_restore, name="article_restore"),
]
