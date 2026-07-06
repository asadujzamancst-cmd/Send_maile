from django.contrib import admin
from .models import GmailConfig, EmailTemplate, RecipientList, EmailCampaign

admin.site.register(GmailConfig)
admin.site.register(EmailTemplate)
admin.site.register(RecipientList)
admin.site.register(EmailCampaign)
