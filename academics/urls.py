from django.urls import path
from . import views

app_name = 'academics'

urlpatterns = [
    # Questions
    path('questions/', views.question_list_view, name='question_list'),
    path('questions/ask/', views.ask_question_view, name='ask_question'),
    path('questions/<str:question_id>/', views.question_detail_view, name='question_detail'),
    path('questions/<str:question_id>/edit/', views.edit_question_view, name='edit_question'),
    path('questions/<str:question_id>/delete/', views.delete_question_view, name='delete_question'),
    path('questions/<str:question_id>/resolve/', views.teacher_resolve_question, name='resolve_question'),
    path('questions/<str:question_id>/answer/', views.submit_answer_view, name='submit_answer'),

    # Answers
    path('answers/<str:answer_id>/edit/', views.edit_answer_view, name='edit_answer'),
    path('answers/<str:answer_id>/accept/', views.accept_answer_view, name='accept_answer'),
    path('answers/<str:answer_id>/verify/', views.verify_answer_view, name='verify_answer'),
    path('answers/<str:answer_id>/revoke-verification/', views.revoke_answer_verification, name='revoke_answer_verification'),
    path('answers/<str:answer_id>/comment/', views.submit_comment_view, name='submit_comment'),
    path('answers/<str:answer_id>/delete/', views.delete_answer_view, name='delete_answer'),

    # Subjects
    path('subjects/', views.subject_list_view, name='subject_list'),
    path('subjects/<str:subject_id>/', views.subject_detail_view, name='subject_detail'),
    path('subjects/<str:subject_id>/follow/', views.toggle_subject_follow, name='toggle_subject_follow'),

    # Interactive AJAX & Community
    path('vote/', views.vote_ajax, name='vote_ajax'),
    path('bookmark/', views.bookmark_ajax, name='bookmark_ajax'),
    path('bookmarks/', views.bookmarks_list_view, name='bookmarks_list'),
    path('leaderboard/', views.leaderboard_view, name='leaderboard'),

    # Teacher Academic Workspaces
    path('faculty/unanswered/', views.teacher_unanswered_queue, name='teacher_unanswered_queue'),
    path('faculty/my-answers/', views.teacher_my_answers_view, name='teacher_my_answers'),
    path('faculty/verification/', views.teacher_verification_hub, name='teacher_verification_hub'),
    path('faculty/subjects/', views.teacher_subjects_view, name='teacher_subjects'),
    path('faculty/discussions/', views.teacher_discussions_view, name='teacher_discussions'),

    # Admin Subject, Question Moderation, Verification & Analytics
    path('administration/subjects/', views.admin_subject_management, name='admin_subjects'),
    path('administration/subjects/create/', views.admin_create_subject, name='admin_create_subject'),
    path('administration/subjects/<str:subject_id>/edit/', views.admin_edit_subject, name='admin_edit_subject'),
    path('administration/subjects/<str:subject_id>/delete/', views.admin_delete_subject, name='admin_delete_subject'),
    path('administration/questions/', views.admin_questions_moderation, name='admin_questions'),
    path('administration/questions/<str:question_id>/toggle-lock/', views.admin_toggle_question_lock, name='admin_toggle_question_lock'),
    path('administration/questions/<str:question_id>/toggle-pin/', views.admin_toggle_question_pin, name='admin_toggle_question_pin'),
    path('administration/analytics/', views.admin_analytics_view, name='admin_analytics'),
    path('administration/verifications/', views.admin_verification_management, name='admin_verifications'),
]
