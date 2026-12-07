import uuid
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import User
from clinical.models import Patient, Referral, Visit
from core.models import AuditLog, Facility, Village


class SyncApiTests(APITestCase):
    def setUp(self):
        self.facility = Facility.objects.create(code="KAT", name="Katsina PHC", lga="Katsina", state="Katsina")
        self.other_facility = Facility.objects.create(code="KAN", name="Kano PHC", lga="Kano", state="Kano")
        self.village = Village.objects.create(facility=self.facility, name="Kofar Sauri")
        self.other_village = Village.objects.create(facility=self.other_facility, name="Sabon Gari")

        self.worker = User.objects.create_user(
            email="amina@kulacare.ng",
            password="WorkerPass123!",
            full_name="Amina Bello",
            role=User.Role.HEALTH_WORKER,
            facility=self.facility,
            device_code="D1",
        )
        self.worker.villages.add(self.village)

    def _login_worker(self):
        res = self.client.post(
            "/api/v1/auth/login/",
            {"email": "amina@kulacare.ng", "password": "WorkerPass123!"},
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        return res.data

    def test_login_and_logout(self):
        data = self._login_worker()
        self.assertIn("token", data)
        self.assertEqual(data["facility"]["code"], "KAT")
        self.assertEqual(data["user"]["device_code"], "D1")

        # Invalid password fails
        bad = self.client.post(
            "/api/v1/auth/login/",
            {"email": "amina@kulacare.ng", "password": "wrong"},
            format="json",
        )
        self.assertEqual(bad.status_code, status.HTTP_401_UNAUTHORIZED)

        # Logout revokes token
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {data['token']}")
        out = self.client.post("/api/v1/auth/logout/")
        self.assertEqual(out.status_code, status.HTTP_200_OK)
        after = self.client.get("/api/v1/bootstrap/")
        self.assertEqual(after.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_idempotent_batch_sync_and_override_audit(self):
        token = self._login_worker()["token"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token}")

        patient_id = str(uuid.uuid4())
        visit_id = str(uuid.uuid4())
        referral_id = str(uuid.uuid4())
        now_iso = timezone.now().isoformat()

        payload = {
            "batch_id": str(uuid.uuid4()),
            "device_time": now_iso,
            "patients": [
                {
                    "id": patient_id,
                    "patient_number": "KAT-D1-00001",
                    "village_id": self.village.id,
                    "full_name": "Musa Ibrahim",
                    "sex": "M",
                    "age_months_at_reg": 14,
                    "caregiver_name": "Hauwa Ibrahim",
                    "created_at_device": now_iso,
                }
            ],
            "visits": [
                {
                    "id": visit_id,
                    "patient_id": patient_id,
                    "village_id": self.village.id,
                    "rule_set_version": "imci-child-2014-v1.0",
                    "age_months": 14,
                    "weight_kg": "9.40",
                    "temp_c": "38.8",
                    "resp_rate": 46,
                    "danger_signs": {"convulsions_history": True},
                    "symptoms": {"has_fever": True},
                    "system_triage_level": "RED",
                    "final_triage_level": "RED",
                    "is_overridden": False,
                    "fired_rules": [{"rule_id": "GDS-003", "level": "RED"}],
                    "recorded_at_device": now_iso,
                }
            ],
            "referrals": [
                {
                    "id": referral_id,
                    "visit_id": visit_id,
                    "patient_id": patient_id,
                    "destination_facility": "General Hospital Katsina",
                    "urgency": "URGENT",
                    "summary_note": "Convulsions + fever 38.8C",
                    "created_at_device": now_iso,
                }
            ],
        }

        # First upload -> created
        res1 = self.client.post("/api/v1/sync/", payload, format="json")
        self.assertEqual(res1.status_code, status.HTTP_200_OK)
        self.assertEqual(res1.data["results"]["patients"][0]["status"], "created")
        self.assertEqual(res1.data["results"]["visits"][0]["status"], "created")
        self.assertEqual(res1.data["results"]["referrals"][0]["status"], "created")

        # Replay exact same payload -> already_synced & 0 duplicates
        res2 = self.client.post("/api/v1/sync/", payload, format="json")
        self.assertEqual(res2.status_code, status.HTTP_200_OK)
        self.assertEqual(res2.data["results"]["patients"][0]["status"], "already_synced")
        self.assertEqual(res2.data["results"]["visits"][0]["status"], "already_synced")
        self.assertEqual(res2.data["results"]["referrals"][0]["status"], "already_synced")
        self.assertEqual(Patient.objects.count(), 1)
        self.assertEqual(Visit.objects.count(), 1)
        self.assertEqual(Referral.objects.count(), 1)

    def test_cross_facility_village_rejected(self):
        token = self._login_worker()["token"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token}")
        now_iso = timezone.now().isoformat()

        res = self.client.post(
            "/api/v1/sync/",
            {
                "batch_id": str(uuid.uuid4()),
                "patients": [
                    {
                        "id": str(uuid.uuid4()),
                        "patient_number": "KAT-D1-00099",
                        "village_id": self.other_village.id,
                        "full_name": "Test Child",
                        "sex": "F",
                        "created_at_device": now_iso,
                    }
                ],
            },
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data["results"]["patients"][0]["status"], "error")
        self.assertEqual(Patient.objects.count(), 0)

    def test_override_requires_reason_and_logs_audit(self):
        token = self._login_worker()["token"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token}")
        now_iso = timezone.now().isoformat()
        patient_id = str(uuid.uuid4())
        Patient.objects.create(
            id=patient_id,
            patient_number="KAT-D1-00002",
            facility=self.facility,
            village=self.village,
            registered_by=self.worker,
            full_name="Aisha",
            sex="F",
            created_at_device=timezone.now(),
        )

        # Missing reason -> error
        res_bad = self.client.post(
            "/api/v1/sync/",
            {
                "batch_id": str(uuid.uuid4()),
                "visits": [
                    {
                        "id": str(uuid.uuid4()),
                        "patient_id": patient_id,
                        "village_id": self.village.id,
                        "rule_set_version": "imci-child-2014-v1.0",
                        "system_triage_level": "YELLOW",
                        "final_triage_level": "RED",
                        "is_overridden": True,
                        "override_reason": "",
                        "recorded_at_device": now_iso,
                    }
                ],
            },
            format="json",
        )
        self.assertEqual(res_bad.data["results"]["visits"][0]["status"], "error")

        # With reason -> created + audit log
        res_ok = self.client.post(
            "/api/v1/sync/",
            {
                "batch_id": str(uuid.uuid4()),
                "visits": [
                    {
                        "id": str(uuid.uuid4()),
                        "patient_id": patient_id,
                        "village_id": self.village.id,
                        "rule_set_version": "imci-child-2014-v1.0",
                        "system_triage_level": "YELLOW",
                        "final_triage_level": "RED",
                        "is_overridden": True,
                        "override_reason": "Child looks clinically distressed",
                        "recorded_at_device": now_iso,
                    }
                ],
            },
            format="json",
        )
        self.assertEqual(res_ok.data["results"]["visits"][0]["status"], "created")
        self.assertTrue(AuditLog.objects.filter(action="TRIAGE_OVERRIDDEN").exists())
