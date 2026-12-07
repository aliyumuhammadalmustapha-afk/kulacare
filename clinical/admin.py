from django.contrib import admin
from django.utils.html import format_html
from core.models import log_audit
from .models import Patient, Referral, SyncBatchLog, Visit


@admin.register(Patient)
class PatientAdmin(admin.ModelAdmin):
    list_display = ("patient_number", "village", "facility", "sex", "age_months_at_reg", "registered_by", "created_at_device")
    list_filter = ("facility", "village", "sex")
    search_fields = ("patient_number", "full_name", "caregiver_name")
    readonly_fields = ("id", "synced_at")


@admin.register(Visit)
class VisitAdmin(admin.ModelAdmin):
    list_display = (
        "patient_number_col",
        "triage_badge",
        "health_worker",
        "village",
        "is_overridden",
        "rule_set_version",
        "recorded_at_device",
        "synced_at",
    )
    list_filter = ("final_triage_level", "facility", "village", "health_worker", "is_overridden", "rule_set_version")
    search_fields = ("patient__patient_number", "health_worker__email", "health_worker__full_name")
    readonly_fields = ("id", "synced_at")

    @admin.display(description="Patient #")
    def patient_number_col(self, obj):
        return obj.patient.patient_number

    @admin.display(description="Triage")
    def triage_badge(self, obj):
        colors = {"RED": "#DC2626", "YELLOW": "#CA8A04", "GREEN": "#16A34A"}
        color = colors.get(obj.final_triage_level, "#475569")
        return format_html(
            '<span style="background:{};color:#fff;padding:2px 8px;border-radius:4px;font-weight:600;">{}</span>',
            color,
            obj.final_triage_level,
        )


@admin.register(Referral)
class ReferralAdmin(admin.ModelAdmin):
    list_display = ("patient_number_col", "destination_facility", "urgency", "status", "created_at_device", "updated_by")
    list_filter = ("status", "urgency", "visit__facility")
    list_editable = ("status",)
    search_fields = ("patient__patient_number", "destination_facility")
    readonly_fields = ("id", "created_at_device", "updated_at")

    @admin.display(description="Patient #")
    def patient_number_col(self, obj):
        return obj.patient.patient_number

    def save_model(self, request, obj, form, change):
        if change and "status" in form.changed_data:
            obj.updated_by = request.user
            log_audit(
                request.user,
                "REFERRAL_STATUS_UPDATED",
                target_type="Referral",
                target_id=obj.id,
                metadata={"status": obj.status},
            )
        super().save_model(request, obj, form, change)


@admin.register(SyncBatchLog)
class SyncBatchLogAdmin(admin.ModelAdmin):
    list_display = ("batch_id", "worker", "record_count", "created_count", "duplicate_count", "error_count", "clock_skew_seconds", "received_at")
    list_filter = ("worker",)
    readonly_fields = ("batch_id", "worker", "record_count", "created_count", "duplicate_count", "error_count", "device_time", "clock_skew_seconds", "received_at")

    def has_add_permission(self, request):
        return False
