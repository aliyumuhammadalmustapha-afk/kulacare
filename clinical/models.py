import uuid
from django.conf import settings
from django.db import models


class Patient(models.Model):
    class Sex(models.TextChoices):
        MALE = "M", "Male"
        FEMALE = "F", "Female"

    # Client-generated UUIDv4 for offline-first idempotent sync
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    patient_number = models.CharField(
        max_length=40,
        unique=True,
        db_index=True,
        help_text="Human-readable ID: FACILITY-DEVICE-COUNTER (e.g., KAT-D1-00001).",
    )
    facility = models.ForeignKey("core.Facility", on_delete=models.PROTECT, related_name="patients")
    village = models.ForeignKey("core.Village", on_delete=models.PROTECT, related_name="patients")
    registered_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="registered_patients",
    )

    full_name = models.CharField(max_length=150)
    sex = models.CharField(max_length=1, choices=Sex.choices)
    date_of_birth = models.DateField(null=True, blank=True)
    age_months_at_reg = models.PositiveSmallIntegerField(null=True, blank=True)
    caregiver_name = models.CharField(max_length=150, blank=True)
    phone = models.CharField(max_length=30, blank=True)
    consent_given = models.BooleanField(default=True)

    created_at_device = models.DateTimeField()
    synced_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at_device"]

    def __str__(self):
        return f"{self.patient_number} ({self.village.name})"


class Visit(models.Model):
    class TriageLevel(models.TextChoices):
        GREEN = "GREEN", "Green (Home Care)"
        YELLOW = "YELLOW", "Yellow (Clinic Treatment)"
        RED = "RED", "Red (Urgent Referral)"

    class CheckupType(models.TextChoices):
        SICK_CHILD_U5 = "SICK_CHILD_U5", "Sick Child (Under 5)"
        CHILD_ADOLESCENT = "CHILD_ADOLESCENT", "Child / Adolescent (5–17 yrs)"
        ADULT_MALE = "ADULT_MALE", "Adult Male (18+ yrs)"
        ADULT_FEMALE = "ADULT_FEMALE", "Adult Female (18+ yrs)"
        MATERNAL = "MATERNAL", "Maternal / Pregnancy"

    # Client-generated UUIDv4
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    patient = models.ForeignKey(Patient, on_delete=models.CASCADE, related_name="visits")
    health_worker = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="visits",
    )
    facility = models.ForeignKey("core.Facility", on_delete=models.PROTECT, related_name="visits")
    village = models.ForeignKey("core.Village", on_delete=models.PROTECT, related_name="visits")

    checkup_type = models.CharField(
        max_length=30,
        choices=CheckupType.choices,
        default=CheckupType.SICK_CHILD_U5,
    )
    rule_set_version = models.CharField(max_length=50)

    # Structured measurements
    age_months = models.PositiveSmallIntegerField(null=True, blank=True)
    weight_kg = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    temp_c = models.DecimalField(max_digits=4, decimal_places=1, null=True, blank=True)
    resp_rate = models.PositiveSmallIntegerField(null=True, blank=True, help_text="Breaths per minute")

    # Structured symptom & danger sign objects (validated JSON, never free-text blobs)
    danger_signs = models.JSONField(default=dict)
    symptoms = models.JSONField(default=dict)

    # Explainable triage output
    system_triage_level = models.CharField(max_length=10, choices=TriageLevel.choices)
    final_triage_level = models.CharField(max_length=10, choices=TriageLevel.choices, db_index=True)
    is_overridden = models.BooleanField(default=False)
    override_reason = models.TextField(blank=True)
    fired_rules = models.JSONField(default=list)
    history_alerts = models.JSONField(default=list, blank=True)

    recorded_at_device = models.DateTimeField(db_index=True)
    synced_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-recorded_at_device"]
        indexes = [
            models.Index(fields=["health_worker", "recorded_at_device"]),
            models.Index(fields=["facility", "final_triage_level"]),
            models.Index(fields=["village", "recorded_at_device"]),
        ]

    def __str__(self):
        return f"{self.patient.patient_number} — {self.final_triage_level} ({self.recorded_at_device:%Y-%m-%d})"


class Referral(models.Model):
    class Status(models.TextChoices):
        SENT = "SENT", "Sent"
        RECEIVED = "RECEIVED", "Received"
        COMPLETED = "COMPLETED", "Completed"
        NOT_ARRIVED = "NOT_ARRIVED", "Not Arrived"

    class Urgency(models.TextChoices):
        URGENT = "URGENT", "Urgent"
        ROUTINE = "ROUTINE", "Routine"

    # Client-generated UUIDv4
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    visit = models.OneToOneField(Visit, on_delete=models.CASCADE, related_name="referral")
    patient = models.ForeignKey(Patient, on_delete=models.CASCADE, related_name="referrals")

    destination_facility = models.CharField(max_length=150)
    urgency = models.CharField(max_length=20, choices=Urgency.choices, default=Urgency.URGENT)
    summary_note = models.TextField()
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.SENT, db_index=True)

    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="updated_referrals",
    )
    created_at_device = models.DateTimeField(db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at_device"]

    def __str__(self):
        return f"Referral {self.patient.patient_number} -> {self.destination_facility} [{self.status}]"


class SyncBatchLog(models.Model):
    batch_id = models.UUIDField(primary_key=True)
    worker = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="sync_batches")
    record_count = models.PositiveIntegerField(default=0)
    created_count = models.PositiveIntegerField(default=0)
    duplicate_count = models.PositiveIntegerField(default=0)
    error_count = models.PositiveIntegerField(default=0)
    device_time = models.DateTimeField(null=True, blank=True)
    clock_skew_seconds = models.IntegerField(null=True, blank=True)
    received_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-received_at"]

    def __str__(self):
        return f"Batch {str(self.batch_id)[:8]} by {self.worker.email} ({self.created_count} new)"
