import csv
import json
from django.contrib import messages
from django.contrib.auth import logout
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError
from django.db.models import Count, Q
from django.http import HttpResponse, HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render

from accounts.models import User
from clinical.models import Referral, Visit
from core.models import AuditLog, Facility, Village, log_audit


def _require_supervisor(user):
    return user.is_authenticated and user.is_supervisor_or_admin


def dashboard_login(request):
    if _require_supervisor(request.user):
        return redirect("dashboard:index")
    return redirect("/app/login/")


def dashboard_logout(request):
    if request.user.is_authenticated:
        log_audit(request.user, "USER_LOGOUT", target_type="User", target_id=request.user.id, metadata={"via": "dashboard"})
    logout(request)
    return redirect("/app/login/")


@login_required
def dashboard_index(request):
    if not _require_supervisor(request.user):
        return HttpResponseForbidden("Supervisor or Admin role required.")

    visits = Visit.objects.select_related("patient", "health_worker", "facility", "village")
    facilities = Facility.objects.all()
    villages = Village.objects.select_related("facility")

    # Scope non-admin supervisors to their facility if assigned
    if request.user.role == User.Role.SUPERVISOR and request.user.facility_id:
        visits = visits.filter(facility_id=request.user.facility_id)
        facilities = facilities.filter(id=request.user.facility_id)
        villages = villages.filter(facility_id=request.user.facility_id)

    facility_id = request.GET.get("facility", "")
    village_id = request.GET.get("village", "")
    triage_level = request.GET.get("triage", "")

    if facility_id:
        visits = visits.filter(facility_id=facility_id)
    if village_id:
        visits = visits.filter(village_id=village_id)
    if triage_level in ("GREEN", "YELLOW", "RED"):
        visits = visits.filter(final_triage_level=triage_level)

    kpis = {
        "total": visits.count(),
        "red": visits.filter(final_triage_level="RED").count(),
        "yellow": visits.filter(final_triage_level="YELLOW").count(),
        "green": visits.filter(final_triage_level="GREEN").count(),
        "referrals": Referral.objects.filter(visit__in=visits).count(),
    }

    village_breakdown = list(
        visits.values("village__name")
        .annotate(
            total=Count("id"),
            red=Count("id", filter=Q(final_triage_level="RED")),
            yellow=Count("id", filter=Q(final_triage_level="YELLOW")),
            green=Count("id", filter=Q(final_triage_level="GREEN")),
        )
        .order_by("-total")
    )

    workers_qs = User.objects.filter(role=User.Role.HEALTH_WORKER).select_related("facility").prefetch_related("villages")
    if request.user.role == User.Role.SUPERVISOR and request.user.facility_id:
        workers_qs = workers_qs.filter(facility_id=request.user.facility_id)
    workers = workers_qs.annotate(
        total_visits=Count("visits"),
        red_visits=Count("visits", filter=Q(visits__final_triage_level="RED")),
        yellow_visits=Count("visits", filter=Q(visits__final_triage_level="YELLOW")),
        green_visits=Count("visits", filter=Q(visits__final_triage_level="GREEN")),
    )

    chart_data = {
        "triage": [kpis["green"], kpis["yellow"], kpis["red"]],
        "village_labels": [v["village__name"] for v in village_breakdown],
        "village_counts": [v["total"] for v in village_breakdown],
    }

    return render(
        request,
        "dashboard/index.html",
        {
            "kpis": kpis,
            "facilities": facilities,
            "villages": villages,
            "selected_facility": facility_id,
            "selected_village": village_id,
            "selected_triage": triage_level,
            "workers": workers,
            "recent_visits": visits[:25],
            "chart_data": chart_data,
        },
    )


@login_required
def worker_detail(request, pk):
    """UC10: Admin/Supervisor opens a Health Worker and sees clinic, villages, counts by level & village, and every triage."""
    if not _require_supervisor(request.user):
        return HttpResponseForbidden("Supervisor or Admin role required.")

    worker = get_object_or_404(User.objects.select_related("facility").prefetch_related("villages"), pk=pk)
    if request.user.role == User.Role.SUPERVISOR and request.user.facility_id and worker.facility_id != request.user.facility_id:
        return HttpResponseForbidden("Out of your assigned facility scope.")

    visits = Visit.objects.filter(health_worker=worker).select_related("patient", "village", "facility")
    level_counts = {
        "total": visits.count(),
        "red": visits.filter(final_triage_level="RED").count(),
        "yellow": visits.filter(final_triage_level="YELLOW").count(),
        "green": visits.filter(final_triage_level="GREEN").count(),
        "overrides": visits.filter(is_overridden=True).count(),
    }
    village_counts = list(
        visits.values("village__name")
        .annotate(
            total=Count("id"),
            red=Count("id", filter=Q(final_triage_level="RED")),
            yellow=Count("id", filter=Q(final_triage_level="YELLOW")),
            green=Count("id", filter=Q(final_triage_level="GREEN")),
        )
        .order_by("-total")
    )

    return render(
        request,
        "dashboard/worker_detail.html",
        {
            "worker": worker,
            "level_counts": level_counts,
            "village_counts": village_counts,
            "visits": visits,
        },
    )


@login_required
def referrals_list(request):
    """UC9 (SHOULD): Monitor & update referral statuses."""
    if not _require_supervisor(request.user):
        return HttpResponseForbidden("Supervisor or Admin role required.")

    if request.method == "POST":
        ref_id = request.POST.get("referral_id")
        new_status = request.POST.get("status")
        if ref_id and new_status in dict(Referral.Status.choices):
            ref = get_object_or_404(Referral, pk=ref_id)
            old_status = ref.status
            ref.status = new_status
            ref.updated_by = request.user
            ref.save(update_fields=["status", "updated_by", "updated_at"])
            log_audit(
                request.user,
                "REFERRAL_STATUS_UPDATED",
                target_type="Referral",
                target_id=ref.id,
                metadata={"old_status": old_status, "new_status": new_status},
            )
            messages.success(request, f"Updated referral for {ref.patient.patient_number} to {new_status}.")
        return redirect("dashboard:referrals")

    referrals = Referral.objects.select_related("patient", "visit", "visit__health_worker", "visit__village")
    if request.user.role == User.Role.SUPERVISOR and request.user.facility_id:
        referrals = referrals.filter(visit__facility_id=request.user.facility_id)

    return render(
        request,
        "dashboard/referrals.html",
        {"referrals": referrals, "status_choices": Referral.Status.choices},
    )


@login_required
def export_visits_csv(request):
    """UC7 (SHOULD): Anonymised CSV export of triage visits."""
    if not _require_supervisor(request.user):
        return HttpResponseForbidden("Supervisor or Admin role required.")

    visits = Visit.objects.select_related("patient", "health_worker", "facility", "village")
    if request.user.role == User.Role.SUPERVISOR and request.user.facility_id:
        visits = visits.filter(facility_id=request.user.facility_id)

    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = 'attachment; filename="kulacare_visits_anonymised.csv"'
    writer = csv.writer(response)
    writer.writerow([
        "Patient Number",
        "Facility",
        "Village",
        "Health Worker",
        "Age (Months)",
        "Temp (C)",
        "Resp Rate",
        "Weight (kg)",
        "System Triage",
        "Final Triage",
        "Overridden",
        "Rule Set Version",
        "Recorded At (Device)",
        "Synced At (Server)",
    ])
    for v in visits:
        writer.writerow([
            v.patient.patient_number,
            v.facility.code,
            v.village.name,
            v.health_worker.full_name,
            v.age_months,
            v.temp_c,
            v.resp_rate,
            v.weight_kg,
            v.system_triage_level,
            v.final_triage_level,
            v.is_overridden,
            v.rule_set_version,
            v.recorded_at_device.isoformat(),
            v.synced_at.isoformat(),
        ])
    return response


# ==================== ADMIN & SUPERVISOR CRUD: FACILITIES ====================
@login_required
def facilities_list(request):
    if not _require_supervisor(request.user):
        return HttpResponseForbidden("Admin & Supervisor role required.")

    facilities = Facility.objects.annotate(
        village_count=Count("villages", distinct=True),
        worker_count=Count("users", filter=Q(users__role=User.Role.HEALTH_WORKER), distinct=True),
    )
    return render(request, "dashboard/facilities_list.html", {"facilities": facilities})


@login_required
def facility_form(request, pk=None):
    if not _require_supervisor(request.user):
        return HttpResponseForbidden("Admin & Supervisor role required.")

    facility = get_object_or_404(Facility, pk=pk) if pk else None
    error = ""

    if request.method == "POST":
        code = request.POST.get("code", "").strip().upper()
        name = request.POST.get("name", "").strip()
        lga = request.POST.get("lga", "").strip()
        state = request.POST.get("state", "").strip()

        if not code or not name or not lga or not state:
            error = "All fields (Code, Name, LGA, State) are required."
        else:
            try:
                if facility:
                    facility.code = code
                    facility.name = name
                    facility.lga = lga
                    facility.state = state
                    facility.save()
                    log_audit(request.user, "FACILITY_UPDATED", "Facility", facility.id, {"code": code, "name": name})
                    messages.success(request, f"Updated clinic '{facility.name}'.")
                else:
                    facility = Facility.objects.create(code=code, name=name, lga=lga, state=state)
                    log_audit(request.user, "FACILITY_CREATED", "Facility", facility.id, {"code": code, "name": name})
                    messages.success(request, f"Created clinic '{facility.name}'.")
                return redirect("dashboard:facilities_list")
            except IntegrityError:
                error = f"A clinic with code '{code}' already exists."

    return render(
        request,
        "dashboard/facility_form.html",
        {"facility": facility, "error": error},
    )


@login_required
def facility_delete(request, pk):
    if not _require_supervisor(request.user):
        return HttpResponseForbidden("Admin & Supervisor role required.")

    if request.method == "POST":
        facility = get_object_or_404(Facility, pk=pk)
        name = facility.name
        fid = facility.id
        facility.delete()
        log_audit(request.user, "FACILITY_DELETED", "Facility", fid, {"name": name})
        messages.success(request, f"Deleted clinic '{name}'.")
    return redirect("dashboard:facilities_list")


# ==================== ADMIN & SUPERVISOR CRUD: VILLAGES ====================
@login_required
def villages_list(request):
    if not _require_supervisor(request.user):
        return HttpResponseForbidden("Admin & Supervisor role required.")

    villages = Village.objects.select_related("facility").annotate(
        worker_count=Count("health_workers", distinct=True),
        visit_count=Count("visits", distinct=True),
    )
    return render(request, "dashboard/villages_list.html", {"villages": villages})


@login_required
def village_form(request, pk=None):
    if not _require_supervisor(request.user):
        return HttpResponseForbidden("Admin & Supervisor role required.")

    village = get_object_or_404(Village, pk=pk) if pk else None
    facilities = Facility.objects.all()
    error = ""

    if request.method == "POST":
        facility_id = request.POST.get("facility", "").strip()
        name = request.POST.get("name", "").strip()

        if not facility_id or not name:
            error = "Both Clinic and Village Name are required."
        else:
            try:
                if village:
                    village.facility_id = int(facility_id)
                    village.name = name
                    village.save()
                    log_audit(request.user, "VILLAGE_UPDATED", "Village", village.id, {"name": name})
                    messages.success(request, f"Updated village '{village.name}'.")
                else:
                    village = Village.objects.create(facility_id=int(facility_id), name=name)
                    log_audit(request.user, "VILLAGE_CREATED", "Village", village.id, {"name": name})
                    messages.success(request, f"Created village '{village.name}'.")
                return redirect("dashboard:villages_list")
            except IntegrityError:
                error = f"Village '{name}' already exists in this clinic."

    return render(
        request,
        "dashboard/village_form.html",
        {"village": village, "facilities": facilities, "error": error},
    )


@login_required
def village_delete(request, pk):
    if not _require_supervisor(request.user):
        return HttpResponseForbidden("Admin & Supervisor role required.")

    if request.method == "POST":
        village = get_object_or_404(Village, pk=pk)
        name = village.name
        vid = village.id
        village.delete()
        log_audit(request.user, "VILLAGE_DELETED", "Village", vid, {"name": name})
        messages.success(request, f"Deleted village '{name}'.")
    return redirect("dashboard:villages_list")


# ==================== ADMIN & SUPERVISOR CRUD: USERS / HEALTH WORKERS ====================
@login_required
def workers_list(request):
    if not _require_supervisor(request.user):
        return HttpResponseForbidden("Admin & Supervisor role required.")

    users = (
        User.objects.select_related("facility")
        .prefetch_related("villages")
        .annotate(total_visits=Count("visits", distinct=True))
        .order_by("role", "full_name")
    )
    return render(request, "dashboard/workers_list.html", {"users": users})


@login_required
def worker_form(request, pk=None):
    if not _require_supervisor(request.user):
        return HttpResponseForbidden("Admin & Supervisor role required.")

    worker = get_object_or_404(User, pk=pk) if pk else None
    facilities = Facility.objects.all()
    villages = Village.objects.select_related("facility").all()
    error = ""

    if request.method == "POST":
        full_name = request.POST.get("full_name", "").strip()
        email = request.POST.get("email", "").strip().lower()
        role = request.POST.get("role", User.Role.HEALTH_WORKER)
        facility_id = request.POST.get("facility", "").strip()
        device_code = request.POST.get("device_code", "").strip().upper()
        password = request.POST.get("password", "")
        is_active = request.POST.get("is_active") == "on"
        village_ids = request.POST.getlist("villages")

        if not full_name or not email:
            error = "Full Name and Email are required."
        elif not worker and not password:
            error = "Password is required when creating a new user."
        elif role not in (User.Role.HEALTH_WORKER, User.Role.ADMIN):
            error = "Invalid role selected."
        elif User.objects.filter(email=email).exclude(pk=worker.pk if worker else None).exists():
            error = "An account with this email already exists."
        else:
            try:
                is_admin_role = role == User.Role.ADMIN
                if worker:
                    worker.full_name = full_name
                    worker.email = email
                    worker.role = role
                    worker.facility_id = int(facility_id) if facility_id else None
                    worker.device_code = device_code
                    worker.is_active = is_active
                    worker.is_staff = is_admin_role
                    worker.is_superuser = is_admin_role
                    if password:
                        worker.set_password(password)
                    worker.save()
                    worker.villages.set(village_ids)
                    log_audit(request.user, "USER_UPDATED", "User", worker.id, {"email": email, "role": role})
                    messages.success(request, f"Updated account '{worker.full_name}'.")
                else:
                    worker = User.objects.create_user(
                        email=email,
                        password=password,
                        full_name=full_name,
                        role=role,
                        facility_id=int(facility_id) if facility_id else None,
                        device_code=device_code,
                        is_active=is_active,
                        is_staff=is_admin_role,
                        is_superuser=is_admin_role,
                    )
                    worker.villages.set(village_ids)
                    log_audit(request.user, "USER_CREATED", "User", worker.id, {"email": email, "role": role})
                    messages.success(request, f"Created account '{worker.full_name}'.")
                return redirect("dashboard:workers_list")
            except IntegrityError:
                error = "Email already exists, or Device Code is already assigned in that clinic."

    selected_village_ids = set(worker.villages.values_list("id", flat=True)) if worker else set()
    return render(
        request,
        "dashboard/worker_form.html",
        {
            "worker": worker,
            "facilities": facilities,
            "villages": villages,
            "selected_village_ids": selected_village_ids,
            "error": error,
        },
    )


@login_required
def worker_delete(request, pk):
    if not _require_supervisor(request.user):
        return HttpResponseForbidden("Admin & Supervisor role required.")

    if request.method == "POST":
        worker = get_object_or_404(User, pk=pk)
        if worker.pk == request.user.pk:
            messages.error(request, "You cannot delete your own account while signed in.")
            return redirect("dashboard:workers_list")
        name = worker.full_name
        wid = worker.id
        worker.delete()
        log_audit(request.user, "USER_DELETED", "User", wid, {"name": name})
        messages.success(request, f"Deleted account '{name}'.")
    return redirect("dashboard:workers_list")


# ==================== AUDIT LOG ====================
@login_required
def audit_log_list(request):
    if not _require_supervisor(request.user):
        return HttpResponseForbidden("Admin & Supervisor role required.")

    logs = AuditLog.objects.select_related("actor")[:100]
    return render(request, "dashboard/audit_log.html", {"logs": logs})
