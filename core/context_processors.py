from .models import PlatformSetting, Announcement


def global_context(request):
    """
    Context processor providing global university identity,
    active announcements, and user notifications to all templates.
    """
    context = {
        'platform_settings': PlatformSetting.get_settings(),
        'unread_notifications_count': 0,
        'recent_announcements': [],
        'followed_subject_ids': [],
    }

    try:
        # Load pinned active announcements
        context['recent_announcements'] = Announcement.objects.filter(is_active=True, is_pinned=True)[:3]
    except Exception:
        pass

    if hasattr(request, 'user') and request.user.is_authenticated:
        try:
            from notifications.models import Notification
            context['unread_notifications_count'] = Notification.objects.filter(
                recipient=request.user,
                is_read=False
            ).count()
        except Exception:
            pass

        try:
            from academics.models import SubjectFollow
            context['followed_subject_ids'] = list(
                SubjectFollow.objects.filter(user=request.user).values_list('subject_id', flat=True)
            )
        except Exception:
            pass

    return context
