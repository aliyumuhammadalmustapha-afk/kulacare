from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.urls import reverse
from django.utils.html import format_html
from rest_framework.authtoken.models import Token

from core.models import log_audit
from .models import User


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    ordering = ("email",)
    list_display = (
        "email",
        "full_name",
        "role",
        "facility",
        "device_code",
        "last_synced_at",
        "is_active",
        "worker_dashboard_link",
    )
    list_filter = ("role", "facility", "is_active")
    search_fields = ("email", "full_name", "device_code")
    filter_horizontal = ("villages", "groups", "user_permissions")
    actions = ["deactivate_and_revoke_tokens"]

    fieldsets = (
        (None, {"fields": ("email", "password")}),
        ("Profile & Assignment", {"fields": ("full_name", "role", "facility", "villages", "device_code")}),
        ("Sync Status", {"fields": ("last_synced_at",)}),
        ("Permissions", {"fields": ("is_active", "is_staff", "is_superuser", "groups", "user_permissions")}),
        ("Important Dates", {"fields": ("last_login", "date_joined")}),
    )
    add_fieldsets = (
        (
            None,
            {
                "classes": ("wide",),
                "fields": (
                    "email",
                    "full_name",
                    "role",
                    "facility",
                    "villages",
                    "device_code",
                    "password1",
                    "password2",
                ),
            },
        ),
    )
    readonly_fields = ("last_login", "date_joined", "last_synced_at")

    @admin.display(description="Triage Detail")
    def worker_dashboard_link(self, obj):
        if obj.role == User.Role.HEALTH_WORKER:
            url = reverse("dashboard:worker_detail", args=[obj.pk])
            return format_html('<a href="{}">View Triages &rarr;</a>', url)
        return "—"

    @admin.action(description="Deactivate selected users & revoke API tokens (lost phone)")
    def deactivate_and_revoke_tokens(self, request, queryset):
        count = 0
        for user in queryset:
            user.is_active = False
            user.save(update_fields=["is_active"])
            Token.objects.filter(user=user).delete()
            log_audit(
                request.user,
                "USER_DEACTIVATED_TOKEN_REVOKED",
                target_type="User",
                target_id=user.pk,
                metadata={"email": user.email},
            )
            count += 1
        self.message_user(request, f"Deactivated {count} user(s) and revoked their API tokens.")
