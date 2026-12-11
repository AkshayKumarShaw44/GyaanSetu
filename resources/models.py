from django.db import models
from django.conf import settings
import os
from .validators import safe_resource_upload_path

if getattr(settings, 'USE_MONGODB', False):
    from django_mongodb_backend.fields import ObjectIdAutoField
    AutoPkField = ObjectIdAutoField
else:
    AutoPkField = models.BigAutoField


class NoteResource(models.Model):
    """Academic study material, verified notes, and faculty resources."""
    RESOURCE_TYPES = (
        ('lecture_note', 'Lecture Notes'),
        ('syllabus', 'Syllabus & Curriculum'),
        ('assignment', 'Assignment / Problem Set'),
        ('reference_book', 'Reference Guide'),
        ('question_paper', 'Previous Year Questions'),
        ('lab_manual', 'Lab Manual'),
    )

    STATUS_CHOICES = (
        ('pending', 'Pending Review'),
        ('approved', 'Approved & Verified'),
        ('rejected', 'Rejected'),
        ('archived', 'Archived'),
    )

    id = AutoPkField(primary_key=True)
    title = models.CharField(max_length=255, db_index=True)
    description = models.TextField(blank=True)
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='uploaded_resources')
    subject = models.ForeignKey('academics.Subject', on_delete=models.CASCADE, related_name='resources')
    file = models.FileField(upload_to=safe_resource_upload_path)
    file_name = models.CharField(max_length=255, blank=True)
    file_size_bytes = models.BigIntegerField(default=0)
    semester = models.PositiveSmallIntegerField(default=1)
    unit = models.CharField(max_length=100, default='Unit 1')
    resource_type = models.CharField(max_length=30, choices=RESOURCE_TYPES, default='lecture_note', db_index=True)
    tags = models.CharField(max_length=255, blank=True, help_text="Comma-separated tags e.g. trees, unit-3, exam-prep")

    # Verification workflow
    is_official = models.BooleanField(default=False, help_text="Uploaded directly by authorized faculty/admin")
    verification_status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending', db_index=True)
    verified_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='verified_resources')
    verification_note = models.TextField(blank=True)
    verified_at = models.DateTimeField(null=True, blank=True)

    download_count = models.PositiveIntegerField(default=0)
    upvotes_count = models.IntegerField(default=0, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Study Material'
        verbose_name_plural = 'Study Materials'
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.title} ({self.subject.subject_code} - {self.get_resource_type_display()})"

    @property
    def is_pdf(self):
        return self.file.name.lower().endswith('.pdf') if self.file else False

    @property
    def formatted_size(self):
        size = self.file_size_bytes
        if size < 1024:
            return f"{size} B"
        elif size < 1024 * 1024:
            return f"{size / 1024:.1f} KB"
        else:
            return f"{size / (1024 * 1024):.1f} MB"

    def get_upvotes_count(self):
        from academics.models import Upvote
        return Upvote.objects.filter(target_type='resource', target_id=str(self.id)).count()

    def get_bookmarks_count(self):
        from academics.models import Bookmark
        return Bookmark.objects.filter(target_type='resource', target_id=str(self.id)).count()
