from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.http import JsonResponse
from django.db.models import Q
from accounts.decorators import role_required, admin_required
from .models import Announcement, Report, ActivityLog, PlatformSetting
from academics.models import Subject, Question, Answer
from resources.models import NoteResource
from accounts.models import User, StudentProfile, TeacherProfile
from notifications.models import Notification


def landing_page_view(request):
    """Public academic landing page introducing GyaanSetu."""
    if request.user.is_authenticated:
        return redirect('accounts:role_redirect')

    context = {
        'total_questions': Question.objects.count(),
        'total_answers': Answer.objects.count(),
        'verified_answers': Answer.objects.filter(is_faculty_verified=True).count(),
        'total_resources': NoteResource.objects.filter(verification_status='approved').count(),
        'subjects': Subject.objects.all()[:6],
        'recent_questions': Question.objects.select_related('author', 'subject').order_by('-created_at')[:5],
        'top_teachers': TeacherProfile.objects.select_related('user').order_by('-reputation_points')[:4],
        'top_students': StudentProfile.objects.select_related('user').order_by('-reputation_points')[:4],
    }
    return render(request, 'core/landing.html', context)


def global_search_view(request):
    """Global search across questions, answers, study notes, and academic subjects."""
    query = request.GET.get('q', '').strip()
    category = request.GET.get('category', 'all')
    subject_filter = request.GET.get('subject', '')

    questions = []
    answers = []
    resources = []
    subjects = []
    students = []

    if query:
        # Persist recent search history in session (last 6 searches)
        history = request.session.get('search_history', [])
        if query not in history:
            history.insert(0, query)
            request.session['search_history'] = history[:6]
            request.session.modified = True

        # Search questions
        q_filter = Q(title__icontains=query) | Q(description__icontains=query) | Q(tags__icontains=query)
        if subject_filter:
            q_filter &= Q(subject_id=subject_filter)
        questions = Question.objects.filter(q_filter).select_related('author', 'subject')[:20]

        # Search answers
        a_filter = Q(body__icontains=query) | Q(code_snippet__icontains=query)
        if subject_filter:
            a_filter &= Q(question__subject_id=subject_filter)
        answers = Answer.objects.filter(a_filter).select_related('author', 'question', 'question__subject')[:15]

        # Search study notes
        r_filter = Q(title__icontains=query) | Q(description__icontains=query) | Q(tags__icontains=query)
        if subject_filter:
            r_filter &= Q(subject_id=subject_filter)
        r_filter &= Q(verification_status='approved')
        resources = NoteResource.objects.filter(r_filter).select_related('uploaded_by', 'subject')[:20]

        # Search subjects
        subjects = Subject.objects.filter(
            Q(name__icontains=query) | Q(subject_code__icontains=query) | Q(department__icontains=query)
        )[:10]

        # Search student profiles (when authenticated)
        if request.user.is_authenticated:
            students = StudentProfile.objects.filter(
                Q(user__first_name__icontains=query) |
                Q(user__last_name__icontains=query) |
                Q(user__username__icontains=query) |
                Q(department__icontains=query)
            ).select_related('user')[:8]

    context = {
        'query': query,
        'category': category,
        'subject_filter': subject_filter,
        'questions': questions,
        'answers': answers,
        'resources': resources,
        'subjects': subjects,
        'students': students,
        'search_history': request.session.get('search_history', []),
        'all_subjects': Subject.objects.filter(is_archived=False).order_by('name'),
        'total_matches': len(questions) + len(answers) + len(resources) + len(subjects) + len(students),
    }
    return render(request, 'core/search.html', context)


def search_suggestions_ajax(request):
    """Live search suggestion JSON endpoint for the global topbar search."""
    q = request.GET.get('q', '').strip()
    suggestions = []
    if len(q) >= 2:
        for sub in Subject.objects.filter(Q(name__icontains=q) | Q(subject_code__icontains=q))[:3]:
            suggestions.append({'type': 'Subject', 'label': f"{sub.subject_code}: {sub.name}", 'url': f"/academics/subjects/{sub.id}/"})
        for ques in Question.objects.filter(title__icontains=q)[:4]:
            suggestions.append({'type': 'Question', 'label': ques.title[:65], 'url': f"/academics/questions/{ques.id}/"})
        for res in NoteResource.objects.filter(title__icontains=q, verification_status='approved')[:3]:
            suggestions.append({'type': 'Notes', 'label': res.title[:65], 'url': f"/resources/{res.id}/"})
    return JsonResponse({'suggestions': suggestions})


def set_ui_preferences_view(request):
    """Stores non-sensitive UI preferences (view density, preferred department) in cookies."""
    if request.method == 'POST':
        pref_dept = request.POST.get('preferred_dept', '')
        density = request.POST.get('density', 'comfortable')
        response = redirect(request.META.get('HTTP_REFERER', 'core:landing'))
        response.set_cookie('gyaansetu_pref_dept', pref_dept, max_age=60 * 60 * 24 * 30, samesite='Lax')
        response.set_cookie('gyaansetu_ui_density', density, max_age=60 * 60 * 24 * 30, samesite='Lax')
        response.set_cookie('gyaansetu_theme', 'light', max_age=60 * 60 * 24 * 30, samesite='Lax')
        messages.success(request, "Display preferences saved.")
        return response
    return redirect('core:landing')


def unauthorized_view(request):
    """Displayed when a user attempts to access a resource beyond their permitted role."""
    return render(request, 'core/unauthorized.html', status=403)


def custom_404_view(request, exception=None):
    """Custom academic 404 page."""
    return render(request, 'core/404.html', status=404)


def custom_500_view(request):
    """Custom academic 500 error page."""
    return render(request, 'core/500.html', status=500)


def submit_report_view(request):
    """Endpoint for students and teachers to flag inappropriate or incorrect content."""
    if not request.user.is_authenticated:
        messages.warning(request, "Please log in to report content.")
        return redirect('accounts:login')

    if request.method == 'POST':
        target_type = request.POST.get('target_type')
        target_id = request.POST.get('target_id')
        reason = request.POST.get('reason')
        description = request.POST.get('description', '')

        if target_type and target_id and reason:
            Report.objects.create(
                reported_by=request.user,
                target_type=target_type,
                target_id=target_id,
                reason=reason,
                description=description
            )
            ActivityLog.objects.create(
                user=request.user,
                action_type='Report Submitted',
                description=f"Reported {target_type} ID {target_id} for reason: {reason}"
            )
            messages.success(request, "Report submitted successfully. Our academic moderators will review it promptly.")

        return redirect(request.META.get('HTTP_REFERER', 'core:landing'))

    return redirect('core:landing')


# --- Administration Management Views ---

@admin_required
def admin_reports_list(request):
    """Admin moderation queue for reported questions, answers, and study notes."""
    status_filter = request.GET.get('status', 'pending')
    reports = Report.objects.select_related('reported_by', 'reviewed_by')
    if status_filter != 'all':
        reports = reports.filter(status=status_filter)

    context = {
        'reports': reports,
        'status_filter': status_filter,
        'pending_count': Report.objects.filter(status='pending').count(),
    }
    return render(request, 'core/admin_reports.html', context)


@admin_required
def admin_resolve_report(request, report_id):
    """Admin action to resolve or dismiss a moderation report."""
    report = get_object_or_404(Report, id=report_id)
    if request.method == 'POST':
        action = request.POST.get('action')  # dismiss or take_action
        note = request.POST.get('action_note', '')

        if action == 'dismiss':
            report.status = 'dismissed'
        elif action == 'take_action':
            report.status = 'action_taken'
            # Moderate target content
            if report.target_type == 'question':
                Question.objects.filter(id=report.target_id).update(status='closed')
            elif report.target_type == 'answer':
                Answer.objects.filter(id=report.target_id).delete()
            elif report.target_type == 'resource':
                NoteResource.objects.filter(id=report.target_id).update(verification_status='rejected')

        report.action_note = note
        report.reviewed_by = request.user
        report.save()

        ActivityLog.objects.create(
            user=request.user,
            action_type='Moderation Action',
            description=f"Report #{report.id} resolved with status {report.status}: {note}"
        )
        messages.success(request, f"Report #{report.id} marked as {report.get_status_display()}.")

    return redirect('core:admin_reports')


@admin_required
def admin_announcements_list(request):
    """Admin listing and management of university announcements."""
    announcements = Announcement.objects.select_related('author').all()
    return render(request, 'core/admin_announcements.html', {'announcements': announcements})


@admin_required
def admin_create_announcement(request):
    """Admin form to broadcast a new university announcement."""
    if request.method == 'POST':
        title = request.POST.get('title')
        content = request.POST.get('content')
        department = request.POST.get('department', 'All Departments')
        is_pinned = request.POST.get('is_pinned') == 'on'

        if title and content:
            ann = Announcement.objects.create(
                title=title,
                content=content,
                department=department,
                author=request.user,
                is_pinned=is_pinned
            )
            # Notify active students & faculty about announcement
            recipients = User.objects.filter(is_active=True).exclude(id=request.user.id)
            for recipient in recipients[:100]:
                Notification.send_notification(
                    recipient=recipient,
                    sender=request.user,
                    notification_type='announcement',
                    title=f"Announcement: {ann.title[:60]}",
                    message=ann.content[:140],
                    link="/academics/questions/"
                )
            messages.success(request, "Announcement published and users notified.")
            return redirect('core:admin_announcements')
        else:
            messages.error(request, "Title and Content are required.")

    return render(request, 'core/admin_create_announcement.html')


@admin_required
def admin_delete_announcement(request, announcement_id):
    """Admin endpoint to remove an announcement."""
    announcement = get_object_or_404(Announcement, id=announcement_id)
    if request.method == 'POST':
        announcement.delete()
        messages.success(request, "Announcement removed.")
    return redirect('core:admin_announcements')


@admin_required
def admin_platform_settings(request):
    """Admin configuration portal for platform parameters."""
    setting = PlatformSetting.get_settings()
    if request.method == 'POST':
        setting.university_name = request.POST.get('university_name', setting.university_name)
        setting.tagline = request.POST.get('tagline', setting.tagline)
        setting.academic_session = request.POST.get('academic_session', setting.academic_session)
        setting.departments_list = request.POST.get('departments_list', setting.departments_list)
        setting.semesters_info = request.POST.get('semesters_info', setting.semesters_info)
        setting.contact_email = request.POST.get('contact_email', setting.contact_email)
        setting.max_upload_size_mb = int(request.POST.get('max_upload_size_mb', setting.max_upload_size_mb))
        setting.enable_peer_answers = request.POST.get('enable_peer_answers') == 'on'
        setting.enable_student_uploads = request.POST.get('enable_student_uploads') == 'on'
        if request.FILES.get('logo'):
            setting.logo = request.FILES['logo']
        setting.save()

        ActivityLog.objects.create(
            user=request.user,
            action_type='Platform Settings Updated',
            description="University configuration parameters updated by admin."
        )
        messages.success(request, "Platform settings saved successfully.")
        return redirect('core:admin_settings')

    return render(request, 'core/admin_settings.html', {'settings': setting})


@admin_required
def admin_audit_logs(request):
    """Audit log inspection page for administrative accountability."""
    logs = ActivityLog.objects.select_related('user').all()[:100]
    return render(request, 'core/admin_audit_logs.html', {'logs': logs})
