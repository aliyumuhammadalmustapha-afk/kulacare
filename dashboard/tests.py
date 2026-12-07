from django.test import TestCase
from django.utils import timezone

from accounts.models import User
from clinical.models import Patient, Referral, Visit
from core.models import Facility, Village


class DashboardTests(TestCase):
    def setUp(self):
        self.facility = Facility.objects.create(code="KAT", name="Katsina PHC", lga="Katsina", state="Katsina")
        self.village = Village.objects.create(facility=self.facility, name="Kofar Sauri")
        self.supervisor = User.objects.create_user(
            email="sup@kulacare.ng",
            password="SuperPass123!",
            full_name="Hauwa Sup",
            role=User.Role.SUPERVISOR,
            facility=self.facility,
        )
        self.worker = User.objects.create_user(
            email="amina@kulacare.ng",
            password="WorkerPass123!",
            full_name="Amina Bello",
            role=User.Role.HEALTH_WORKER,
            facility=self.facility,
            device_code="D1",
        )
        self.worker.villages.add(self.village)
        self.patient = Patient.objects.create(
            patient_number="KAT-D1-00001",
            facility=self.facility,
            village=self.village,
            registered_by=self.worker,
            full_name="Secret Child Name",
            sex="M",
            age_months_at_reg=15,
            created_at_device=timezone.now(),
        )
        self.visit = Visit.objects.create(
            patient=self.patient,
            health_worker=self.worker,
            facility=self.facility,
            village=self.village,
            rule_set_version="imci-child-2014-v1.0",
            system_triage_level="RED",
            final_triage_level="RED",
            fired_rules=[{"rule_id": "GDS-003", "level": "RED", "label": "Convulsions"}],
            recorded_at_device=timezone.now(),
        )
        self.referral = Referral.objects.create(
            visit=self.visit,
            patient=self.patient,
            destination_facility="General Hospital Katsina",
            urgency="URGENT",
            summary_note="Urgent referral",
            created_at_device=timezone.now(),
        )

    def test_worker_cannot_access_dashboard(self):
        self.client.force_login(self.worker)
        res = self.client.get("/dashboard/")
        self.assertEqual(res.status_code, 403)

    def test_supervisor_dashboard_and_worker_detail(self):
        self.client.force_login(self.supervisor)

        dash = self.client.get("/dashboard/")
        self.assertEqual(dash.status_code, 200)
        self.assertContains(dash, "Amina Bello")
        self.assertContains(dash, "KAT-D1-00001")
        self.assertNotContains(dash, "Secret Child Name")  # Anonymised on dashboard!

        detail = self.client.get(f"/dashboard/workers/{self.worker.pk}/")
        self.assertEqual(detail.status_code, 200)
        self.assertContains(detail, "Kofar Sauri")
        self.assertContains(detail, "KAT-D1-00001")
        self.assertNotContains(detail, "Secret Child Name")

    def test_admin_supervisor_crud_facilities_villages_workers(self):
        self.client.force_login(self.supervisor)

        # Create Clinic
        res = self.client.post(
            "/dashboard/facilities/new/",
            {"code": "KAN", "name": "Kano Central PHC", "lga": "Kano", "state": "Kano"},
        )
        self.assertEqual(res.status_code, 302)
        kan = Facility.objects.get(code="KAN")

        # Create Village
        res = self.client.post(
            "/dashboard/villages/new/",
            {"facility": kan.id, "name": "Sabon Gari"},
        )
        self.assertEqual(res.status_code, 302)
        sg = Village.objects.get(facility=kan, name="Sabon Gari")

        # Create Health Worker
        res = self.client.post(
            "/dashboard/workers/new/",
            {
                "full_name": "Zainab Musa",
                "email": "zainab@kulacare.ng",
                "role": User.Role.HEALTH_WORKER,
                "password": "WorkerPass123!",
                "facility": kan.id,
                "device_code": "D1",
                "villages": [sg.id],
                "is_active": "on",
            },
        )
        self.assertEqual(res.status_code, 302)
        zainab = User.objects.get(email="zainab@kulacare.ng")
        self.assertEqual(zainab.device_code, "D1")
        self.assertIn(sg, zainab.villages.all())

        # Audit log & lists render cleanly
        for url in ["/dashboard/facilities/", "/dashboard/villages/", "/dashboard/workers/", "/dashboard/audit/"]:
            self.assertEqual(self.client.get(url).status_code, 200)

        # Delete created worker
        res = self.client.post(f"/dashboard/workers/{zainab.pk}/delete/")
        self.assertEqual(res.status_code, 302)
        self.assertFalse(User.objects.filter(pk=zainab.pk).exists())

    def test_created_worker_can_login_and_duplicate_email_rejected(self):
        self.client.force_login(self.supervisor)

        res = self.client.post(
            "/dashboard/workers/new/",
            {
                "full_name": "Bala Usman",
                "email": "Bala@KulaCare.ng",
                "role": User.Role.HEALTH_WORKER,
                "password": "WorkerPass123!",
                "facility": self.facility.id,
                "device_code": "D9",
                "villages": [self.village.id],
                "is_active": "on",
            },
        )
        self.assertEqual(res.status_code, 302)

        # Duplicate email is rejected with clear message
        dup = self.client.post(
            "/dashboard/workers/new/",
            {
                "full_name": "Bala Duplicate",
                "email": "bala@kulacare.ng",
                "role": User.Role.HEALTH_WORKER,
                "password": "WorkerPass123!",
                "facility": self.facility.id,
                "device_code": "D10",
                "is_active": "on",
            },
        )
        self.assertEqual(dup.status_code, 200)
        self.assertContains(dup, "An account with this email already exists.")

        # Newly created user can log in via API with case-insensitive email
        self.client.logout()
        login_res = self.client.post(
            "/api/v1/auth/login/",
            {"email": "bala@kulacare.ng", "password": "WorkerPass123!"},
            content_type="application/json",
        )
        self.assertEqual(login_res.status_code, 200)
        self.assertEqual(login_res.json()["user"]["email"], "bala@kulacare.ng")
