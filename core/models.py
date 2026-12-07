from django.conf import settings
from django.db import models


class Facility(models.Model):
    code = models.CharField(
        max_length=10,
        unique=True,
        help_text="Short uppercase code used in Patient Numbers (e.g., KAT).",
    )
    name = models.CharField(max_length=150)
    lga = models.CharField(max_length=100, verbose_name="LGA")
    state = models.CharField(max_length=100)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name_plural = "Facilities"
        ordering = ["name"]

    def save(self, *args, **kwargs):
        self.code = self.code.strip().upper()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.name} ({self.code})"


class Village(models.Model):
    facility = models.ForeignKey(Facility, on_delete=models.CASCADE, related_name="villages")
    name = models.CharField(max_length=120)

    class Meta:
        ordering = ["facility__name", "name"]
        constraints = [
            models.UniqueConstraint(fields=["facility", "name"], name="unique_village_per_facility")
        ]

    def __str__(self):
        return f"{self.name} ({self.facility.code})"


class AuditLog(models.Model):
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="audit_logs",
    )
    action = models.CharField(max_length=80, db_index=True)
    target_type = models.CharField(max_length=80, blank=True)
    target_id = models.CharField(max_length=80, blank=True)
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        actor_label = self.actor.email if self.actor else "system"
        return f"[{self.created_at:%Y-%m-%d %H:%M}] {actor_label} -> {self.action}"


def log_audit(actor, action, target_type="", target_id="", metadata=None):
    """Append an immutable audit log record."""
    return AuditLog.objects.create(
        actor=actor if (actor and getattr(actor, "is_authenticated", False)) else None,
        action=action,
        target_type=target_type,
        target_id=str(target_id) if target_id else "",
        metadata=metadata or {},
    )
