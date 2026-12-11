from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.http import FileResponse, Http404
from django.db.models import Q
from django.utils import timezone
import os

from .models import NoteResource
from .forms import NoteResourceUploadForm
from academics.models import Subject, Upvote, Bookmark
from accounts.decorators import role_required, admin_required, faculty_or_admin_required
from notifications.models import Notification
from core.models import ActivityLog


def resource_list_view(request):
    """Academic library browser with department, semester, and type filters."""
    subject_id = request.GET.get('subject', '')
    sem_filter = request.GET.get('sem', '')
    type_filter = request.GET.get('type', '')
    verified_only = request.GET.get('verified') == '1'
    query = request.GET.get('q', '').strip()

    resources = NoteResource.objects.filter(verification_status='approved').select_related('uploaded_by', 'subject')

    if subject_id:
        resources = resources.filter(subject_id=subject_id)
    if sem_filter:
        resources = resources.filter(semester=sem_filter)
    if type_filter:
        resources = resources.filter(resource_type=type_filter)
    if verified_only:
        resources = resources.filter(is_official=True)
    if query:
        resources = resources.filter(
            Q(title__icontains=query) | Q(description__icontains=query) | Q(unit__icontains=query)
        )

    subjects = Subject.objects.all().order_by('name')

    context = {
        'resources': resources[:30],
        'subjects': subjects,
        'current_subject': subject_id,
        'current_sem': sem_filter,
        'current_type': type_filter,
        'verified_only': verified_only,
        'query': query,
        'total_count': resources.count(),
    }
    return render(request, 'resources/resource_list.html', context)


def resource_detail_view(request, resource_id):
    """Detailed view of an academic document with metadata and actions."""
    resource = get_object_or_404(
        NoteResource.objects.select_related('uploaded_by', 'subject', 'verified_by'),
        id=resource_id
    )

    # Access control: Unapproved materials can only be viewed by uploader, faculty, or admin
    if resource.verification_status != 'approved':
        if not request.user.is_authenticated or (
            request.user != resource.uploaded_by and not request.user.is_teacher and not request.user.is_admin_user
        ):
            messages.error(request, "This academic document is pending faculty approval.")
            return redirect('resources:resource_list')

    # Check bookmark status
    is_bookmarked = False
    has_upvoted = False
    if request.user.is_authenticated:
        is_bookmarked = Bookmark.objects.filter(
            user=request.user, target_type='resource', target_id=str(resource.id)
        ).exists()
        has_upvoted = Upvote.objects.filter(
            user=request.user, target_type='resource', target_id=str(resource.id)
        ).exists()

    # Related resources in same subject
    related_resources = NoteResource.objects.filter(
        subject=resource.subject, verification_status='approved'
    ).exclude(id=resource.id)[:4]

    context = {
        'resource': resource,
        'is_bookmarked': is_bookmarked,
        'has_upvoted': has_upvoted,
        'related_resources': related_resources,
        'can_verify': request.user.is_authenticated and (request.user.is_teacher or request.user.is_admin_user),
    }
    return render(request, 'resources/resource_detail.html', context)


def upload_resource_view(request):
    """Academic material upload view."""
    if not request.user.is_authenticated:
        messages.warning(request, "Please log in to upload academic materials.")
        return redirect('accounts:login')

    if request.method == 'POST':
        form = NoteResourceUploadForm(request.POST, request.FILES)
        if form.is_valid():
            resource = form.save(commit=True, user=request.user)

            # Award reputation points (+5 for uploading useful notes)
            if hasattr(request.user, 'student_profile'):
                request.user.student_profile.reputation_points += 5
                request.user.student_profile.save()

            # Activity log
            ActivityLog.objects.create(
                user=request.user,
                action_type='Study Material Uploaded',
                description=f"Uploaded {resource.title} in {resource.subject.subject_code} (Status: {resource.verification_status})"
            )

            if resource.verification_status == 'pending':
                # Notify assigned faculty for review
                for teacher in resource.subject.assigned_teachers.all():
                    Notification.send_notification(
                        recipient=teacher,
                        sender=request.user,
                        notification_type='new_discussion',
                        title=f"Material Pending Review in {resource.subject.subject_code}",
                        message=f"Student {request.user.get_full_name()} uploaded '{resource.title}' awaiting verification.",
                        link=f"/resources/{resource.id}/"
                    )
                messages.success(request, "Your study material has been uploaded and queued for faculty verification.")
            else:
                messages.success(request, "Official study material published successfully.")

            return redirect('resources:resource_detail', resource_id=resource.id)
    else:
        initial_sub = request.GET.get('subject')
        form = NoteResourceUploadForm(initial={'subject': initial_sub} if initial_sub else None)

    return render(request, 'resources/upload_resource.html', {'form': form})


def pdf_preview_view(request, resource_id):
    """PDF.js embedded reader for previewing notes without leaving the browser."""
    resource = get_object_or_404(NoteResource, id=resource_id)
    if not resource.is_pdf:
        messages.warning(request, "In-browser interactive preview is only available for PDF documents.")
        return redirect('resources:resource_detail', resource_id=resource.id)

    return render(request, 'resources/pdf_preview.html', {'resource': resource})


def download_resource_view(request, resource_id):
    """Increments download count and streams the document safely."""
    resource = get_object_or_404(NoteResource, id=resource_id)

    # Access check
    if resource.verification_status != 'approved':
        if not request.user.is_authenticated or (
            request.user != resource.uploaded_by and not request.user.is_teacher and not request.user.is_admin_user
        ):
            raise Http404("Document not available.")

    # Increment download count
    resource.download_count += 1
    resource.save(update_fields=['download_count'])

    try:
        response = FileResponse(resource.file.open('rb'), as_attachment=True, filename=resource.file_name or os.path.basename(resource.file.name))
        return response
    except Exception:
        raise Http404("File could not be opened.")


# --- FACULTY & ADMIN VERIFICATION QUEUE ---

@faculty_or_admin_required
def pending_resources_queue(request):
    """Queue of student uploads awaiting faculty approval and verification."""
    assigned_subjects = request.user.assigned_subjects.all() if request.user.is_teacher else Subject.objects.all()

    pending_list = NoteResource.objects.filter(
        verification_status='pending'
    ).select_related('uploaded_by', 'subject')

    if request.user.is_teacher and assigned_subjects.exists():
        pending_list = pending_list.filter(subject__in=assigned_subjects)

    context = {
        'pending_resources': pending_list.order_by('-created_at'),
        'total_pending': pending_list.count(),
    }
    return render(request, 'resources/pending_queue.html', context)


@faculty_or_admin_required
def verify_resource_view(request, resource_id):
    """Faculty verifies and approves a study document."""
    resource = get_object_or_404(NoteResource, id=resource_id)

    # Students cannot approve their own or any resource (decorator already blocks, double check object permissions)
    if request.user.is_teacher and request.user.assigned_subjects.exists():
        if not request.user.assigned_subjects.filter(id=resource.subject_id).exists():
            messages.error(request, "You can only verify study materials within your assigned subjects.")
            return redirect('resources:pending_resources_queue')

    if request.method == 'POST':
        note = request.POST.get('verification_note', 'Verified by faculty for syllabus relevance and accuracy.')
        resource.verification_status = 'approved'
        resource.verified_by = request.user
        resource.verification_note = note
        resource.verified_at = timezone.now()
        resource.save()

        # Award reputation to uploader (+20 for verified notes)
        if hasattr(resource.uploaded_by, 'student_profile'):
            resource.uploaded_by.student_profile.reputation_points += 20
            resource.uploaded_by.student_profile.save()

        # Notify uploader
        Notification.send_notification(
            recipient=resource.uploaded_by,
            sender=request.user,
            notification_type='resource_approved',
            title="Study Material Approved!",
            message=f"Prof. {request.user.get_full_name()} approved and verified your document '{resource.title}' with note: '{note}'",
            link=f"/resources/{resource.id}/"
        )

        ActivityLog.objects.create(
            user=request.user,
            action_type='Study Material Approved',
            description=f"Approved study material #{resource.id} by {resource.uploaded_by.username}"
        )
        messages.success(request, f"Study material '{resource.title}' has been verified and published.")

    return redirect('resources:pending_resources_queue')


@faculty_or_admin_required
def reject_resource_view(request, resource_id):
    """Faculty rejects study material with reasons."""
    resource = get_object_or_404(NoteResource, id=resource_id)

    if request.method == 'POST':
        reason = request.POST.get('rejection_note', 'Does not meet academic standards or curriculum guidelines.')
        resource.verification_status = 'rejected'
        resource.verification_note = reason
        resource.save()

        Notification.send_notification(
            recipient=resource.uploaded_by,
            sender=request.user,
            notification_type='resource_rejected',
            title="Study Material Not Approved",
            message=f"Your uploaded notes '{resource.title}' were rejected. Reason: {reason}",
            link=f"/resources/{resource.id}/"
        )
        messages.info(request, f"Study material '{resource.title}' was rejected.")

    return redirect('resources:pending_resources_queue')


def delete_resource_view(request, resource_id):
    """Delete a resource by author or admin."""
    resource = get_object_or_404(NoteResource, id=resource_id)
    if not request.user.is_authenticated or (request.user != resource.uploaded_by and not request.user.is_admin_user):
        messages.error(request, "Permission denied.")
        return redirect('resources:resource_detail', resource_id=resource.id)

    if request.method == 'POST':
        resource.delete()
        messages.success(request, "Study material deleted.")
        return redirect('resources:resource_list')

    return render(request, 'resources/confirm_delete.html', {'object': resource})


@admin_required
def admin_resources_list(request):
    """Admin comprehensive management view of all study materials."""
    status_filter = request.GET.get('status', 'all')
    resources = NoteResource.objects.select_related('uploaded_by', 'subject', 'verified_by')
    if status_filter != 'all':
        resources = resources.filter(verification_status=status_filter)

    context = {
        'resources': resources.order_by('-created_at')[:50],
        'status_filter': status_filter,
        'total_count': resources.count(),
    }
    return render(request, 'resources/admin_resources.html', context)


@admin_required
def admin_toggle_official(request, resource_id):
    """Admin marks or unmarks a study material as an official university document."""
    resource = get_object_or_404(NoteResource, id=resource_id)
    if request.method == 'POST':
        resource.is_official = not resource.is_official
        if resource.is_official and resource.verification_status == 'pending':
            resource.verification_status = 'approved'
            resource.verified_by = request.user
            resource.verified_at = timezone.now()
        resource.save()
        messages.success(request, f"Official status updated for '{resource.title}'.")
    return redirect(request.META.get('HTTP_REFERER', 'resources:admin_resources_list'))
