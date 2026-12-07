from django.urls import path
from . import views

app_name = "dashboard"

urlpatterns = [
    path("login/", views.dashboard_login, name="login"),
    path("logout/", views.dashboard_logout, name="logout"),
    path("", views.dashboard_index, name="index"),
    # Health Workers CRUD + Detail
    path("workers/", views.workers_list, name="workers_list"),
    path("workers/new/", views.worker_form, name="worker_create"),
    path("workers/<int:pk>/", views.worker_detail, name="worker_detail"),
    path("workers/<int:pk>/edit/", views.worker_form, name="worker_edit"),
    path("workers/<int:pk>/delete/", views.worker_delete, name="worker_delete"),
    # Facilities (Clinics) CRUD
    path("facilities/", views.facilities_list, name="facilities_list"),
    path("facilities/new/", views.facility_form, name="facility_create"),
    path("facilities/<int:pk>/edit/", views.facility_form, name="facility_edit"),
    path("facilities/<int:pk>/delete/", views.facility_delete, name="facility_delete"),
    # Villages CRUD
    path("villages/", views.villages_list, name="villages_list"),
    path("villages/new/", views.village_form, name="village_create"),
    path("villages/<int:pk>/edit/", views.village_form, name="village_edit"),
    path("villages/<int:pk>/delete/", views.village_delete, name="village_delete"),
    # Referrals, Audit & Export
    path("referrals/", views.referrals_list, name="referrals"),
    path("audit/", views.audit_log_list, name="audit_log"),
    path("export/csv/", views.export_visits_csv, name="export_csv"),
]
