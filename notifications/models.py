from django.db import models
from django.conf import settings

if getattr(settings, 'USE_MONGODB', False):
    from django_mongodb_backend.fields import ObjectIdAutoField
    AutoPkField = ObjectIdAutoField
else:
    AutoPkField = models.BigAutoField


class Notification(models.Model):
    """Internal user notifications for platform and academic events."""
    NOTIFICATION_TYPES = (
        ('answer_posted', 'New Answer Posted'),
        ('teacher_answered', 'Faculty Answered Your Question'),
        ('upvote_received', 'Upvote Received'),
        ('answer_accepted', 'Answer Accepted as Solution'),
        ('answer_verified', 'Answer Verified by Faculty'),
        ('resource_approved', 'Study Material Approved'),
        ('resource_rejected', 'Study Material Rejected'),
        ('content_reported', 'Content Moderation Alert'),
        ('new_discussion', 'New Discussion in Followed Subject'),
        ('announcement', 'University Announcement'),
    )

    id = AutoPkField(primary_key=True)
    recipient = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='notifications')
    sender = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='sent_notifications')
    notification_type = models.CharField(max_length=30, choices=NOTIFICATION_TYPES, db_index=True)
    title = models.CharField(max_length=255)
    message = models.TextField()
    link = models.CharField(max_length=255, blank=True)
    is_read = models.BooleanField(default=False, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        verbose_name = 'Notification'
        verbose_name_plural = 'Notifications'
        ordering = ['-created_at']

    def __str__(self):
        return f"To: {self.recipient.username} - {self.title}"

    @classmethod
    def send_notification(cls, recipient, notification_type, title, message, link='', sender=None):
        """Helper to create and dispatch notification."""
        return cls.objects.create(
            recipient=recipient,
            sender=sender,
            notification_type=notification_type,
            title=title,
            message=message,
            link=link
        )
