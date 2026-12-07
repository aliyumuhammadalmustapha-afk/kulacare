from rest_framework import serializers
from clinical.models import Patient, Referral, Visit


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, trim_whitespace=False)


class PatientSyncSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    patient_number = serializers.CharField(max_length=40)
    village_id = serializers.IntegerField()
    full_name = serializers.CharField(max_length=150)
    sex = serializers.ChoiceField(choices=Patient.Sex.choices)
    date_of_birth = serializers.DateField(required=False, allow_null=True)
    age_months_at_reg = serializers.IntegerField(min_value=0, max_value=1200, required=False, allow_null=True)
    caregiver_name = serializers.CharField(max_length=150, required=False, allow_blank=True, default="")
    phone = serializers.CharField(max_length=30, required=False, allow_blank=True, default="")
    consent_given = serializers.BooleanField(required=False, default=True)
    created_at_device = serializers.DateTimeField()


class VisitSyncSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    patient_id = serializers.UUIDField()
    village_id = serializers.IntegerField()
    checkup_type = serializers.ChoiceField(
        choices=Visit.CheckupType.choices,
        default=Visit.CheckupType.SICK_CHILD_U5,
    )
    rule_set_version = serializers.CharField(max_length=50)
    age_months = serializers.IntegerField(min_value=0, max_value=1200, required=False, allow_null=True)
    weight_kg = serializers.DecimalField(max_digits=5, decimal_places=2, required=False, allow_null=True)
    temp_c = serializers.DecimalField(max_digits=4, decimal_places=1, required=False, allow_null=True)
    resp_rate = serializers.IntegerField(min_value=0, max_value=200, required=False, allow_null=True)
    danger_signs = serializers.DictField(default=dict)
    symptoms = serializers.DictField(default=dict)
    system_triage_level = serializers.ChoiceField(choices=Visit.TriageLevel.choices)
    final_triage_level = serializers.ChoiceField(choices=Visit.TriageLevel.choices)
    is_overridden = serializers.BooleanField(default=False)
    override_reason = serializers.CharField(required=False, allow_blank=True, default="")
    fired_rules = serializers.ListField(child=serializers.DictField(), default=list)
    history_alerts = serializers.ListField(child=serializers.DictField(), required=False, default=list)
    recorded_at_device = serializers.DateTimeField()

    def validate(self, attrs):
        if attrs.get("is_overridden") and not attrs.get("override_reason", "").strip():
            raise serializers.ValidationError("override_reason is required when is_overridden is true.")
        return attrs


class ReferralSyncSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    visit_id = serializers.UUIDField()
    patient_id = serializers.UUIDField()
    destination_facility = serializers.CharField(max_length=150)
    urgency = serializers.ChoiceField(choices=Referral.Urgency.choices, default=Referral.Urgency.URGENT)
    summary_note = serializers.CharField()
    created_at_device = serializers.DateTimeField()


class SyncBatchSerializer(serializers.Serializer):
    batch_id = serializers.UUIDField()
    device_time = serializers.DateTimeField(required=False, allow_null=True)
    patients = serializers.ListField(child=serializers.DictField(), required=False, default=list)
    visits = serializers.ListField(child=serializers.DictField(), required=False, default=list)
    referrals = serializers.ListField(child=serializers.DictField(), required=False, default=list)

    def validate(self, attrs):
        total = len(attrs["patients"]) + len(attrs["visits"]) + len(attrs["referrals"])
        if total > 50:
            raise serializers.ValidationError("Batch size cannot exceed 50 total records.")
        return attrs


class ReferralStatusUpdateSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=Referral.Status.choices)
