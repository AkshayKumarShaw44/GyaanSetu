from django.db import models
from django.conf import settings

if getattr(settings, 'USE_MONGODB', False):
    from django_mongodb_backend.fields import ObjectIdAutoField
    AutoPkField = ObjectIdAutoField
else:
    AutoPkField = models.BigAutoField


class Subject(models.Model):
    """Academic course or subject under a university department."""
    id = AutoPkField(primary_key=True)
    name = models.CharField(max_length=200, db_index=True)
    subject_code = models.CharField(max_length=30, unique=True, db_index=True)
    department = models.CharField(max_length=150, db_index=True)
    semester = models.PositiveSmallIntegerField(default=1)
    description = models.TextField(blank=True)
    assigned_teachers = models.ManyToManyField(settings.AUTH_USER_MODEL, related_name='assigned_subjects', blank=True)
    is_archived = models.BooleanField(default=False, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Subject'
        verbose_name_plural = 'Subjects'
        ordering = ['department', 'semester', 'name']

    def __str__(self):
        return f"{self.subject_code} - {self.name} (Sem {self.semester})"

    def get_questions_count(self):
        return self.questions.count()

    def get_unanswered_count(self):
        answered_q_ids = Answer.objects.filter(question__subject=self).values_list('question_id', flat=True).distinct()
        return self.questions.exclude(id__in=list(answered_q_ids)).count()

    def get_resources_count(self):
        from resources.models import NoteResource
        return NoteResource.objects.filter(subject=self, verification_status='approved').count()


class Question(models.Model):
    """Academic question posted by students seeking guidance."""
    STATUS_CHOICES = (
        ('open', 'Open'),
        ('resolved', 'Resolved'),
        ('closed', 'Closed'),
    )

    id = AutoPkField(primary_key=True)
    title = models.CharField(max_length=255, db_index=True)
    description = models.TextField()
    code_snippet = models.TextField(blank=True)
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='questions')
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE, related_name='questions')
    tags = models.CharField(max_length=255, blank=True, help_text="Comma-separated tags e.g. recursion, trees, c++")
    attachment = models.ImageField(upload_to='questions/', blank=True, null=True)
    views = models.PositiveIntegerField(default=0)
    upvotes_count = models.IntegerField(default=0, db_index=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='open', db_index=True)
    is_pinned = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Question'
        verbose_name_plural = 'Questions'
        ordering = ['-is_pinned', '-created_at']

    def __str__(self):
        return f"{self.title} [{self.subject.subject_code}]"

    def get_tags_list(self):
        if not self.tags:
            return []
        return [t.strip() for t in self.tags.split(',') if t.strip()]

    def get_answers_count(self):
        return self.answers.count()

    def has_teacher_answer(self):
        return self.answers.filter(author__role='teacher').exists()

    def has_verified_answer(self):
        return self.answers.filter(is_faculty_verified=True).exists()

    def get_accepted_answer(self):
        return self.answers.filter(is_accepted=True).first()

    def get_upvotes_count(self):
        return Upvote.objects.filter(target_type='question', target_id=str(self.id)).count()


class Answer(models.Model):
    """Academic response submitted by teachers or peer students."""
    id = AutoPkField(primary_key=True)
    question = models.ForeignKey(Question, on_delete=models.CASCADE, related_name='answers')
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='answers')
    body = models.TextField()
    code_snippet = models.TextField(blank=True)
    attachment = models.FileField(upload_to='answers/', blank=True, null=True)

    # Faculty verification fields
    is_faculty_verified = models.BooleanField(default=False, db_index=True)
    verified_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='verified_answers')
    verification_note = models.TextField(blank=True)
    verified_at = models.DateTimeField(null=True, blank=True)

    is_accepted = models.BooleanField(default=False)
    upvotes_count = models.IntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Answer'
        verbose_name_plural = 'Answers'
        ordering = ['-is_accepted', '-is_faculty_verified', '-upvotes_count', '-created_at']

    def __str__(self):
        return f"Answer by {self.author.get_full_name()} on '{self.question.title[:30]}'"

    @property
    def is_teacher_answer(self):
        return getattr(self.author, 'role', '') == 'teacher'

    def get_upvotes_count(self):
        return Upvote.objects.filter(target_type='answer', target_id=str(self.id)).count()

    def get_comments_count(self):
        return self.comments.count()


class Comment(models.Model):
    """Discussion clarification or peer comment on an academic answer."""
    id = AutoPkField(primary_key=True)
    answer = models.ForeignKey(Answer, on_delete=models.CASCADE, related_name='comments')
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='comments')
    body = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Comment'
        verbose_name_plural = 'Comments'
        ordering = ['created_at']

    def __str__(self):
        return f"Comment by {self.author.username} on answer #{self.answer_id}"


class Upvote(models.Model):
    """Academic vote on useful questions, answers, or study resources."""
    TARGET_CHOICES = (
        ('question', 'Question'),
        ('answer', 'Answer'),
        ('resource', 'Resource'),
    )

    id = AutoPkField(primary_key=True)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='upvotes')
    target_type = models.CharField(max_length=20, choices=TARGET_CHOICES, db_index=True)
    target_id = models.CharField(max_length=100, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Upvote'
        verbose_name_plural = 'Upvotes'
        unique_together = ('user', 'target_type', 'target_id')

    def __str__(self):
        return f"{self.user.username} upvoted {self.target_type}:{self.target_id}"


class Bookmark(models.Model):
    """Saved questions or study materials for quick student reference."""
    TARGET_CHOICES = (
        ('question', 'Question'),
        ('resource', 'Resource'),
    )

    id = AutoPkField(primary_key=True)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='bookmarks')
    target_type = models.CharField(max_length=20, choices=TARGET_CHOICES, db_index=True)
    target_id = models.CharField(max_length=100, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Bookmark'
        verbose_name_plural = 'Bookmarks'
        unique_together = ('user', 'target_type', 'target_id')
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.user.username} bookmarked {self.target_type}:{self.target_id}"


class SubjectFollow(models.Model):
    """Students following specific subjects for updates and feeds."""
    id = AutoPkField(primary_key=True)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='followed_subjects')
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE, related_name='followers')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Subject Follow'
        verbose_name_plural = 'Subject Follows'
        unique_together = ('user', 'subject')

    def __str__(self):
        return f"{self.user.username} follows {self.subject.subject_code}"
