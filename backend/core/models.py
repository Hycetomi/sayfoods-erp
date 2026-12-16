import uuid

from django.contrib.auth.models import AbstractUser
from django.db import models


class UUIDTimeStampedModel(models.Model):
    """Abstract base model providing UUID primary keys and audit timestamps."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = models.Manager()

    class Meta:
        abstract = True


class Location(UUIDTimeStampedModel):
    name = models.CharField(max_length=120, unique=True)
    code = models.CharField(max_length=24, unique=True)
    address = models.TextField(blank=True)
    can_repackage = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return f"{self.name} ({self.code})"


class User(AbstractUser):
    class Role(models.TextChoices):
        ADMIN = "ADMIN", "Admin"
        HQ_MANAGER = "HQ_MANAGER", "HQ Manager"
        BRANCH_SALES_REP = "BRANCH_SALES_REP", "Branch Sales Rep"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    role = models.CharField(
        max_length=24,
        choices=Role.choices,
        default=Role.BRANCH_SALES_REP,
    )
    assigned_location = models.ForeignKey(
        Location,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="users",
    )
    phone = models.CharField(max_length=32, blank=True)

    class Meta:
        ordering = ["username"]

    def __str__(self):
        return f"{self.username} ({self.get_role_display()})"


class StaffProfile(UUIDTimeStampedModel):
    class EmploymentStatus(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        SUSPENDED = "SUSPENDED", "Suspended"
        TERMINATED = "TERMINATED", "Terminated"
        RESIGNED = "RESIGNED", "Resigned"

    user = models.OneToOneField(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="staff_profile",
    )
    location = models.ForeignKey(
        Location,
        on_delete=models.PROTECT,
        related_name="staff_members",
    )
    full_name = models.CharField(max_length=150)
    job_title = models.CharField(max_length=100)
    phone = models.CharField(max_length=32)
    email = models.EmailField(blank=True)
    address = models.TextField(blank=True)
    date_of_birth = models.DateField(null=True, blank=True)

    guarantor_name = models.CharField(max_length=150, blank=True)
    guarantor_phone = models.CharField(max_length=32, blank=True)
    guarantor_address = models.TextField(blank=True)

    hire_date = models.DateField()
    employment_status = models.CharField(
        max_length=20,
        choices=EmploymentStatus.choices,
        default=EmploymentStatus.ACTIVE,
    )
    base_salary = models.DecimalField(max_digits=14, decimal_places=2)

    bank_name = models.CharField(max_length=100, blank=True)
    bank_account_number = models.CharField(max_length=32, blank=True)
    bank_account_name = models.CharField(max_length=150, blank=True)

    class Meta:
        ordering = ["full_name"]

    def __str__(self):
        return f"{self.full_name} - {self.job_title}"


class Notification(UUIDTimeStampedModel):
    class NotificationType(models.TextChoices):
        PENDING_TRANSFER = "PENDING_TRANSFER", "Pending Transfer Verification"
        REPORT_READY = "REPORT_READY", "Period-End Report Ready"
        LOW_STOCK = "LOW_STOCK", "Low Packaging Stock"
        SYSTEM = "SYSTEM", "System Alert"

    recipient = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="notifications",
    )
    notification_type = models.CharField(
        max_length=32,
        choices=NotificationType.choices,
        default=NotificationType.SYSTEM,
    )
    title = models.CharField(max_length=200)
    message = models.TextField()
    reference_id = models.UUIDField(null=True, blank=True)
    is_read = models.BooleanField(default=False)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.title} -> {self.recipient.username}"
