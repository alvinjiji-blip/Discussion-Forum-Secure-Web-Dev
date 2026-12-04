
from django.db import models


class Admin_RegDB(models.Model):

    ROLE_CHOICES = [
        ('SUPER_ADMIN', 'Super Admin'),
        ('ADMIN', 'Admin'),
    ]

    email = models.EmailField(unique=True)
    password = models.CharField(max_length=255)

    role = models.CharField(
        max_length=20,
        choices=ROLE_CHOICES,
        default='ADMIN'
    )

    is_active = models.BooleanField(default=True)
    # Login attempt protection
    failed_login_attempts = models.PositiveIntegerField(default=0)
    locked_until = models.DateTimeField(null=True, blank=True)
    def __str__(self):
        return f"{self.email} ({self.role})"


class AdminInvitation(models.Model):

    code_hash = models.CharField(max_length=64, unique=True)

    created_by = models.ForeignKey(
        Admin_RegDB,
        on_delete=models.PROTECT,
        related_name='created_invitations'
    )

    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()

    used_at = models.DateTimeField(
        null=True,
        blank=True
    )

    used_by = models.ForeignKey(
        Admin_RegDB,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='used_invitations'
    )

    is_revoked = models.BooleanField(default=False)

    def __str__(self):
        return f"Invitation created by {self.created_by.email}"


class AdminAuditLog(models.Model):

    ACTION_CHOICES = [
        ('CREATE_CATEGORY', 'Created Category'),
        ('DELETE_CATEGORY', 'Deleted Category'),
        ('DELETE_USER', 'Deleted User'),
        ('ACCEPT_REQUEST', 'Accepted Category Request'),
        ('REVOKE_INVITATION', 'Revoked Invitation'),
        ('DEACTIVATE_ADMIN', 'Deactivated Admin'),
        ('ACTIVATE_ADMIN', 'Activated Admin'),
        ('DELETE_ADMIN', 'Deleted Admin'),
        ('DELETE_REQUEST','Deleted Category Request'),
        ('UPDATE_CATEGORY','Updated Category'),
    ]


    admin = models.ForeignKey(
        Admin_RegDB,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='audit_logs'
    )

    action = models.CharField(
        max_length=30,
        choices=ACTION_CHOICES
    )

    description = models.TextField()

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        admin_email = self.admin.email if self.admin else "Deleted Admin"
        return f"{admin_email} - {self.get_action_display()}"
