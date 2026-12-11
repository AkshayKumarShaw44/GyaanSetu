from django.db import models
from django.conf import settings

if getattr(settings, 'USE_MONGODB', False):
    from django_mongodb_backend.fields import ObjectIdAutoField
    AutoPkField = ObjectIdAutoField
else:
    AutoPkField = models.BigAutoField


class Announcement(models.Model):
    """University-wide or department-specific administrative notices."""
    id = AutoPkField(primary_key=True)
    title = models.CharField(max_length=255)
    content = models.TextField()
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='announcements')
    department = models.CharField(max_length=150, default='All Departments')
    is_pinned = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Announcement'
        verbose_name_plural = 'Announcements'
        ordering = ['-is_pinned', '-created_at']

    def __str__(self):
        return f"{self.title} [{self.department}]"


class Report(models.Model):
    """Content moderation reports submitted by students or teachers."""
    TARGET_CHOICES = (
        ('question', 'Question'),
        ('answer', 'Answer'),
        ('resource', 'Study Material'),
    )

    REASON_CHOICES = (
        ('inappropriate', 'Inappropriate or Offensive Content'),
        ('incorrect', 'Academically Incorrect or Misleading'),
        ('spam', 'Spam or Promotional'),
        ('copyright', 'Copyright or Plagiarism'),
        ('other', 'Other Policy Violation'),
    )

    STATUS_CHOICES = (
        ('pending', 'Pending Review'),
        ('investigating', 'Under Investigation'),
        ('action_taken', 'Action Taken (Content Moderated)'),
        ('dismissed', 'Dismissed'),
    )

    id = AutoPkField(primary_key=True)
    reported_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='reports_submitted')
    target_type = models.CharField(max_length=20, choices=TARGET_CHOICES, db_index=True)
    target_id = models.CharField(max_length=100, db_index=True)
    reason = models.CharField(max_length=30, choices=REASON_CHOICES)
    description = models.TextField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending', db_index=True)
    action_note = models.TextField(blank=True)
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='reports_handled')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Report'
        verbose_name_plural = 'Reports'
        ordering = ['-created_at']

    def __str__(self):
        return f"Report #{self.id} on {self.target_type}:{self.target_id} ({self.get_status_display()})"


class ActivityLog(models.Model):
    """Audit trail for critical academic and administrative activities."""
    id = AutoPkField(primary_key=True)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='activity_logs')
    action_type = models.CharField(max_length=60, db_index=True)
    description = models.TextField()
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        verbose_name = 'Activity Log'
        verbose_name_plural = 'Activity Logs'
        ordering = ['-created_at']

    def __str__(self):
        actor = self.user.username if self.user else 'System'
        return f"[{self.created_at.strftime('%Y-%m-%d %H:%M')}] {actor}: {self.action_type}"


class PlatformSetting(models.Model):
    """University portal configuration settings."""
    id = AutoPkField(primary_key=True)
    university_name = models.CharField(max_length=200, default='GyaanSetu University')
    tagline = models.CharField(max_length=255, default='Connecting Knowledge, Empowering Students')
    logo = models.ImageField(upload_to='branding/', blank=True, null=True)
    academic_session = models.CharField(max_length=50, default='2025-2026')
    departments_list = models.TextField(
        default='Computer Science & Engineering, Information Technology, Electronics & Communication, Electrical Engineering, Mechanical Engineering, Civil Engineering, Mathematics & Computing, Physics & Applied Sciences',
        help_text='Comma-separated list of university departments'
    )
    semesters_info = models.CharField(max_length=120, default='Semesters 1 - 8 (B.Tech / M.Tech / B.Sc)')
    max_upload_size_mb = models.PositiveIntegerField(default=10)
    enable_peer_answers = models.BooleanField(default=True)
    enable_student_uploads = models.BooleanField(default=True)
    contact_email = models.EmailField(default='academics@gyaansetu.ac.in')
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Platform Setting'
        verbose_name_plural = 'Platform Settings'

    def __str__(self):
        return f"Configuration for {self.university_name}"

    def get_departments(self):
        return [d.strip() for d in self.departments_list.split(',') if d.strip()]

    @classmethod
    def get_settings(cls):
        obj = cls.objects.first()
        if not obj:
            obj = cls.objects.create(
                university_name='GyaanSetu University',
                tagline='Connecting Knowledge, Empowering Students',
                academic_session='2025-2026',
            )
        return obj
