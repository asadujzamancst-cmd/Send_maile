from django.urls import path
from . import views

urlpatterns = [
    path('', views.dashboard, name='dashboard'),

    # Gmail config
    path('gmail/', views.gmail_config_list, name='gmail_config_list'),
    path('gmail/add/', views.gmail_config_create, name='gmail_config_create'),
    path('gmail/<int:pk>/delete/', views.gmail_config_delete, name='gmail_config_delete'),

    # Templates
    path('templates/', views.template_list, name='template_list'),
    path('templates/create/', views.template_create, name='template_create'),
    path('templates/<int:pk>/edit/', views.template_edit, name='template_edit'),
    path('templates/<int:pk>/delete/', views.template_delete, name='template_delete'),

    # Recipient lists
    path('recipients/', views.recipient_list_view, name='recipient_list'),
    path('recipients/upload/', views.recipient_upload, name='recipient_upload'),
    path('recipients/<int:pk>/preview/', views.recipient_preview, name='recipient_preview'),
    path('recipients/<int:pk>/delete/', views.recipient_list_delete, name='recipient_list_delete'),

    # Compose & send
    path('compose/', views.compose, name='compose'),
    path('send/', views.send_emails, name='send_emails'),

    # Campaigns
    path('campaigns/', views.campaign_list, name='campaign_list'),
]
