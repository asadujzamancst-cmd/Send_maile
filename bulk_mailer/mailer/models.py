from django.db import models


class GmailConfig(models.Model):
    """Stores the admin's Gmail credentials for sending emails."""
    email = models.EmailField(unique=True)
    app_password = models.CharField(max_length=255)
    display_name = models.CharField(max_length=100, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.display_name} <{self.email}>" if self.display_name else self.email

    class Meta:
        verbose_name = "Gmail Configuration"


class EmailTemplate(models.Model):
    """Reusable HTML or plain-text email templates."""
    name = models.CharField(max_length=200)
    subject = models.CharField(max_length=500)
    body_html = models.TextField(
        help_text="Use {{name}}, {{email}} as placeholders for personalization."
    )
    body_text = models.TextField(
        blank=True,
        help_text="Plain text fallback. Leave blank to auto-strip HTML."
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.name


class RecipientList(models.Model):
    """An uploaded CSV/Excel file of recipients."""
    name = models.CharField(max_length=200)
    file = models.FileField(upload_to='uploads/')
    uploaded_at = models.DateTimeField(auto_now_add=True)
    total_count = models.PositiveIntegerField(default=0)

    def __str__(self):
        return f"{self.name} ({self.total_count} recipients)"


class EmailCampaign(models.Model):
    """Tracks a bulk email sending job."""
    STATUS_CHOICES = [
        ('draft', 'Draft'),
        ('sending', 'Sending'),
        ('done', 'Done'),
        ('failed', 'Failed'),
    ]

    name = models.CharField(max_length=200)
    gmail_config = models.ForeignKey(GmailConfig, on_delete=models.SET_NULL, null=True)
    template = models.ForeignKey(EmailTemplate, on_delete=models.SET_NULL, null=True, blank=True)
    subject = models.CharField(max_length=500)
    body_html = models.TextField()
    recipient_list = models.ForeignKey(RecipientList, on_delete=models.SET_NULL, null=True, blank=True)
    selected_emails = models.TextField(
        blank=True,
        help_text="Comma-separated list of selected recipient emails."
    )
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='draft')
    total_sent = models.PositiveIntegerField(default=0)
    total_failed = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    sent_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"{self.name} [{self.status}]"
