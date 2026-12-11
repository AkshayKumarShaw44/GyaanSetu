from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.http import JsonResponse
from django.db.models import Q, Count
from django.utils import timezone
import json

from .models import Subject, Question, Answer, Comment, Upvote, Bookmark, SubjectFollow
from .forms import QuestionForm, AnswerForm, CommentForm, SubjectForm
from accounts.models import User, StudentProfile, TeacherProfile, Achievement, UserAchievement
from accounts.decorators import role_required, admin_required, teacher_required, student_required, faculty_or_admin_required
from notifications.models import Notification
from core.models import ActivityLog


def question_list_view(request):
    """Academic question listing with robust sorting, department/semester filtering, and cookie preferences."""
    sort_by = request.GET.get('sort', 'newest')
    subject_id = request.GET.get('subject', '')
    dept_filter = request.GET.get('dept', '')
    sem_filter = request.GET.get('sem', '')
    status_filter = request.GET.get('status', '')  # open, resolved, teacher_answered, unanswered
    tag_filter = request.GET.get('tag', '').strip()
    query = request.GET.get('q', '').strip()

    questions = Question.objects.select_related('author', 'subject').annotate(
        answers_total=Count('answers', distinct=True)
    )

    if subject_id:
        questions = questions.filter(subject_id=subject_id)
    if dept_filter:
        questions = questions.filter(subject__department=dept_filter)
    if sem_filter:
        questions = questions.filter(subject__semester=sem_filter)
    if tag_filter:
        questions = questions.filter(tags__icontains=tag_filter)
    if query:
        questions = questions.filter(
            Q(title__icontains=query) | Q(description__icontains=query) | Q(tags__icontains=query)
        )

    # Status filtering
    if status_filter == 'resolved':
        questions = questions.filter(status='resolved')
    elif status_filter == 'open':
        questions = questions.filter(status='open')
    elif status_filter == 'unanswered':
        answered_q_ids = Answer.objects.values_list('question_id', flat=True).distinct()
        questions = questions.exclude(id__in=list(answered_q_ids))
    elif status_filter == 'teacher_answered':
        teacher_answered_ids = Answer.objects.filter(author__role='teacher').values_list('question_id', flat=True).distinct()
        questions = questions.filter(id__in=list(teacher_answered_ids))

    # Sorting options
    if sort_by == 'newest':
        questions = questions.order_by('-is_pinned', '-created_at')
    elif sort_by == 'most_voted':
        questions = questions.order_by('-upvotes_count', '-created_at')
    elif sort_by == 'most_answered':
        questions = questions.order_by('-answers_total', '-created_at')
    elif sort_by == 'recently_active':
        questions = questions.order_by('-updated_at')
    elif sort_by == 'unanswered':
        answered_q_ids = Answer.objects.values_list('question_id', flat=True).distinct()
        questions = questions.exclude(id__in=list(answered_q_ids)).order_by('-created_at')
    elif sort_by == 'views':
        questions = questions.order_by('-views', '-created_at')
    elif sort_by == 'oldest':
        questions = questions.order_by('created_at')

    # Subject & department lists for dropdowns
    subjects = Subject.objects.filter(is_archived=False).order_by('name')
    departments = Subject.objects.values_list('department', flat=True).distinct()

    # Cookie-stored preference hint
    preferred_subject_id = request.COOKIES.get('gyaansetu_pref_subject', '')

    context = {
        'questions': questions[:30],
        'subjects': subjects,
        'departments': departments,
        'current_sort': sort_by,
        'current_subject': subject_id,
        'current_dept': dept_filter,
        'current_sem': sem_filter,
        'current_status': status_filter,
        'current_tag': tag_filter,
        'search_query': query,
        'preferred_subject_id': preferred_subject_id,
        'total_count': questions.count(),
    }
    response = render(request, 'academics/question_list.html', context)
    if subject_id:
        response.set_cookie(
            'gyaansetu_pref_subject',
            subject_id,
            max_age=60 * 60 * 24 * 30,
            samesite='Lax',
            httponly=False,
        )
    return response


def question_detail_view(request, question_id):
    """
    Question details view with session-based view counting,
    answers hierarchy, comments, and submission forms.
    """
    question = get_object_or_404(Question.objects.select_related('author', 'subject'), id=question_id)

    # Requirement 13: Session-based view counting with bounded list policy (max 200)
    viewed_questions = request.session.get('viewed_questions', [])
    str_q_id = str(question.id)
    if str_q_id not in viewed_questions:
        question.views += 1
        question.save(update_fields=['views'])
        viewed_questions.append(str_q_id)
        if len(viewed_questions) > 200:
            viewed_questions = viewed_questions[-200:]
        request.session['viewed_questions'] = viewed_questions
        request.session.modified = True

    # Answers ordered: Accepted solution first, then verified by faculty, then upvotes
    answers = question.answers.select_related('author', 'verified_by').order_by(
        '-is_accepted', '-is_faculty_verified', '-upvotes_count', '-created_at'
    )

    # Forms
    answer_form = AnswerForm()
    comment_form = CommentForm()

    # Check if current user has upvoted question
    has_upvoted_question = False
    is_bookmarked = False
    if request.user.is_authenticated:
        has_upvoted_question = Upvote.objects.filter(
            user=request.user, target_type='question', target_id=str(question.id)
        ).exists()
        is_bookmarked = Bookmark.objects.filter(
            user=request.user, target_type='question', target_id=str(question.id)
        ).exists()

    # Related questions in same subject
    related_questions = Question.objects.filter(
        subject=question.subject
    ).exclude(id=question.id).order_by('-created_at')[:4]

    context = {
        'question': question,
        'answers': answers,
        'answer_form': answer_form,
        'comment_form': comment_form,
        'has_upvoted_question': has_upvoted_question,
        'is_bookmarked': is_bookmarked,
        'related_questions': related_questions,
        'user_is_author': request.user.is_authenticated and request.user == question.author,
    }
    return render(request, 'academics/question_detail.html', context)


def ask_question_view(request):
    """Academic question submission view for students and faculty."""
    if not request.user.is_authenticated:
        messages.warning(request, "Please log in to submit an academic question.")
        return redirect('accounts:login')

    if request.method == 'POST':
        form = QuestionForm(request.POST, request.FILES)
        if form.is_valid():
            question = form.save(commit=False)
            question.author = request.user
            question.save()

            # Award reputation points (+2 for asking a valid question)
            if hasattr(request.user, 'student_profile'):
                request.user.student_profile.reputation_points += 2
                request.user.student_profile.save()

            # Check & Award "First Question" Achievement
            first_q_ach = Achievement.objects.filter(code='first_question').first()
            if first_q_ach and not UserAchievement.objects.filter(user=request.user, achievement=first_q_ach).exists():
                UserAchievement.objects.create(user=request.user, achievement=first_q_ach)
                Notification.send_notification(
                    recipient=request.user,
                    notification_type='announcement',
                    title="Achievement Unlocked!",
                    message=f"You earned the badge '{first_q_ach.title}' for asking your first question.",
                    link=f"/academics/questions/{question.id}/"
                )

            # Notify teachers assigned to this subject
            assigned_teachers = question.subject.assigned_teachers.all()
            for teacher in assigned_teachers:
                Notification.send_notification(
                    recipient=teacher,
                    sender=request.user,
                    notification_type='new_discussion',
                    title=f"New Question in {question.subject.subject_code}",
                    message=f"Student {request.user.get_full_name()} asked: '{question.title[:60]}'",
                    link=f"/academics/questions/{question.id}/"
                )

            ActivityLog.objects.create(
                user=request.user,
                action_type='Question Posted',
                description=f"Posted question #{question.id}: {question.title} in {question.subject.subject_code}"
            )

            messages.success(request, "Your academic question has been published! Faculty and peer students will review it.")
            return redirect('academics:question_detail', question_id=question.id)
    else:
        initial_subject = request.GET.get('subject')
        form = QuestionForm(initial={'subject': initial_subject} if initial_subject else None)

    return render(request, 'academics/ask_question.html', {'form': form})


def edit_question_view(request, question_id):
    """Edit question for author or admin."""
    question = get_object_or_404(Question, id=question_id)
    if not request.user.is_authenticated or (request.user != question.author and not request.user.is_admin_user):
        messages.error(request, "Permission denied. You can only edit your own questions.")
        return redirect('academics:question_detail', question_id=question.id)

    if request.method == 'POST':
        form = QuestionForm(request.POST, request.FILES, instance=question)
        if form.is_valid():
            form.save()
            messages.success(request, "Question updated successfully.")
            return redirect('academics:question_detail', question_id=question.id)
    else:
        form = QuestionForm(instance=question)

    return render(request, 'academics/edit_question.html', {'form': form, 'question': question})


def delete_question_view(request, question_id):
    """Delete question for author or admin."""
    question = get_object_or_404(Question, id=question_id)
    if not request.user.is_authenticated or (request.user != question.author and not request.user.is_admin_user):
        messages.error(request, "Permission denied.")
        return redirect('academics:question_detail', question_id=question.id)

    if request.method == 'POST':
        question.delete()
        messages.success(request, "Question removed successfully.")
        return redirect('academics:question_list')

    return render(request, 'academics/confirm_delete.html', {'object': question, 'type': 'question'})


def submit_answer_view(request, question_id):
    """Submit academic answer to a doubt."""
    if not request.user.is_authenticated:
        messages.warning(request, "Please log in to submit an answer.")
        return redirect('accounts:login')

    question = get_object_or_404(Question, id=question_id)

    if question.status == 'closed':
        messages.error(request, "This discussion has been locked by academic moderators and no longer accepts new answers.")
        return redirect('academics:question_detail', question_id=question.id)

    if request.method == 'POST':
        form = AnswerForm(request.POST, request.FILES)
        if form.is_valid():
            answer = form.save(commit=False)
            answer.question = question
            answer.author = request.user

            # If author is faculty in this subject, automatically mark verified or official
            if request.user.is_teacher:
                answer.is_faculty_verified = True
                answer.verified_by = request.user
                answer.verified_at = timezone.now()
                answer.verification_note = "Official faculty explanation."

            answer.save()

            # Award reputation points
            if hasattr(request.user, 'student_profile'):
                request.user.student_profile.reputation_points += 5
                request.user.student_profile.save()
            elif hasattr(request.user, 'teacher_profile'):
                request.user.teacher_profile.reputation_points += 5
                request.user.teacher_profile.save()

            # Check & Award "First Answer" Achievement
            first_ans_ach = Achievement.objects.filter(code='first_answer').first()
            if first_ans_ach and not UserAchievement.objects.filter(user=request.user, achievement=first_ans_ach).exists():
                UserAchievement.objects.create(user=request.user, achievement=first_ans_ach)

            # Notify question author
            if question.author != request.user:
                notif_type = 'teacher_answered' if request.user.is_teacher else 'answer_posted'
                sender_label = f"Prof. {request.user.get_full_name()}" if request.user.is_teacher else request.user.get_full_name()
                Notification.send_notification(
                    recipient=question.author,
                    sender=request.user,
                    notification_type=notif_type,
                    title=f"New Answer on '{question.title[:50]}'",
                    message=f"{sender_label} provided an academic answer to your question.",
                    link=f"/academics/questions/{question.id}/#answer-{answer.id}"
                )

            ActivityLog.objects.create(
                user=request.user,
                action_type='Answer Submitted',
                description=f"Submitted answer #{answer.id} on question #{question.id}"
            )

            messages.success(request, "Your academic answer has been submitted.")
            return redirect(f"/academics/questions/{question.id}/#answer-{answer.id}")

    return redirect('academics:question_detail', question_id=question.id)


def accept_answer_view(request, answer_id):
    """Question author accepts an answer as the verified solution."""
    answer = get_object_or_404(Answer.objects.select_related('question', 'author'), id=answer_id)
    question = answer.question

    if not request.user.is_authenticated or request.user != question.author:
        messages.error(request, "Only the student who asked this question can accept a solution.")
        return redirect('academics:question_detail', question_id=question.id)

    if request.method == 'POST':
        # Unaccept previous answers for this question
        question.answers.filter(is_accepted=True).update(is_accepted=False)

        # Accept this answer
        answer.is_accepted = True
        answer.save()

        # Update question status to resolved
        question.status = 'resolved'
        question.save(update_fields=['status'])

        # Award reputation points (+15 for accepted solution)
        if hasattr(answer.author, 'student_profile'):
            answer.author.student_profile.reputation_points += 15
            answer.author.student_profile.save()
        elif hasattr(answer.author, 'teacher_profile'):
            answer.author.teacher_profile.reputation_points += 15
            answer.author.teacher_profile.save()

        # Check & Award "Problem Solver" Achievement
        solver_ach = Achievement.objects.filter(code='problem_solver').first()
        if solver_ach and not UserAchievement.objects.filter(user=answer.author, achievement=solver_ach).exists():
            UserAchievement.objects.create(user=answer.author, achievement=solver_ach)

        # Notify answer author
        Notification.send_notification(
            recipient=answer.author,
            sender=request.user,
            notification_type='answer_accepted',
            title="Solution Accepted!",
            message=f"{request.user.get_full_name()} accepted your answer as the solution to '{question.title[:45]}'",
            link=f"/academics/questions/{question.id}/#answer-{answer.id}"
        )

        messages.success(request, "Answer accepted as the verified solution! Question marked as resolved.")

    return redirect('academics:question_detail', question_id=question.id)


@faculty_or_admin_required
def verify_answer_view(request, answer_id):
    """Authorized faculty or admin verifies an academic answer."""
    answer = get_object_or_404(Answer.objects.select_related('question', 'author'), id=answer_id)

    if request.method == 'POST':
        note = request.POST.get('verification_note', 'Verified for academic rigor and correctness.')
        answer.is_faculty_verified = True
        answer.verified_by = request.user
        answer.verification_note = note
        answer.verified_at = timezone.now()
        answer.save()

        # Award reputation points to contributor (+20 for faculty verification)
        if hasattr(answer.author, 'student_profile'):
            answer.author.student_profile.reputation_points += 20
            answer.author.student_profile.save()

        # Check & Award "Faculty Verified Contributor" Achievement
        verified_ach = Achievement.objects.filter(code='faculty_verified_contributor').first()
        if verified_ach and not UserAchievement.objects.filter(user=answer.author, achievement=verified_ach).exists():
            UserAchievement.objects.create(user=answer.author, achievement=verified_ach)

        # Notify answer author
        Notification.send_notification(
            recipient=answer.author,
            sender=request.user,
            notification_type='answer_verified',
            title="Answer Verified by Faculty!",
            message=f"Prof. {request.user.get_full_name()} verified your answer with note: '{note}'",
            link=f"/academics/questions/{answer.question_id}/#answer-{answer.id}"
        )

        ActivityLog.objects.create(
            user=request.user,
            action_type='Answer Verified',
            description=f"Faculty verified answer #{answer.id} on question #{answer.question_id}"
        )

        messages.success(request, "Answer successfully verified with official Faculty badge.")

    return redirect('academics:question_detail', question_id=answer.question_id)


@faculty_or_admin_required
def revoke_answer_verification(request, answer_id):
    """Faculty revokes an erroneous verification."""
    answer = get_object_or_404(Answer, id=answer_id)
    if request.method == 'POST':
        answer.is_faculty_verified = False
        answer.verified_by = None
        answer.verification_note = ''
        answer.verified_at = None
        answer.save()
        messages.info(request, "Faculty verification badge revoked.")
    return redirect('academics:question_detail', question_id=answer.question_id)


def submit_comment_view(request, answer_id):
    """Submit clarification comment on an answer."""
    if not request.user.is_authenticated:
        return redirect('accounts:login')

    answer = get_object_or_404(Answer, id=answer_id)
    if request.method == 'POST':
        form = CommentForm(request.POST)
        if form.is_valid():
            comment = form.save(commit=False)
            comment.answer = answer
            comment.author = request.user
            comment.save()
            messages.success(request, "Comment posted.")
    return redirect(f"/academics/questions/{answer.question_id}/#answer-{answer.id}")


def delete_answer_view(request, answer_id):
    """Remove answer by author or administrator."""
    answer = get_object_or_404(Answer, id=answer_id)
    q_id = answer.question_id
    if not request.user.is_authenticated or (request.user != answer.author and not request.user.is_admin_user):
        messages.error(request, "Permission denied.")
        return redirect('academics:question_detail', question_id=q_id)

    if request.method == 'POST':
        answer.delete()
        messages.success(request, "Answer removed.")
        return redirect('academics:question_detail', question_id=q_id)

    return render(request, 'academics/confirm_delete.html', {'object': answer, 'type': 'answer'})


# --- SUBJECT MANAGEMENT & EXPLORER ---

def subject_list_view(request):
    """Directory of all university subjects grouped by department and semester."""
    department_filter = request.GET.get('dept', '')
    semester_filter = request.GET.get('sem', '')

    subjects = Subject.objects.all()
    if department_filter:
        subjects = subjects.filter(department=department_filter)
    if semester_filter:
        subjects = subjects.filter(semester=semester_filter)

    departments = Subject.objects.values_list('department', flat=True).distinct()

    context = {
        'subjects': subjects,
        'departments': departments,
        'current_dept': department_filter,
        'current_sem': semester_filter,
    }
    return render(request, 'academics/subject_list.html', context)


def subject_detail_view(request, subject_id):
    """In-depth subject portal showing discussions, study notes, faculty, and top contributors."""
    subject = get_object_or_404(Subject, id=subject_id)

    # Discussions
    questions = subject.questions.select_related('author').order_by('-created_at')[:10]

    # Unanswered questions in this subject
    answered_q_ids = Answer.objects.filter(question__subject=subject).values_list('question_id', flat=True).distinct()
    unanswered_questions = subject.questions.exclude(id__in=list(answered_q_ids))[:6]

    # Verified answers in this subject
    verified_answers = Answer.objects.filter(
        question__subject=subject, is_faculty_verified=True
    ).select_related('question', 'author')[:6]

    # Study materials in this subject
    from resources.models import NoteResource
    resources = NoteResource.objects.filter(
        subject=subject, verification_status='approved'
    ).select_related('uploaded_by')[:8]

    # Is user following this subject?
    is_following = False
    if request.user.is_authenticated:
        is_following = SubjectFollow.objects.filter(user=request.user, subject=subject).exists()

    context = {
        'subject': subject,
        'questions': questions,
        'unanswered_questions': unanswered_questions,
        'verified_answers': verified_answers,
        'resources': resources,
        'is_following': is_following,
        'assigned_teachers': subject.assigned_teachers.all(),
    }
    return render(request, 'academics/subject_detail.html', context)


def toggle_subject_follow(request, subject_id):
    """Toggle following a subject for feed updates."""
    if not request.user.is_authenticated:
        return redirect('accounts:login')

    subject = get_object_or_404(Subject, id=subject_id)
    follow = SubjectFollow.objects.filter(user=request.user, subject=subject).first()

    if follow:
        follow.delete()
        messages.info(request, f"You unfollowed {subject.name}.")
    else:
        SubjectFollow.objects.create(user=request.user, subject=subject)
        messages.success(request, f"You are now following {subject.name}! You will receive updates.")

    return redirect(request.META.get('HTTP_REFERER', 'academics:subject_list'))


# --- INTERACTIVE AJAX VOTING & BOOKMARKS ---

def vote_ajax(request):
    """
    AJAX endpoint for academic upvoting.
    Prevents duplicate votes and prevents self-voting.
    """
    if not request.user.is_authenticated:
        return JsonResponse({'status': 'error', 'message': 'Authentication required to vote.'}, status=401)

    if request.method != 'POST':
        return JsonResponse({'status': 'error', 'message': 'POST required.'}, status=405)

    try:
        data = json.loads(request.body)
        target_type = data.get('target_type')
        target_id = str(data.get('target_id'))
    except Exception:
        return JsonResponse({'status': 'error', 'message': 'Invalid payload.'}, status=400)

    # Check target existence & prevent self-voting
    target_author = None
    if target_type == 'answer':
        target = Answer.objects.filter(id=target_id).first()
        if target:
            target_author = target.author
    elif target_type == 'question':
        target = Question.objects.filter(id=target_id).first()
        if target:
            target_author = target.author
    elif target_type == 'resource':
        from resources.models import NoteResource
        target = NoteResource.objects.filter(id=target_id).first()
        if target:
            target_author = target.uploaded_by
    else:
        return JsonResponse({'status': 'error', 'message': 'Unknown target type.'}, status=400)

    if not target:
        return JsonResponse({'status': 'error', 'message': 'Target content not found.'}, status=404)

    if target_author == request.user:
        return JsonResponse({'status': 'error', 'message': 'Academic integrity: You cannot upvote your own contribution.'}, status=400)

    # Toggle vote
    existing_vote = Upvote.objects.filter(user=request.user, target_type=target_type, target_id=target_id).first()
    if existing_vote:
        existing_vote.delete()
        voted = False
        target.upvotes_count = max(0, target.upvotes_count - 1)
        target.save(update_fields=['upvotes_count'])
    else:
        Upvote.objects.create(user=request.user, target_type=target_type, target_id=target_id)
        voted = True
        target.upvotes_count += 1
        target.save(update_fields=['upvotes_count'])

        # Award reputation (+2 on upvote)
        if target_author and hasattr(target_author, 'student_profile'):
            target_author.student_profile.reputation_points += 2
            target_author.student_profile.save()

        # Send notification
        if target_author:
            Notification.send_notification(
                recipient=target_author,
                sender=request.user,
                notification_type='upvote_received',
                title="Upvote Received!",
                message=f"Someone found your {target_type} contribution helpful and upvoted it.",
                link=f"/academics/questions/{target.question_id if target_type == 'answer' else target_id}/"
            )

    new_count = Upvote.objects.filter(target_type=target_type, target_id=target_id).count()
    return JsonResponse({'status': 'success', 'voted': voted, 'upvotes_count': new_count})


def bookmark_ajax(request):
    """AJAX endpoint for toggling personal bookmarks."""
    if not request.user.is_authenticated:
        return JsonResponse({'status': 'error', 'message': 'Authentication required.'}, status=401)

    try:
        data = json.loads(request.body)
        target_type = data.get('target_type')
        target_id = str(data.get('target_id'))
    except Exception:
        return JsonResponse({'status': 'error', 'message': 'Invalid payload.'}, status=400)

    existing = Bookmark.objects.filter(user=request.user, target_type=target_type, target_id=target_id).first()
    if existing:
        existing.delete()
        bookmarked = False
    else:
        Bookmark.objects.create(user=request.user, target_type=target_type, target_id=target_id)
        bookmarked = True

    return JsonResponse({'status': 'success', 'bookmarked': bookmarked})


def bookmarks_list_view(request):
    """Personal bookmark library of questions and notes."""
    if not request.user.is_authenticated:
        return redirect('accounts:login')

    q_ids = Bookmark.objects.filter(user=request.user, target_type='question').values_list('target_id', flat=True)
    r_ids = Bookmark.objects.filter(user=request.user, target_type='resource').values_list('target_id', flat=True)

    from resources.models import NoteResource
    saved_questions = Question.objects.filter(id__in=list(q_ids)).select_related('subject', 'author')
    saved_resources = NoteResource.objects.filter(id__in=list(r_ids)).select_related('subject', 'uploaded_by')

    context = {
        'saved_questions': saved_questions,
        'saved_resources': saved_resources,
    }
    return render(request, 'academics/bookmarks_list.html', context)


# --- LEADERBOARD & REPUTATION ---

def leaderboard_view(request):
    """Academic leaderboard showcasing weekly, monthly, all-time, and subject-wise rankings."""
    from .analytics import get_period_leaderboard
    period = request.GET.get('period', 'all_time')
    subject_id = request.GET.get('subject', '')

    board_entries = get_period_leaderboard(period=period, subject_id=subject_id or None)
    top_teachers = TeacherProfile.objects.select_related('user').order_by('-reputation_points')[:10]
    achievements = Achievement.objects.all()
    subjects = Subject.objects.filter(is_archived=False).order_by('name')

    context = {
        'board_entries': board_entries,
        'top_teachers': top_teachers,
        'achievements': achievements,
        'subjects': subjects,
        'current_period': period,
        'current_subject': subject_id,
    }
    return render(request, 'academics/leaderboard.html', context)


# --- TEACHER UNANSWERED DOUBTS QUEUE ---

@teacher_required
def teacher_unanswered_queue(request):
    """Dedicated queue for teachers to identify and resolve student doubts."""
    assigned_subjects = request.user.assigned_subjects.all()
    selected_subject_id = request.GET.get('subject', '')

    answered_q_ids = Answer.objects.values_list('question_id', flat=True).distinct()
    unanswered = Question.objects.exclude(id__in=list(answered_q_ids)).select_related('subject', 'author')

    if selected_subject_id:
        unanswered = unanswered.filter(subject_id=selected_subject_id)
    elif assigned_subjects.exists():
        unanswered = unanswered.filter(subject__in=assigned_subjects)

    context = {
        'unanswered_questions': unanswered.order_by('-created_at')[:25],
        'assigned_subjects': assigned_subjects,
        'all_subjects': Subject.objects.all(),
        'selected_subject': selected_subject_id,
        'queue_count': unanswered.count(),
    }
    return render(request, 'academics/teacher_unanswered_queue.html', context)


# --- ADMIN SUBJECT MANAGEMENT ---

@admin_required
def admin_subject_management(request):
    """Admin portal for course and subject administration."""
    subjects = Subject.objects.all()
    return render(request, 'academics/admin_subjects.html', {'subjects': subjects})


@admin_required
def admin_create_subject(request):
    """Admin form to establish a new academic subject."""
    if request.method == 'POST':
        form = SubjectForm(request.POST)
        if form.is_valid():
            subject = form.save()
            ActivityLog.objects.create(
                user=request.user,
                action_type='Subject Created',
                description=f"Created academic subject {subject.subject_code} - {subject.name}"
            )
            messages.success(request, f"Subject {subject.name} created successfully.")
            return redirect('academics:admin_subjects')
    else:
        form = SubjectForm()
    return render(request, 'academics/admin_subject_form.html', {'form': form, 'title': 'Create Academic Subject'})


@admin_required
def admin_edit_subject(request, subject_id):
    """Admin form to modify course information."""
    subject = get_object_or_404(Subject, id=subject_id)
    if request.method == 'POST':
        form = SubjectForm(request.POST, instance=subject)
        if form.is_valid():
            form.save()
            messages.success(request, f"Subject {subject.name} updated successfully.")
            return redirect('academics:admin_subjects')
    else:
        form = SubjectForm(instance=subject)
    return render(request, 'academics/admin_subject_form.html', {'form': form, 'subject': subject, 'title': f'Edit Subject: {subject.subject_code}'})


@admin_required
def admin_delete_subject(request, subject_id):
    """Admin action to archive/remove a subject."""
    subject = get_object_or_404(Subject, id=subject_id)
    if request.method == 'POST':
        name = subject.name
        subject.delete()
        messages.success(request, f"Subject {name} deleted.")
        return redirect('academics:admin_subjects')
    return render(request, 'academics/confirm_delete.html', {'object': subject, 'type': 'subject'})


# --- ADDITIONAL ANSWER & TEACHER ACADEMIC WORKSPACES ---

def edit_answer_view(request, answer_id):
    """Allows answer author or admin to edit an existing explanation."""
    answer = get_object_or_404(Answer.objects.select_related('question'), id=answer_id)
    if not request.user.is_authenticated or (request.user != answer.author and not request.user.is_admin_user):
        messages.error(request, "Permission denied. You may only edit your own answers.")
        return redirect('academics:question_detail', question_id=answer.question_id)

    if request.method == 'POST':
        form = AnswerForm(request.POST, request.FILES, instance=answer)
        if form.is_valid():
            form.save()
            messages.success(request, "Answer updated successfully.")
            return redirect(f"/academics/questions/{answer.question_id}/#answer-{answer.id}")
    else:
        form = AnswerForm(instance=answer)

    return render(request, 'academics/edit_answer.html', {'form': form, 'answer': answer})


@faculty_or_admin_required
def teacher_resolve_question(request, question_id):
    """Faculty or admin marks a question as resolved or reopens it."""
    question = get_object_or_404(Question, id=question_id)
    if request.method == 'POST':
        new_status = request.POST.get('status', 'resolved')
        if new_status in ('open', 'resolved', 'closed'):
            question.status = new_status
            question.save(update_fields=['status'])
            messages.success(request, f"Question status updated to {question.get_status_display()}.")
    return redirect('academics:question_detail', question_id=question.id)


@teacher_required
def teacher_my_answers_view(request):
    """Displays all answers submitted by the logged-in faculty member."""
    answers = (
        Answer.objects
        .filter(author=request.user)
        .select_related('question', 'question__subject')
        .order_by('-created_at')
    )
    context = {
        'answers': answers,
        'total_count': answers.count(),
        'verified_count': answers.filter(is_faculty_verified=True).count(),
        'accepted_count': answers.filter(is_accepted=True).count(),
    }
    return render(request, 'academics/teacher_my_answers.html', context)


@teacher_required
def teacher_verification_hub(request):
    """Unified faculty verification workspace for peer answers and uploaded study notes."""
    from resources.models import NoteResource
    assigned_subjects = request.user.assigned_subjects.all()

    unverified_answers = Answer.objects.filter(
        is_faculty_verified=False
    ).select_related('question', 'question__subject', 'author').order_by('-created_at')

    pending_resources = NoteResource.objects.filter(
        verification_status='pending'
    ).select_related('subject', 'uploaded_by').order_by('-created_at')

    recently_verified = Answer.objects.filter(
        verified_by=request.user,
        is_faculty_verified=True
    ).select_related('question', 'author').order_by('-verified_at')[:10]

    if assigned_subjects.exists():
        unverified_answers = unverified_answers.filter(question__subject__in=assigned_subjects)
        pending_resources = pending_resources.filter(subject__in=assigned_subjects)

    context = {
        'unverified_answers': unverified_answers[:20],
        'pending_resources': pending_resources[:20],
        'recently_verified': recently_verified,
        'assigned_subjects': assigned_subjects,
    }
    return render(request, 'academics/teacher_verification_hub.html', context)


@teacher_required
def teacher_subjects_view(request):
    """Teacher view of assigned academic subjects and quick statistics."""
    assigned_subjects = request.user.assigned_subjects.all()
    if not assigned_subjects.exists() and hasattr(request.user, 'teacher_profile'):
        assigned_subjects = Subject.objects.filter(department=request.user.teacher_profile.department)

    return render(request, 'academics/teacher_subjects.html', {'subjects': assigned_subjects})


@teacher_required
def teacher_discussions_view(request):
    """Recent student academic discussions across assigned subjects."""
    assigned_subjects = request.user.assigned_subjects.all()
    questions = Question.objects.select_related('author', 'subject').order_by('-updated_at')
    if assigned_subjects.exists():
        questions = questions.filter(subject__in=assigned_subjects)

    return render(request, 'academics/teacher_discussions.html', {
        'questions': questions[:30],
        'assigned_subjects': assigned_subjects,
    })


# --- ADMIN MODERATION & ANALYTICS ---

@admin_required
def admin_questions_moderation(request):
    """Admin moderation table for all platform questions."""
    subject_id = request.GET.get('subject', '')
    status_filter = request.GET.get('status', '')
    query = request.GET.get('q', '').strip()

    questions = Question.objects.select_related('author', 'subject').order_by('-created_at')
    if subject_id:
        questions = questions.filter(subject_id=subject_id)
    if status_filter:
        questions = questions.filter(status=status_filter)
    if query:
        questions = questions.filter(Q(title__icontains=query) | Q(tags__icontains=query))

    context = {
        'questions': questions[:50],
        'subjects': Subject.objects.all().order_by('name'),
        'current_subject': subject_id,
        'current_status': status_filter,
        'query': query,
    }
    return render(request, 'academics/admin_questions.html', context)


@admin_required
def admin_toggle_question_lock(request, question_id):
    """Admin locks or reopens a question discussion."""
    question = get_object_or_404(Question, id=question_id)
    if request.method == 'POST':
        if question.status == 'closed':
            question.status = 'open'
            msg = "Discussion reopened."
        else:
            question.status = 'closed'
            msg = "Discussion locked by moderator."
        question.save(update_fields=['status'])
        ActivityLog.objects.create(
            user=request.user,
            action_type='Question Moderation',
            description=f"{msg} (Question: {question.title})"
        )
        messages.success(request, msg)
    return redirect(request.META.get('HTTP_REFERER', 'academics:admin_questions'))


@admin_required
def admin_toggle_question_pin(request, question_id):
    """Admin or teacher pins/unpins an important discussion."""
    question = get_object_or_404(Question, id=question_id)
    if request.method == 'POST':
        question.is_pinned = not question.is_pinned
        question.save(update_fields=['is_pinned'])
        messages.success(request, "Pinned status updated.")
    return redirect(request.META.get('HTTP_REFERER', 'academics:admin_questions'))


@admin_required
def admin_analytics_view(request):
    """Comprehensive platform reports and analytics powered by ORM & MongoDB aggregation."""
    from resources.models import NoteResource
    from .analytics import (
        get_subject_statistics_orm,
        get_platform_aggregates_orm,
        get_most_active_teachers,
        get_most_active_students,
        get_monthly_activity_series,
    )

    total_questions = Question.objects.count()
    resolved_questions = Question.objects.filter(status='resolved').count()
    resolution_rate = round((resolved_questions / total_questions * 100), 1) if total_questions else 0

    subject_stats = get_subject_statistics_orm()[:10]
    platform_agg = get_platform_aggregates_orm()
    active_teachers = get_most_active_teachers()
    active_students = get_most_active_students()
    monthly_series = get_monthly_activity_series(months=6)

    most_viewed_questions = Question.objects.select_related('subject', 'author').order_by('-views')[:6]
    most_downloaded_notes = NoteResource.objects.filter(verification_status='approved').select_related('subject', 'uploaded_by').order_by('-download_count')[:6]

    context = {
        'resolution_rate': resolution_rate,
        'total_questions': total_questions,
        'resolved_questions': resolved_questions,
        'platform_agg': platform_agg,
        'subject_stats': subject_stats,
        'active_teachers': active_teachers,
        'active_students': active_students,
        'most_viewed_questions': most_viewed_questions,
        'most_downloaded_notes': most_downloaded_notes,
        'monthly_series_json': json.dumps(monthly_series),
    }
    return render(request, 'academics/admin_analytics.html', context)


@admin_required
def admin_verification_management(request):
    """Admin centralized verification management for materials and faculty-verified answers."""
    from resources.models import NoteResource
    pending_resources = NoteResource.objects.filter(verification_status='pending').select_related('subject', 'uploaded_by').order_by('-created_at')
    verified_answers = Answer.objects.filter(is_faculty_verified=True).select_related('question', 'author', 'verified_by').order_by('-verified_at')[:20]
    approved_resources = NoteResource.objects.filter(verification_status='approved').select_related('subject', 'verified_by').order_by('-verified_at')[:20]

    context = {
        'pending_resources': pending_resources,
        'verified_answers': verified_answers,
        'approved_resources': approved_resources,
    }
    return render(request, 'academics/admin_verifications.html', context)

