from django.contrib.auth import views as auth_views
from django.urls import path

from . import views
from .forms import LoginForm

urlpatterns = [
    path("setup/", views.setup, name="setup"),
    path("setup/restore/", views.setup_restore, name="setup_restore"),
    path("login/", views.LoginView.as_view(authentication_form=LoginForm), name="login"),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("password/", auth_views.PasswordChangeView.as_view(template_name="accounts/password.html", success_url="/preferences/"), name="password_change"),
    path("preferences/", views.preferences, name="preferences"),
    path("preferences/appearance/", views.set_appearance, name="set_appearance"),
    path("preferences/logout-others/", views.logout_others, name="logout_others"),
    path("preferences/people/", views.person_add, name="person_add"),
    path("preferences/people/<int:pk>/", views.person_save, name="person_save"),
]
