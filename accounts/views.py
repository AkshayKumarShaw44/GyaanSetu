from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.db.models import Q
from .models import User, StudentProfile, TeacherProfile, Achievement, UserAchievement
from .forms import (
    LoginForm, StudentRegistrationForm, TeacherRegistrationForm,
    StudentProfileEditForm, TeacherProfileEditForm,
    AdminStudentEditForm, AdminTeacherEditForm,
    PasswordResetRequestForm, SetNewPasswordForm,
)
from django.contrib.auth.tokens import default_token_generator
from django.utils.http import urlsafe_base64_encode, urlsafe_base64_decode
from django.utils.encoding import force_bytes, force_str
from django.core.mail import send_mail
from django.conf import settings
from .backends import EmailOrUsernameModelBackend
from .middleware import login_user, logout_user
from .decorators import role_required, admin_required, teacher_required, student_required, anonymous_required
from academics.models import Subject, Question, Answer, Bookmark, SubjectFollow, Upvote
from resources.models import NoteResource
from core.models import ActivityLog, Report, Announcement


@anonymous_required
def login_view(request):
    """Premium academic login supporting Student ID, Faculty ID, or University Email."""
    if request.method == 'POST':
        form = LoginForm(request.POST)
        if form.is_valid():
            login_id = form.cleaned_data['login_id'].strip()
            password = form.cleaned_data['password']
            remember_me = form.cleaned_data.get('remember_me')

            backend = EmailOrUsernameModelBackend()
            user = backend.authenticate(request, username=login_id, password=password)

            # Also check matching by enrollment number or faculty ID
            if not user:
                student = StudentProfile.objects.filter(enrollment_number__iexact=login_id).first()
                if student and student.user.check_password(password) and student.user.is_active:
                    user = student.user

            if not user:
                teacher = TeacherProfile.objects.filter(faculty_id__iexact=login_id).first()
                if teacher and teacher.user.check_password(password) and teacher.user.is_active:
                    user = teacher.user

            if user:
                if not user.is_active:
                    messages.error(request, "Your academic account has been suspended or deactivated. Contact the university administrator.")
                    return render(request, 'accounts/login.html', {'form': form})

                login_user(request, user)

                # Set session expiry according to remember_me
                if not remember_me:
                    request.session.set_expiry(0)  # Browser close

                ActivityLog.objects.create(
                    user=user,
                    action_type='User Login',
                    description=f"{user.get_role_display()} logged in successfully from session."
                )

                messages.success(request, f"Welcome back, {user.get_full_name()}!")

                next_url = request.GET.get('next')
                if next_url and next_url.startswith('/'):
                    return redirect(next_url)
                return redirect(_get_dashboard_route_for_user(user))
            else:
                messages.error(request, "Invalid university credentials. Please verify your ID/email and password.")
    else:
        form = LoginForm()

    return render(request, 'accounts/login.html', {'form': form})


def logout_view(request):
    """Logs out active user and flushes session."""
    if request.user.is_authenticated:
        ActivityLog.objects.create(
            user=request.user,
            action_type='User Logout',
            description=f"User {request.user.username} logged out."
        )
        logout_user(request)
        messages.info(request, "You have been logged out securely.")
    return redirect('core:landing')


def _get_dashboard_route_for_user(user):
    if user.is_admin_user:
        return 'accounts:admin_dashboard'
    if user.is_teacher:
        return 'accounts:teacher_dashboard'
    if user.is_student:
        return 'accounts:student_dashboard'
    return 'core:landing'


def role_redirect_view(request):
    """Intelligently routes authenticated users to their designated role dashboard."""
    if not request.user.is_authenticated:
        return redirect('accounts:login')
    return redirect(_get_dashboard_route_for_user(request.user))


# --- STUDENT DASHBOARD ---

@student_required
def student_dashboard_view(request):
    """Personalized dashboard for enrolled students."""
    user = request.user
    profile = getattr(user, 'student_profile', None)

    # Followed subjects
    followed_subjects = Subject.objects.filter(followers__user=user)
    if not followed_subjects.exists():
        # Default to subjects in student's department or semester
        if profile:
            followed_subjects = Subject.objects.filter(
                Q(department=profile.department) | Q(semester=profile.semester)
            )[:4]
        else:
            followed_subjects = Subject.objects.all()[:4]

    # Recently asked questions by this student
    my_recent_questions = Question.objects.filter(author=user).select_related('subject')[:5]

    # Questions awaiting answers in followed subjects
    answered_q_ids = Answer.objects.values_list('question_id', flat=True).distinct()
    unanswered_in_subjects = Question.objects.filter(
        subject__in=followed_subjects
    ).exclude(id__in=list(answered_q_ids)).select_related('subject', 'author')[:5]

    # Questions answered by teachers in followed subjects
    teacher_answered_q_ids = Answer.objects.filter(author__role='teacher').values_list('question_id', flat=True).distinct()
    teacher_answered_questions = Question.objects.filter(
        id__in=list(teacher_answered_q_ids)
    ).select_related('subject', 'author')[:5]

    # Saved bookmarks
    bookmarked_q_ids = Bookmark.objects.filter(user=user, target_type='question').values_list('target_id', flat=True)
    saved_questions = Question.objects.filter(id__in=list(bookmarked_q_ids)).select_related('subject', 'author')[:4]

    # Recent study materials
    recent_materials = NoteResource.objects.filter(
        verification_status='approved',
        subject__in=followed_subjects
    ).select_related('subject', 'uploaded_by')[:4]

    # Personal statistics
    stats = {
        'questions_asked': Question.objects.filter(author=user).count(),
        'answers_contributed': Answer.objects.filter(author=user).count(),
        'solutions_accepted': Answer.objects.filter(author=user, is_accepted=True).count(),
        'notes_uploaded': NoteResource.objects.filter(uploaded_by=user).count(),
        'reputation': profile.reputation_points if profile else 0,
    }

    # Achievements
    user_achievements = UserAchievement.objects.filter(user=user).select_related('achievement')

    context = {
        'profile': profile,
        'followed_subjects': followed_subjects,
        'my_recent_questions': my_recent_questions,
        'unanswered_questions': unanswered_in_subjects,
        'teacher_answered_questions': teacher_answered_questions,
        'saved_questions': saved_questions,
        'recent_materials': recent_materials,
        'stats': stats,
        'user_achievements': user_achievements,
    }
    return render(request, 'accounts/student_dashboard.html', context)


# --- TEACHER DASHBOARD ---

@teacher_required
def teacher_dashboard_view(request):
    """Academic command center for faculty and professors."""
    user = request.user
    profile = getattr(user, 'teacher_profile', None)

    # Assigned subjects
    assigned_subjects = user.assigned_subjects.all()
    if not assigned_subjects.exists() and profile:
        # Fallback to department subjects
        assigned_subjects = Subject.objects.filter(department=profile.department)

    # Questions in assigned subjects
    all_subject_questions = Question.objects.filter(subject__in=assigned_subjects)
    total_questions = all_subject_questions.count()

    # Unanswered questions queue across assigned subjects
    answered_q_ids = Answer.objects.values_list('question_id', flat=True).distinct()
    unanswered_questions = all_subject_questions.exclude(
        id__in=list(answered_q_ids)
    ).select_related('subject', 'author').order_by('-created_at')[:8]

    # Questions answered by this teacher
    my_answers = Answer.objects.filter(author=user).select_related('question', 'question__subject')
    questions_answered_count = my_answers.count()

    # Verified answers by this teacher
    verified_answers = Answer.objects.filter(verified_by=user).select_related('question', 'author')
    verified_count = verified_answers.count()

    # Study materials uploaded by this teacher
    my_materials = NoteResource.objects.filter(uploaded_by=user)

    # Pending study materials in assigned subjects awaiting verification
    pending_materials = NoteResource.objects.filter(
        subject__in=assigned_subjects,
        verification_status='pending'
    ).select_related('subject', 'uploaded_by')[:6]

    # Recent student activity
    recent_student_questions = all_subject_questions.select_related('subject', 'author').order_by('-created_at')[:6]

    context = {
        'profile': profile,
        'assigned_subjects': assigned_subjects,
        'total_questions_count': total_questions,
        'unanswered_count': unanswered_questions.count(),
        'unanswered_questions': unanswered_questions,
        'questions_answered_count': questions_answered_count,
        'verified_count': verified_count,
        'my_materials_count': my_materials.count(),
        'pending_materials_count': pending_materials.count(),
        'pending_materials': pending_materials,
        'recent_student_questions': recent_student_questions,
    }
    return render(request, 'accounts/teacher_dashboard.html', context)


# --- ADMIN DASHBOARD ---

@admin_required
def admin_dashboard_view(request):
    """University administration oversight dashboard."""
    # Real metrics calculated from live database
    total_students = User.objects.filter(role='student').count()
    total_teachers = User.objects.filter(role='teacher').count()
    total_subjects = Subject.objects.count()
    total_questions = Question.objects.count()
    total_answers = Answer.objects.count()
    total_notes = NoteResource.objects.count()
    pending_materials_count = NoteResource.objects.filter(verification_status='pending').count()
    pending_reports_count = Report.objects.filter(status='pending').count()

    # Resolution rate
    resolved_questions = Question.objects.filter(status='resolved').count()
    resolution_rate = round((resolved_questions / total_questions * 100), 1) if total_questions > 0 else 0

    # Recently registered users
    recent_students = StudentProfile.objects.select_related('user').order_by('-created_at')[:5]
    recent_teachers = TeacherProfile.objects.select_related('user').order_by('-created_at')[:5]

    # Most active subjects via ORM annotate(Count)
    from academics.analytics import get_subject_statistics_orm, get_monthly_activity_series
    active_subjects = get_subject_statistics_orm()[:6]
    activity_series = get_monthly_activity_series(months=6)

    # Recent activity logs
    recent_logs = ActivityLog.objects.select_related('user').order_by('-created_at')[:8]

    import json as _json
    context = {
        'total_students': total_students,
        'total_teachers': total_teachers,
        'total_subjects': total_subjects,
        'total_questions': total_questions,
        'total_answers': total_answers,
        'total_notes': total_notes,
        'pending_materials_count': pending_materials_count,
        'pending_reports_count': pending_reports_count,
        'resolved_questions': resolved_questions,
        'resolution_rate': resolution_rate,
        'recent_students': recent_students,
        'recent_teachers': recent_teachers,
        'active_subjects': active_subjects,
        'recent_logs': recent_logs,
        'activity_series_json': _json.dumps(activity_series),
    }
    return render(request, 'accounts/admin_dashboard.html', context)


# --- ADMIN USER MANAGEMENT ---

@admin_required
def admin_students_list(request):
    """Admin directory of all registered students with filters and search."""
    dept_filter = request.GET.get('dept', '')
    query = request.GET.get('q', '').strip()

    students = StudentProfile.objects.select_related('user').order_by('-created_at')
    if dept_filter:
        students = students.filter(department=dept_filter)
    if query:
        students = students.filter(
            Q(user__username__icontains=query) |
            Q(user__first_name__icontains=query) |
            Q(user__last_name__icontains=query) |
            Q(enrollment_number__icontains=query) |
            Q(user__email__icontains=query)
        )

    context = {
        'students': students,
        'dept_filter': dept_filter,
        'query': query,
        'total_count': students.count(),
    }
    return render(request, 'accounts/admin_students.html', context)


@admin_required
def admin_register_student(request):
    """Admin registration form to enroll a new student account."""
    if request.method == 'POST':
        form = StudentRegistrationForm(request.POST, request.FILES)
        if form.is_valid():
            student_user = form.save()
            ActivityLog.objects.create(
                user=request.user,
                action_type='Student Registered',
                description=f"Admin registered student {student_user.get_full_name()} ({student_user.student_profile.enrollment_number})"
            )
            messages.success(request, f"Student account for {student_user.get_full_name()} registered successfully!")
            return redirect('accounts:admin_students_list')
    else:
        form = StudentRegistrationForm()

    return render(request, 'accounts/admin_register_student.html', {'form': form})


@admin_required
def admin_teachers_list(request):
    """Admin directory of all faculty members with department filters."""
    dept_filter = request.GET.get('dept', '')
    query = request.GET.get('q', '').strip()

    teachers = TeacherProfile.objects.select_related('user').order_by('-created_at')
    if dept_filter:
        teachers = teachers.filter(department=dept_filter)
    if query:
        teachers = teachers.filter(
            Q(user__username__icontains=query) |
            Q(user__first_name__icontains=query) |
            Q(user__last_name__icontains=query) |
            Q(faculty_id__icontains=query) |
            Q(user__email__icontains=query)
        )

    context = {
        'teachers': teachers,
        'dept_filter': dept_filter,
        'query': query,
        'total_count': teachers.count(),
    }
    return render(request, 'accounts/admin_teachers.html', context)


@admin_required
def admin_register_teacher(request):
    """Admin registration form to provision a faculty account."""
    if request.method == 'POST':
        form = TeacherRegistrationForm(request.POST, request.FILES)
        if form.is_valid():
            teacher_user = form.save()
            ActivityLog.objects.create(
                user=request.user,
                action_type='Faculty Registered',
                description=f"Admin provisioned faculty account for {teacher_user.get_full_name()} ({teacher_user.teacher_profile.faculty_id})"
            )
            messages.success(request, f"Faculty account for {teacher_user.get_full_name()} created successfully!")
            return redirect('accounts:admin_teachers_list')
    else:
        form = TeacherRegistrationForm()

    return render(request, 'accounts/admin_register_teacher.html', {'form': form})


@admin_required
def admin_toggle_user_status(request, student_id):
    """Admin action to activate or deactivate an account."""
    target_user = get_object_or_404(User, id=student_id)
    if request.method == 'POST':
        target_user.is_active = not target_user.is_active
        target_user.save()
        status_text = "activated" if target_user.is_active else "deactivated"
        ActivityLog.objects.create(
            user=request.user,
            action_type='Account Status Toggled',
            description=f"Account {target_user.username} was {status_text} by admin."
        )
        messages.success(request, f"Account for {target_user.get_full_name()} has been {status_text}.")
    return redirect(request.META.get('HTTP_REFERER', 'accounts:admin_dashboard'))


@admin_required
def admin_reset_password(request, student_id):
    """Admin action to securely reset a student/faculty password."""
    target_user = get_object_or_404(User, id=student_id)
    if request.method == 'POST':
        new_pass = request.POST.get('new_password')
        if new_pass and len(new_pass) >= 8:
            target_user.set_password(new_pass)
            target_user.save()
            ActivityLog.objects.create(
                user=request.user,
                action_type='Password Reset',
                description=f"Admin reset credentials for account {target_user.username}."
            )
            messages.success(request, f"Password for {target_user.get_full_name()} updated successfully.")
        else:
            messages.error(request, "Password must be at least 8 characters.")
    return redirect(request.META.get('HTTP_REFERER', 'accounts:admin_dashboard'))


# --- PROFILE VIEWS ---

def profile_view(request):
    """Self-profile page for currently authenticated user."""
    if not request.user.is_authenticated:
        return redirect('accounts:login')

    user = request.user
    if user.is_student:
        return public_student_profile(request, username=user.username)
    elif user.is_teacher:
        return public_teacher_profile(request, username=user.username)
    else:
        return redirect('accounts:admin_dashboard')


def edit_profile_view(request):
    """Permitted self-editing of profile details."""
    if not request.user.is_authenticated:
        return redirect('accounts:login')

    user = request.user
    if user.is_student and hasattr(user, 'student_profile'):
        profile = user.student_profile
        if request.method == 'POST':
            form = StudentProfileEditForm(request.POST, request.FILES, instance=profile, user=user)
            if form.is_valid():
                form.save()
                messages.success(request, "Your student profile has been updated.")
                return redirect('accounts:profile')
        else:
            form = StudentProfileEditForm(instance=profile, user=user)
        return render(request, 'accounts/edit_student_profile.html', {'form': form, 'profile': profile})

    elif user.is_teacher and hasattr(user, 'teacher_profile'):
        profile = user.teacher_profile
        if request.method == 'POST':
            form = TeacherProfileEditForm(request.POST, request.FILES, instance=profile, user=user)
            if form.is_valid():
                form.save()
                messages.success(request, "Your faculty profile has been updated.")
                return redirect('accounts:profile')
        else:
            form = TeacherProfileEditForm(instance=profile, user=user)
        return render(request, 'accounts/edit_teacher_profile.html', {'form': form, 'profile': profile})

    return redirect('accounts:profile')


def public_teacher_profile(request, username):
    """Public academic profile page for faculty members."""
    teacher_user = get_object_or_404(User, username=username, role='teacher')
    profile = getattr(teacher_user, 'teacher_profile', None)

    assigned_subjects = teacher_user.assigned_subjects.all()
    verified_answers = Answer.objects.filter(author=teacher_user, is_faculty_verified=True).select_related('question')[:10]
    uploaded_notes = NoteResource.objects.filter(uploaded_by=teacher_user, verification_status='approved')[:10]

    context = {
        'profile_user': teacher_user,
        'profile': profile,
        'assigned_subjects': assigned_subjects,
        'verified_answers': verified_answers,
        'uploaded_notes': uploaded_notes,
        'total_answers': Answer.objects.filter(author=teacher_user).count(),
        'total_verified': verified_answers.count(),
        'total_materials': uploaded_notes.count(),
    }
    return render(request, 'accounts/teacher_profile.html', context)


def public_student_profile(request, username):
    """Public academic contribution profile page for students."""
    student_user = get_object_or_404(User, username=username, role='student')
    profile = getattr(student_user, 'student_profile', None)

    questions_asked = Question.objects.filter(author=student_user).select_related('subject')[:8]
    answers_contributed = Answer.objects.filter(author=student_user).select_related('question')[:8]
    notes_uploaded = NoteResource.objects.filter(uploaded_by=student_user, verification_status='approved')[:6]
    achievements = UserAchievement.objects.filter(user=student_user).select_related('achievement')

    context = {
        'profile_user': student_user,
        'profile': profile,
        'questions_asked': questions_asked,
        'answers_contributed': answers_contributed,
        'notes_uploaded': notes_uploaded,
        'achievements': achievements,
        'total_questions': Question.objects.filter(author=student_user).count(),
        'total_answers': Answer.objects.filter(author=student_user).count(),
        'total_notes': notes_uploaded.count(),
        'accepted_answers': Answer.objects.filter(author=student_user, is_accepted=True).count(),
    }
    return render(request, 'accounts/student_profile.html', context)


@admin_required
def admin_edit_student(request, student_id):
    """Admin view to edit student profile, academic metadata, and account status."""
    student_user = get_object_or_404(User, id=student_id, role='student')
    profile = getattr(student_user, 'student_profile', None)
    if not profile:
        profile = StudentProfile.objects.create(
            user=student_user,
            enrollment_number=f"TEMP-{str(student_user.id)[-6:]}",
            department="Computer Science & Engineering"
        )

    if request.method == 'POST':
        form = AdminStudentEditForm(request.POST, instance=profile, student_user=student_user)
        if form.is_valid():
            form.save()
            ActivityLog.objects.create(
                user=request.user,
                action_type='Student Updated',
                description=f"Admin updated profile for student {student_user.username} ({profile.enrollment_number})"
            )
            messages.success(request, f"Student profile for {student_user.get_full_name()} updated.")
            return redirect('accounts:admin_students_list')
    else:
        form = AdminStudentEditForm(instance=profile, student_user=student_user)

    return render(request, 'accounts/admin_edit_student.html', {
        'form': form,
        'student_user': student_user,
        'profile': profile,
    })


@admin_required
def admin_edit_teacher(request, teacher_id):
    """Admin view to edit teacher profile, permissions, and assigned subjects."""
    teacher_user = get_object_or_404(User, id=teacher_id, role='teacher')
    profile = getattr(teacher_user, 'teacher_profile', None)
    if not profile:
        profile = TeacherProfile.objects.create(
            user=teacher_user,
            faculty_id=f"FAC-{str(teacher_user.id)[-6:]}",
            department="Computer Science & Engineering"
        )

    if request.method == 'POST':
        form = AdminTeacherEditForm(request.POST, instance=profile, teacher_user=teacher_user)
        if form.is_valid():
            form.save()
            ActivityLog.objects.create(
                user=request.user,
                action_type='Faculty Updated',
                description=f"Admin updated profile and subject permissions for faculty {teacher_user.username}"
            )
            messages.success(request, f"Faculty profile for {teacher_user.get_full_name()} updated.")
            return redirect('accounts:admin_teachers_list')
    else:
        form = AdminTeacherEditForm(instance=profile, teacher_user=teacher_user)

    return render(request, 'accounts/admin_edit_teacher.html', {
        'form': form,
        'teacher_user': teacher_user,
        'profile': profile,
    })


def my_contributions_view(request):
    """Comprehensive personal contributions history for authenticated users."""
    if not request.user.is_authenticated:
        return redirect('accounts:login')

    user = request.user
    questions = Question.objects.filter(author=user).select_related('subject').order_by('-created_at')
    answers = Answer.objects.filter(author=user).select_related('question', 'question__subject').order_by('-created_at')
    resources = NoteResource.objects.filter(uploaded_by=user).select_related('subject').order_by('-created_at')
    achievements = UserAchievement.objects.filter(user=user).select_related('achievement')

    context = {
        'questions': questions,
        'answers': answers,
        'resources': resources,
        'achievements': achievements,
        'reputation': user.get_reputation(),
    }
    return render(request, 'accounts/my_contributions.html', context)


@anonymous_required
def password_reset_request_view(request):
    """Academic password reset request page."""
    reset_link_preview = None
    if request.method == 'POST':
        form = PasswordResetRequestForm(request.POST)
        if form.is_valid():
            identifier = form.cleaned_data['email_or_username'].strip()
            user = User.objects.filter(
                Q(email__iexact=identifier) | Q(username__iexact=identifier),
                is_active=True
            ).first()
            if user:
                token = default_token_generator.make_token(user)
                uidb64 = urlsafe_base64_encode(force_bytes(str(user.pk)))
                reset_path = f"/auth/password-reset/confirm/{uidb64}/{token}/"
                reset_link_preview = reset_path if settings.DEBUG else None
                try:
                    send_mail(
                        subject="GyaanSetu Password Reset Request",
                        message=f"Hello {user.get_full_name()},\n\nReset your GyaanSetu password using this link:\n{request.build_absolute_uri(reset_path)}",
                        from_email="noreply@gyaansetu.ac.in",
                        recipient_list=[user.email],
                        fail_silently=True,
                    )
                except Exception:
                    pass
            messages.success(
                request,
                "If an active university account matches that ID or email, password reset instructions have been issued."
            )
    else:
        form = PasswordResetRequestForm()

    return render(request, 'accounts/password_reset.html', {
        'form': form,
        'reset_link_preview': reset_link_preview,
    })


@anonymous_required
def password_reset_confirm_view(request, uidb64, token):
    """Validates reset token and sets new password."""
    try:
        uid = force_str(urlsafe_base64_decode(uidb64))
        user = User.objects.filter(pk=uid, is_active=True).first()
    except Exception:
        user = None

    if not user or not default_token_generator.check_token(user, token):
        messages.error(request, "This password reset link is invalid or has expired.")
        return redirect('accounts:password_reset')

    if request.method == 'POST':
        form = SetNewPasswordForm(request.POST)
        if form.is_valid():
            user.set_password(form.cleaned_data['new_password'])
            user.save()
            ActivityLog.objects.create(
                user=user,
                action_type='Password Reset Completed',
                description=f"User {user.username} completed self-service password reset."
            )
            messages.success(request, "Your password has been updated. You may now log in.")
            return redirect('accounts:login')
    else:
        form = SetNewPasswordForm()

    return render(request, 'accounts/password_reset_confirm.html', {'form': form})

