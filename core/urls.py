from django.urls import path
from . import views

app_name = 'core'

urlpatterns = [
    path('', views.landing_page_view, name='landing'),
    path('search/', views.global_search_view, name='global_search'),
    path('search/suggestions/', views.search_suggestions_ajax, name='search_suggestions'),
    path('preferences/ui/', views.set_ui_preferences_view, name='set_ui_preferences'),
    path('unauthorized/', views.unauthorized_view, name='unauthorized'),
    path('report/submit/', views.submit_report_view, name='submit_report'),

    # Admin Management routes
    path('administration/reports/', views.admin_reports_list, name='admin_reports'),
    path('administration/reports/<str:report_id>/resolve/', views.admin_resolve_report, name='admin_resolve_report'),
    path('administration/announcements/', views.admin_announcements_list, name='admin_announcements'),
    path('administration/announcements/create/', views.admin_create_announcement, name='admin_create_announcement'),
    path('administration/announcements/<str:announcement_id>/delete/', views.admin_delete_announcement, name='admin_delete_announcement'),
    path('administration/settings/', views.admin_platform_settings, name='admin_settings'),
    path('administration/audit-logs/', views.admin_audit_logs, name='admin_audit_logs'),
]
