import csv
import io
import json
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

import openpyxl
from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .models import EmailCampaign, EmailTemplate, GmailConfig, RecipientList


def parse_recipients_from_file(file_obj):
    """Parse CSV or Excel file and return list of dicts with 'name' and 'email'."""
    recipients = []
    filename = file_obj.name.lower()

    if filename.endswith('.csv'):
        content = file_obj.read().decode('utf-8-sig')
        reader = csv.DictReader(io.StringIO(content))
        for row in reader:
            email = (row.get('email') or row.get('Email') or row.get('EMAIL') or '').strip()
            name = (row.get('name') or row.get('Name') or row.get('NAME') or '').strip()
            if email:
                recipients.append({'email': email, 'name': name})

    elif filename.endswith(('.xlsx', '.xls')):
        wb = openpyxl.load_workbook(file_obj)
        ws = wb.active
        headers = [str(cell.value).lower().strip() if cell.value else '' for cell in ws[1]]
        email_col = next((i for i, h in enumerate(headers) if 'email' in h), None)
        name_col = next((i for i, h in enumerate(headers) if 'name' in h), None)
        for row in ws.iter_rows(min_row=2, values_only=True):
            email = str(row[email_col]).strip() if email_col is not None and row[email_col] else ''
            name = str(row[name_col]).strip() if name_col is not None and row[name_col] else ''
            if email and email != 'None':
                recipients.append({'email': email, 'name': name})

    return recipients


def send_bulk_emails(campaign, recipients):
    """Send personalized emails via Gmail SMTP."""
    config = campaign.gmail_config
    sent = 0
    failed = 0

    try:
        server = smtplib.SMTP('smtp.gmail.com', 587)
        server.starttls()
        server.login(config.email, config.app_password)
    except Exception as e:
        campaign.status = 'failed'
        campaign.save()
        return 0, len(recipients), str(e)

    for recipient in recipients:
        try:
            name = recipient.get('name', '')
            email = recipient.get('email', '')

            subject = campaign.subject.replace('{{name}}', name).replace('{{email}}', email)
            html_body = campaign.body_html.replace('{{name}}', name).replace('{{email}}', email)
            text_body = ''.join(
                c for c in html_body if ord(c) < 128
            ) if not campaign.body_html else None

            msg = MIMEMultipart('alternative')
            msg['Subject'] = subject
            msg['From'] = f"{config.display_name} <{config.email}>" if config.display_name else config.email
            msg['To'] = email

            part1 = MIMEText(text_body or html_body, 'plain')
            part2 = MIMEText(html_body, 'html')
            msg.attach(part1)
            msg.attach(part2)

            server.sendmail(config.email, email, msg.as_string())
            sent += 1
        except Exception:
            failed += 1

    server.quit()
    return sent, failed, None


# ─── Views ────────────────────────────────────────────────────────────────────

@login_required
def dashboard(request):
    campaigns = EmailCampaign.objects.order_by('-created_at')[:10]
    templates = EmailTemplate.objects.order_by('-created_at')[:5]
    recipient_lists = RecipientList.objects.order_by('-uploaded_at')[:5]
    gmail_configs = GmailConfig.objects.filter(is_active=True)
    return render(request, 'mailer/dashboard.html', {
        'campaigns': campaigns,
        'templates': templates,
        'recipient_lists': recipient_lists,
        'gmail_configs': gmail_configs,
    })


# ── Gmail Config ──────────────────────────────────────────────────────────────

@login_required
def gmail_config_list(request):
    configs = GmailConfig.objects.all().order_by('-created_at')
    return render(request, 'mailer/gmail_config_list.html', {'configs': configs})


@login_required
def gmail_config_create(request):
    if request.method == 'POST':
        email = request.POST.get('email', '').strip()
        app_password = request.POST.get('app_password', '').strip()
        display_name = request.POST.get('display_name', '').strip()
        if email and app_password:
            GmailConfig.objects.create(email=email, app_password=app_password, display_name=display_name)
            messages.success(request, 'Gmail account added successfully.')
            return redirect('gmail_config_list')
        messages.error(request, 'Email and App Password are required.')
    return render(request, 'mailer/gmail_config_form.html')


@login_required
def gmail_config_delete(request, pk):
    config = get_object_or_404(GmailConfig, pk=pk)
    if request.method == 'POST':
        config.delete()
        messages.success(request, 'Gmail config deleted.')
    return redirect('gmail_config_list')


# ── Templates ─────────────────────────────────────────────────────────────────

@login_required
def template_list(request):
    templates = EmailTemplate.objects.order_by('-created_at')
    return render(request, 'mailer/template_list.html', {'templates': templates})


@login_required
def template_create(request):
    if request.method == 'POST':
        name = request.POST.get('name', '').strip()
        subject = request.POST.get('subject', '').strip()
        body_html = request.POST.get('body_html', '').strip()
        if name and subject and body_html:
            EmailTemplate.objects.create(name=name, subject=subject, body_html=body_html)
            messages.success(request, 'Template saved.')
            return redirect('template_list')
        messages.error(request, 'All fields are required.')
    return render(request, 'mailer/template_form.html')


@login_required
def template_edit(request, pk):
    template = get_object_or_404(EmailTemplate, pk=pk)
    if request.method == 'POST':
        template.name = request.POST.get('name', '').strip()
        template.subject = request.POST.get('subject', '').strip()
        template.body_html = request.POST.get('body_html', '').strip()
        template.save()
        messages.success(request, 'Template updated.')
        return redirect('template_list')
    return render(request, 'mailer/template_form.html', {'template': template})


@login_required
def template_delete(request, pk):
    template = get_object_or_404(EmailTemplate, pk=pk)
    if request.method == 'POST':
        template.delete()
        messages.success(request, 'Template deleted.')
    return redirect('template_list')


# ── Recipient Lists ───────────────────────────────────────────────────────────

@login_required
def recipient_list_view(request):
    lists = RecipientList.objects.order_by('-uploaded_at')
    return render(request, 'mailer/recipient_list.html', {'lists': lists})


@login_required
def recipient_upload(request):
    if request.method == 'POST' and request.FILES.get('file'):
        name = request.POST.get('name', '').strip()
        file_obj = request.FILES['file']
        try:
            recipients = parse_recipients_from_file(file_obj)
            file_obj.seek(0)
            rec_list = RecipientList.objects.create(
                name=name or file_obj.name,
                file=file_obj,
                total_count=len(recipients)
            )
            messages.success(request, f'Uploaded {len(recipients)} recipients.')
            return redirect('recipient_list')
        except Exception as e:
            messages.error(request, f'Error parsing file: {e}')
    return render(request, 'mailer/recipient_upload.html')


@login_required
def recipient_preview(request, pk):
    rec_list = get_object_or_404(RecipientList, pk=pk)
    try:
        rec_list.file.open()
        recipients = parse_recipients_from_file(rec_list.file)
        rec_list.file.close()
    except Exception as e:
        recipients = []
    return JsonResponse({'recipients': recipients})


@login_required
def recipient_list_delete(request, pk):
    rec_list = get_object_or_404(RecipientList, pk=pk)
    if request.method == 'POST':
        rec_list.delete()
        messages.success(request, 'Recipient list deleted.')
    return redirect('recipient_list')


# ── Compose & Send ────────────────────────────────────────────────────────────

@login_required
def compose(request):
    gmail_configs = GmailConfig.objects.filter(is_active=True)
    templates = EmailTemplate.objects.order_by('-created_at')
    recipient_lists = RecipientList.objects.order_by('-uploaded_at')
    return render(request, 'mailer/compose.html', {
        'gmail_configs': gmail_configs,
        'templates': templates,
        'recipient_lists': recipient_lists,
    })


@login_required
@require_POST
def send_emails(request):
    gmail_id = request.POST.get('gmail_config')
    subject = request.POST.get('subject', '').strip()
    body_html = request.POST.get('body_html', '').strip()
    campaign_name = request.POST.get('campaign_name', 'Campaign').strip()
    recipient_list_id = request.POST.get('recipient_list')
    selected_emails_json = request.POST.get('selected_emails', '[]')

    if not all([gmail_id, subject, body_html]):
        messages.error(request, 'Gmail account, subject, and body are required.')
        return redirect('compose')

    gmail_config = get_object_or_404(GmailConfig, pk=gmail_id)
    rec_list = get_object_or_404(RecipientList, pk=recipient_list_id) if recipient_list_id else None

    # Parse selected emails
    try:
        selected_emails = json.loads(selected_emails_json)
    except Exception:
        selected_emails = []

    # Load all recipients from file
    all_recipients = []
    if rec_list:
        try:
            rec_list.file.open()
            all_recipients = parse_recipients_from_file(rec_list.file)
            rec_list.file.close()
        except Exception:
            pass

    # Filter to selected if not sending all
    if selected_emails:
        recipients = [r for r in all_recipients if r['email'] in selected_emails]
    else:
        recipients = all_recipients

    if not recipients:
        messages.error(request, 'No recipients selected.')
        return redirect('compose')

    # Create campaign record
    campaign = EmailCampaign.objects.create(
        name=campaign_name,
        gmail_config=gmail_config,
        subject=subject,
        body_html=body_html,
        recipient_list=rec_list,
        selected_emails=','.join(selected_emails),
        status='sending',
    )

    sent, failed, error = send_bulk_emails(campaign, recipients)
    campaign.total_sent = sent
    campaign.total_failed = failed
    campaign.status = 'done' if not error else 'failed'
    campaign.sent_at = timezone.now()
    campaign.save()

    if error:
        messages.error(request, f'Failed to connect to Gmail: {error}')
    else:
        messages.success(request, f'✅ Sent {sent} emails successfully! {failed} failed.')

    return redirect('dashboard')


# ── Campaign History ──────────────────────────────────────────────────────────

@login_required
def campaign_list(request):
    campaigns = EmailCampaign.objects.order_by('-created_at')
    return render(request, 'mailer/campaign_list.html', {'campaigns': campaigns})
