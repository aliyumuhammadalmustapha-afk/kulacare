from django.urls import path
from . import views

app_name = "field_app"

urlpatterns = [
    path("app/", views.pwa_shell, name="shell"),
    path("app/login/", views.pwa_login, name="login"),
    path("manifest.json", views.manifest_json, name="manifest"),
    path("sw.js", views.service_worker, name="sw"),
]
