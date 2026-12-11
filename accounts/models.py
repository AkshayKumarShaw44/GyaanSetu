from django.db import models
from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.conf import settings

if getattr(settings, 'USE_MONGODB', False):
    from django_mongodb_backend.fields import ObjectIdAutoField
    AutoPkField = ObjectIdAutoField
else:
    AutoPkField = models.BigAutoField


class UserManager(BaseUserManager):
    """Custom manager for GyaanSetu user accounts."""

    def create_user(self, username, email, password=None, role='student', **extra_fields):
        if not username:
            raise ValueError('The Username field must be set')
        if not email:
            raise ValueError('The Email field must be set')

        email = self.normalize_email(email)
        user = self.model(username=username, email=email, role=role, **extra_fields)
        if password:
            user.set_password(password)
        else:
            user.set_unusable_password()
        user.save(using=self._db)
        return user

    def create_superuser(self, username, email, password=None, **extra_fields):
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)
        extra_fields.setdefault('role', 'admin')

        if extra_fields.get('is_staff') is not True:
            raise ValueError('Superuser must have is_staff=True.')
        if extra_fields.get('is_superuser') is not True:
            raise ValueError('Superuser must have is_superuser=True.')

        return self.create_user(username, email, password, **extra_fields)


class User(AbstractBaseUser):
    """
    Core User model for GyaanSetu with three strict academic roles:
    1. admin: Complete platform governance
    2. teacher: Academic authority and verification
    3. student: Knowledge seeker and peer contributor
    """
    ROLE_CHOICES = (
        ('admin', 'Administrator'),
        ('teacher', 'Faculty / Teacher'),
        ('student', 'Student'),
    )

    id = AutoPkField(primary_key=True)
    username = models.CharField(max_length=150, unique=True, db_index=True)
    email = models.EmailField(unique=True, db_index=True)
    first_name = models.CharField(max_length=100, blank=True)
    last_name = models.CharField(max_length=100, blank=True)
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='student', db_index=True)

    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    is_superuser = models.BooleanField(default=False)
    date_joined = models.DateTimeField(auto_now_add=True)
    last_login = models.DateTimeField(null=True, blank=True)

    objects = UserManager()

    USERNAME_FIELD = 'username'
    REQUIRED_FIELDS = ['email']

    class Meta:
        verbose_name = 'User'
        verbose_name_plural = 'Users'
        ordering = ['-date_joined']

    def __str__(self):
        full_name = self.get_full_name()
        return f"{full_name} ({self.username}) [{self.get_role_display()}]" if full_name else f"{self.username} [{self.get_role_display()}]"

    def get_full_name(self):
        full = f"{self.first_name} {self.last_name}".strip()
        return full if full else self.username

    def get_short_name(self):
        return self.first_name if self.first_name else self.username

    @property
    def is_student(self):
        return self.role == 'student'

    @property
    def is_teacher(self):
        return self.role == 'teacher'

    @property
    def is_admin_user(self):
        return self.role == 'admin' or self.is_superuser

    def has_perm(self, perm, obj=None):
        return self.is_superuser or (self.role == 'admin')

    def has_module_perms(self, app_label):
        return self.is_superuser or (self.role == 'admin')

    def get_avatar_url(self):
        if self.is_student and hasattr(self, 'student_profile') and self.student_profile.profile_image:
            return self.student_profile.profile_image.url
        elif self.is_teacher and hasattr(self, 'teacher_profile') and self.teacher_profile.profile_image:
            return self.teacher_profile.profile_image.url
        return None

    def get_reputation(self):
        if self.is_student and hasattr(self, 'student_profile'):
            return self.student_profile.reputation_points
        elif self.is_teacher and hasattr(self, 'teacher_profile'):
            return self.teacher_profile.reputation_points
        return 0


class StudentProfile(models.Model):
    """Academic profile for enrolled students."""
    id = AutoPkField(primary_key=True)
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='student_profile')
    enrollment_number = models.CharField(max_length=50, unique=True, db_index=True)
    department = models.CharField(max_length=150, db_index=True)
    semester = models.PositiveSmallIntegerField(default=1)
    academic_year = models.CharField(max_length=50, default='2024-2028')
    profile_image = models.ImageField(upload_to='profiles/students/', blank=True, null=True)
    bio = models.TextField(blank=True, max_length=500)
    phone_number = models.CharField(max_length=20, blank=True)
    reputation_points = models.IntegerField(default=10)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Student Profile'
        verbose_name_plural = 'Student Profiles'

    def __str__(self):
        return f"{self.user.get_full_name()} - {self.enrollment_number} ({self.department})"


class TeacherProfile(models.Model):
    """Academic profile for faculty and professors."""
    id = AutoPkField(primary_key=True)
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='teacher_profile')
    faculty_id = models.CharField(max_length=50, unique=True, db_index=True)
    department = models.CharField(max_length=150, db_index=True)
    designation = models.CharField(
        max_length=100,
        default='Assistant Professor',
        choices=(
            ('Professor', 'Professor'),
            ('Associate Professor', 'Associate Professor'),
            ('Assistant Professor', 'Assistant Professor'),
            ('Head of Department', 'Head of Department'),
            ('Lecturer', 'Lecturer'),
        )
    )
    profile_image = models.ImageField(upload_to='profiles/teachers/', blank=True, null=True)
    office_room = models.CharField(max_length=100, blank=True)
    bio = models.TextField(blank=True, max_length=1000)
    reputation_points = models.IntegerField(default=50)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Teacher Profile'
        verbose_name_plural = 'Teacher Profiles'

    def __str__(self):
        return f"{self.designation} {self.user.get_full_name()} ({self.faculty_id})"


class Achievement(models.Model):
    """Academic recognition badges awarded for platform engagement."""
    id = AutoPkField(primary_key=True)
    code = models.CharField(max_length=50, unique=True)
    title = models.CharField(max_length=150)
    description = models.TextField()
    icon = models.CharField(max_length=50, default='award')  # Lucide icon name
    badge_color = models.CharField(max_length=30, default='amber')  # amber, teal, navy, emerald
    points_required = models.IntegerField(default=0)

    class Meta:
        verbose_name = 'Achievement'
        verbose_name_plural = 'Achievements'

    def __str__(self):
        return self.title


class UserAchievement(models.Model):
    """Links user accounts with earned achievements."""
    id = AutoPkField(primary_key=True)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='achievements')
    achievement = models.ForeignKey(Achievement, on_delete=models.CASCADE)
    earned_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('user', 'achievement')
        ordering = ['-earned_at']

    def __str__(self):
        return f"{self.user.username} earned {self.achievement.title}"
