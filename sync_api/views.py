from django.conf import settings
from django.contrib.auth import authenticate, login as django_login
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import permissions, status
from rest_framework.authentication import SessionAuthentication, TokenAuthentication
from rest_framework.authtoken.models import Token
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import User
from clinical.models import Patient, Referral, SyncBatchLog, Visit
from core.models import Village, log_audit
from .serializers import (
    LoginSerializer,
    PatientSyncSerializer,
    ReferralStatusUpdateSerializer,
    ReferralSyncSerializer,
    SyncBatchSerializer,
    VisitSyncSerializer,
)
from .throttles import LoginRateThrottle, SyncRateThrottle


def _build_bootstrap_payload(user):
    facility = user.facility
    villages_qs = user.villages.all() if user.villages.exists() else (
        Village.objects.filter(facility=facility) if facility else Village.objects.none()
    )
    return {
        "user": {
            "id": user.id,
            "email": user.email,
            "full_name": user.full_name,
            "role": user.role,
            "device_code": user.device_code or "D0",
        },
        "facility": (
            {
                "id": facility.id,
                "code": facility.code,
                "name": facility.name,
                "lga": facility.lga,
                "state": facility.state,
            }
            if facility
            else None
        ),
        "villages": [{"id": v.id, "name": v.name} for v in villages_qs],
        "rule_set": {
            "version": settings.ACTIVE_RULE_SET_VERSION,
            "url": settings.ACTIVE_RULE_SET_URL,
        },
        "server_time": timezone.now().isoformat(),
    }


class HealthView(APIView):
    permission_classes = [permissions.AllowAny]
    authentication_classes = []

    def get(self, request):
        return Response({"status": "ok", "server_time": timezone.now().isoformat()})


class LoginView(APIView):
    permission_classes = [permissions.AllowAny]
    authentication_classes = []
    throttle_classes = [LoginRateThrottle]

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        email = serializer.validated_data["email"].strip().lower()
        password = serializer.validated_data["password"]
        user = authenticate(request, email=email, password=password)

        if user is None or not user.is_active:
            return Response(
                {"detail": "Invalid email or password, or account deactivated."},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        token, _ = Token.objects.get_or_create(user=user)
        log_audit(user, "USER_LOGIN", target_type="User", target_id=user.id, metadata={"via": "api"})

        if user.is_supervisor_or_admin:
            django_login(request, user)
            redirect_url = "/dashboard/"
        else:
            redirect_url = "/app/"

        payload = _build_bootstrap_payload(user)
        payload["token"] = token.key
        payload["redirect_url"] = redirect_url
        return Response(payload, status=status.HTTP_200_OK)


class LogoutView(APIView):
    def post(self, request):
        Token.objects.filter(user=request.user).delete()
        log_audit(request.user, "USER_LOGOUT", target_type="User", target_id=request.user.id)
        return Response({"detail": "Logged out successfully."}, status=status.HTTP_200_OK)


class BootstrapView(APIView):
    def get(self, request):
        return Response(_build_bootstrap_payload(request.user), status=status.HTTP_200_OK)


class SyncView(APIView):
    throttle_classes = [SyncRateThrottle]

    def post(self, request):
        user = request.user
        if not user.facility:
            return Response(
                {"detail": "User has no assigned facility. Contact your Admin."},
                status=status.HTTP_403_FORBIDDEN,
            )

        batch_ser = SyncBatchSerializer(data=request.data)
        batch_ser.is_valid(raise_exception=True)
        batch_data = batch_ser.validated_data

        allowed_village_ids = set(
            Village.objects.filter(facility=user.facility).values_list("id", flat=True)
        )

        results = {"patients": [], "visits": [], "referrals": []}
        created_count = 0
        duplicate_count = 0
        error_count = 0

        # 1. Patients (idempotent by UUID)
        for raw in batch_data["patients"]:
            ser = PatientSyncSerializer(data=raw)
            if not ser.is_valid():
                error_count += 1
                results["patients"].append({"id": raw.get("id"), "status": "error", "detail": ser.errors})
                continue
            d = ser.validated_data
            if Patient.objects.filter(id=d["id"]).exists():
                duplicate_count += 1
                results["patients"].append({"id": str(d["id"]), "status": "already_synced"})
                continue
            if d["village_id"] not in allowed_village_ids:
                error_count += 1
                results["patients"].append(
                    {"id": str(d["id"]), "status": "error", "detail": "Village does not belong to your facility."}
                )
                continue
            Patient.objects.create(
                id=d["id"],
                patient_number=d["patient_number"],
                facility=user.facility,
                village_id=d["village_id"],
                registered_by=user,
                full_name=d["full_name"],
                sex=d["sex"],
                date_of_birth=d.get("date_of_birth"),
                age_months_at_reg=d.get("age_months_at_reg"),
                caregiver_name=d.get("caregiver_name", ""),
                phone=d.get("phone", ""),
                consent_given=d.get("consent_given", True),
                created_at_device=d["created_at_device"],
            )
            created_count += 1
            results["patients"].append({"id": str(d["id"]), "status": "created"})

        # 2. Visits (idempotent by UUID)
        for raw in batch_data["visits"]:
            ser = VisitSyncSerializer(data=raw)
            if not ser.is_valid():
                error_count += 1
                results["visits"].append({"id": raw.get("id"), "status": "error", "detail": ser.errors})
                continue
            d = ser.validated_data
            if Visit.objects.filter(id=d["id"]).exists():
                duplicate_count += 1
                results["visits"].append({"id": str(d["id"]), "status": "already_synced"})
                continue
            if d["village_id"] not in allowed_village_ids:
                error_count += 1
                results["visits"].append(
                    {"id": str(d["id"]), "status": "error", "detail": "Village does not belong to your facility."}
                )
                continue
            if not Patient.objects.filter(id=d["patient_id"], facility=user.facility).exists():
                error_count += 1
                results["visits"].append(
                    {"id": str(d["id"]), "status": "error", "detail": "Referenced patient not found."}
                )
                continue
            visit = Visit.objects.create(
                id=d["id"],
                patient_id=d["patient_id"],
                health_worker=user,
                facility=user.facility,
                village_id=d["village_id"],
                checkup_type=d["checkup_type"],
                rule_set_version=d["rule_set_version"],
                age_months=d.get("age_months"),
                weight_kg=d.get("weight_kg"),
                temp_c=d.get("temp_c"),
                resp_rate=d.get("resp_rate"),
                danger_signs=d["danger_signs"],
                symptoms=d["symptoms"],
                system_triage_level=d["system_triage_level"],
                final_triage_level=d["final_triage_level"],
                is_overridden=d["is_overridden"],
                override_reason=d.get("override_reason", ""),
                fired_rules=d["fired_rules"],
                history_alerts=d.get("history_alerts", []),
                recorded_at_device=d["recorded_at_device"],
            )
            if visit.is_overridden:
                log_audit(
                    user,
                    "TRIAGE_OVERRIDDEN",
                    target_type="Visit",
                    target_id=visit.id,
                    metadata={
                        "system_level": visit.system_triage_level,
                        "final_level": visit.final_triage_level,
                        "reason": visit.override_reason,
                    },
                )
            created_count += 1
            results["visits"].append({"id": str(d["id"]), "status": "created"})

        # 3. Referrals (idempotent by UUID)
        for raw in batch_data["referrals"]:
            ser = ReferralSyncSerializer(data=raw)
            if not ser.is_valid():
                error_count += 1
                results["referrals"].append({"id": raw.get("id"), "status": "error", "detail": ser.errors})
                continue
            d = ser.validated_data
            if Referral.objects.filter(id=d["id"]).exists():
                duplicate_count += 1
                results["referrals"].append({"id": str(d["id"]), "status": "already_synced"})
                continue
            if not Visit.objects.filter(id=d["visit_id"], facility=user.facility).exists():
                error_count += 1
                results["referrals"].append(
                    {"id": str(d["id"]), "status": "error", "detail": "Referenced visit not found."}
                )
                continue
            Referral.objects.create(
                id=d["id"],
                visit_id=d["visit_id"],
                patient_id=d["patient_id"],
                destination_facility=d["destination_facility"],
                urgency=d["urgency"],
                summary_note=d["summary_note"],
                created_at_device=d["created_at_device"],
            )
            created_count += 1
            results["referrals"].append({"id": str(d["id"]), "status": "created"})

        now = timezone.now()
        user.last_synced_at = now
        user.save(update_fields=["last_synced_at"])

        device_time = batch_data.get("device_time")
        skew_seconds = int((device_time - now).total_seconds()) if device_time else None

        SyncBatchLog.objects.update_or_create(
            batch_id=batch_data["batch_id"],
            defaults={
                "worker": user,
                "record_count": len(batch_data["patients"]) + len(batch_data["visits"]) + len(batch_data["referrals"]),
                "created_count": created_count,
                "duplicate_count": duplicate_count,
                "error_count": error_count,
                "device_time": device_time,
                "clock_skew_seconds": skew_seconds,
            },
        )

        return Response(
            {
                "batch_id": str(batch_data["batch_id"]),
                "server_time": now.isoformat(),
                "clock_skew_warning": bool(skew_seconds is not None and abs(skew_seconds) > 900),
                "results": results,
            },
            status=status.HTTP_200_OK,
        )


class ReferralStatusView(APIView):
    authentication_classes = [SessionAuthentication, TokenAuthentication]

    def patch(self, request, pk):
        if not request.user.is_supervisor_or_admin:
            return Response({"detail": "Supervisor or Admin role required."}, status=status.HTTP_403_FORBIDDEN)

        referral = get_object_or_404(Referral, pk=pk)
        ser = ReferralStatusUpdateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)

        old_status = referral.status
        referral.status = ser.validated_data["status"]
        referral.updated_by = request.user
        referral.save(update_fields=["status", "updated_by", "updated_at"])

        log_audit(
            request.user,
            "REFERRAL_STATUS_UPDATED",
            target_type="Referral",
            target_id=referral.id,
            metadata={"old_status": old_status, "new_status": referral.status},
        )
        return Response({"id": str(referral.id), "status": referral.status})
