from django.contrib import admin
from .models import AuditLog, Facility, Village


class VillageInline(admin.TabularInline):
    model = Village
    extra = 1


@admin.register(Facility)
class FacilityAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "lga", "state", "village_count")
    search_fields = ("code", "name", "lga", "state")
    inlines = [VillageInline]

    @admin.display(description="Villages")
    def village_count(self, obj):
        return obj.villages.count()


@admin.register(Village)
class VillageAdmin(admin.ModelAdmin):
    list_display = ("name", "facility")
    list_filter = ("facility",)
    search_fields = ("name", "facility__name", "facility__code")


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ("created_at", "actor", "action", "target_type", "target_id")
    list_filter = ("action", "target_type")
    search_fields = ("actor__email", "action", "target_id")
    readonly_fields = ("created_at", "actor", "action", "target_type", "target_id", "metadata")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
