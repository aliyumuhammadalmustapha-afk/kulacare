from django.contrib import admin
from django.urls import include, path
from django.views.generic import RedirectView

admin.site.site_header = "KulaCare Admin"
admin.site.site_title = "KulaCare Admin"
admin.site.index_title = "Clinics, Health Workers & Clinical Audit (Academic Prototype)"

urlpatterns = [
    path("", RedirectView.as_view(url="/app/", permanent=False)),
    path("admin/", admin.site.urls),
    path("api/v1/", include("sync_api.urls")),
    path("dashboard/", include("dashboard.urls")),
    path("", include("field_app.urls")),
]
