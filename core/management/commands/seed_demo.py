from django.core.management.base import BaseCommand
from accounts.models import User
from core.models import Facility, Village


class Command(BaseCommand):
    help = "Seed demo Facility, Villages, Admin, Supervisor, and Health Worker accounts (idempotent)."

    def handle(self, *args, **options):
        facility, _ = Facility.objects.get_or_create(
            code="KAT",
            defaults={
                "name": "Katsina Central PHC",
                "lga": "Katsina",
                "state": "Katsina",
            },
        )

        village_names = ["Kofar Sauri", "Shinkafi", "Kofar Marusa"]
        villages = []
        for name in village_names:
            v, _ = Village.objects.get_or_create(facility=facility, name=name)
            villages.append(v)

        # Unified Admin & Supervisor account (remove legacy separate supervisor if present)
        User.objects.filter(email="supervisor@kulacare.ng").delete()

        admin_user, created = User.objects.get_or_create(
            email="admin@kulacare.ng",
            defaults={
                "full_name": "Dr. Ibrahim Admin",
                "role": User.Role.ADMIN,
                "facility": facility,
                "is_staff": True,
                "is_superuser": True,
                "is_active": True,
            },
        )
        if created:
            admin_user.set_password("AdminPass123!")
            admin_user.save()

        # Health Worker 1 (Device D1)
        w1, created = User.objects.get_or_create(
            email="amina@kulacare.ng",
            defaults={
                "full_name": "Amina Bello (CHEW)",
                "role": User.Role.HEALTH_WORKER,
                "facility": facility,
                "device_code": "D1",
                "is_active": True,
            },
        )
        if created:
            w1.set_password("WorkerPass123!")
            w1.save()
        w1.villages.set(villages)

        # Health Worker 2 (Device D2)
        w2, created = User.objects.get_or_create(
            email="musa@kulacare.ng",
            defaults={
                "full_name": "Musa Abdullahi (JCHEW)",
                "role": User.Role.HEALTH_WORKER,
                "facility": facility,
                "device_code": "D2",
                "is_active": True,
            },
        )
        if created:
            w2.set_password("WorkerPass123!")
            w2.save()
        w2.villages.set(villages[:2])

        self.stdout.write(self.style.SUCCESS("Seeded KulaCare demo data successfully!"))
        self.stdout.write("  Admin & Supervisor: admin@kulacare.ng / AdminPass123!")
        self.stdout.write("  Health Worker 1:    amina@kulacare.ng / WorkerPass123! (Facility KAT, Device D1)")
        self.stdout.write("  Health Worker 2:    musa@kulacare.ng / WorkerPass123!  (Facility KAT, Device D2)")
