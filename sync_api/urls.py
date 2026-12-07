from django.urls import path
from .views import BootstrapView, HealthView, LoginView, LogoutView, ReferralStatusView, SyncView

app_name = "sync_api"

urlpatterns = [
    path("health/", HealthView.as_view(), name="health"),
    path("auth/login/", LoginView.as_view(), name="login"),
    path("auth/logout/", LogoutView.as_view(), name="logout"),
    path("bootstrap/", BootstrapView.as_view(), name="bootstrap"),
    path("sync/", SyncView.as_view(), name="sync"),
    path("referrals/<uuid:pk>/status/", ReferralStatusView.as_view(), name="referral_status"),
]
