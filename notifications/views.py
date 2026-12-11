from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from .models import Notification


def notifications_list_view(request):
    """User notifications center."""
    if not request.user.is_authenticated:
        return redirect('accounts:login')

    filter_type = request.GET.get('filter', 'all')
    notifications = Notification.objects.filter(recipient=request.user)

    if filter_type == 'unread':
        notifications = notifications.filter(is_read=False)

    context = {
        'notifications': notifications.order_by('-created_at')[:40],
        'filter_type': filter_type,
        'unread_count': Notification.objects.filter(recipient=request.user, is_read=False).count(),
    }
    return render(request, 'notifications/notification_list.html', context)


def mark_all_read_view(request):
    """Mark all unread notifications as read."""
    if not request.user.is_authenticated:
        return redirect('accounts:login')

    if request.method == 'POST':
        Notification.objects.filter(recipient=request.user, is_read=False).update(is_read=True)
        messages.success(request, "All notifications marked as read.")

    return redirect('notifications:list')


def mark_as_read_view(request, notification_id):
    """Mark a single notification as read and route to linked target."""
    if not request.user.is_authenticated:
        return redirect('accounts:login')

    notification = get_object_or_404(Notification, id=notification_id, recipient=request.user)
    notification.is_read = True
    notification.save(update_fields=['is_read'])

    if notification.link:
        return redirect(notification.link)
    return redirect('notifications:list')
