from django.urls import path

from . import views

urlpatterns = [
    path("csrf/", views.csrf, name="auth-csrf"),
    path("login/", views.login, name="auth-login"),
    path("login/code/", views.login_code, name="auth-login-code"),
    path("logout/", views.logout, name="auth-logout"),
    path("me/", views.me, name="auth-me"),
    path("password/", views.change_password, name="auth-password"),
    path("preferences/", views.preferences, name="auth-preferences"),
]
