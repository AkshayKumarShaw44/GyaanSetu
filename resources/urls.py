from django.urls import path
from . import views

app_name = 'resources'

urlpatterns = [
    path('', views.resource_list_view, name='resource_list'),
    path('upload/', views.upload_resource_view, name='upload_resource'),
    path('<str:resource_id>/', views.resource_detail_view, name='resource_detail'),
    path('<str:resource_id>/preview/', views.pdf_preview_view, name='pdf_preview'),
    path('<str:resource_id>/download/', views.download_resource_view, name='download_resource'),

    # Faculty & Admin Verification Workflow
    path('management/pending/', views.pending_resources_queue, name='pending_resources_queue'),
    path('<str:resource_id>/verify/', views.verify_resource_view, name='verify_resource'),
    path('<str:resource_id>/reject/', views.reject_resource_view, name='reject_resource'),
    path('<str:resource_id>/delete/', views.delete_resource_view, name='delete_resource'),

    # Admin Management
    path('administration/all/', views.admin_resources_list, name='admin_resources_list'),
    path('administration/<str:resource_id>/toggle-official/', views.admin_toggle_official, name='admin_toggle_official'),
]
