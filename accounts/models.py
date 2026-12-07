from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.db import models
from django.utils import timezone


class UserManager(BaseUserManager):
    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError("Email address is required.")
        email = self.normalize_email(email).lower()
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault("full_name", "KulaCare Admin")
        extra_fields.setdefault("role", User.Role.ADMIN)
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_active", True)
        return self.create_user(email, password, **extra_fields)


class User(AbstractBaseUser, PermissionsMixin):
    class Role(models.TextChoices):
        HEALTH_WORKER = "HEALTH_WORKER", "Health Worker (CHW/CHEW)"
        SUPERVISOR = "SUPERVISOR", "Admin & Supervisor"
        ADMIN = "ADMIN", "Admin & Supervisor"

    email = models.EmailField(unique=True)
    full_name = models.CharField(max_length=150)
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.HEALTH_WORKER, db_index=True)

    facility = models.ForeignKey(
        "core.Facility",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="users",
    )
    villages = models.ManyToManyField(
        "core.Village",
        blank=True,
        related_name="health_workers",
        help_text="Villages served by this health worker.",
    )
    device_code = models.CharField(
        max_length=10,
        blank=True,
        help_text="Short device code unique per facility (e.g., D1, D2) for offline Patient Numbers.",
    )
    last_synced_at = models.DateTimeField(null=True, blank=True)

    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    date_joined = models.DateTimeField(default=timezone.now)

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["full_name"]

    class Meta:
        ordering = ["full_name", "email"]
        constraints = [
            models.UniqueConstraint(
                fields=["facility", "device_code"],
                condition=~models.Q(device_code=""),
                name="unique_device_code_per_facility",
            )
        ]

    def save(self, *args, **kwargs):
        self.email = self.email.strip().lower()
        if self.device_code:
            self.device_code = self.device_code.strip().upper()
        super().save(*args, **kwargs)

    @property
    def is_supervisor_or_admin(self):
        return self.role in (self.Role.SUPERVISOR, self.Role.ADMIN) or self.is_superuser

    def __str__(self):
        return f"{self.full_name} ({self.email})"
