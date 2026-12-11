from django.urls import path
from . import views

app_name = 'notifications'

urlpatterns = [
    path('', views.notifications_list_view, name='list'),
    path('mark-all-read/', views.mark_all_read_view, name='mark_all_read'),
    path('<str:notification_id>/read/', views.mark_as_read_view, name='mark_read'),
]
