"""
GyaanSetu Master URL Configuration
"""
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static

urlpatterns = [
    path('', include('core.urls', namespace='core')),
    path('', include('accounts.urls', namespace='accounts')),
    path('academics/', include('academics.urls', namespace='academics')),
    path('resources/', include('resources.urls', namespace='resources')),
    path('notifications/', include('notifications.urls', namespace='notifications')),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)

handler404 = 'core.views.custom_404_view'
handler500 = 'core.views.custom_500_view'
