from django.urls import path
from . import views

app_name = 'accounts'

urlpatterns = [
    path('auth/login/', views.login_view, name='login'),
    path('auth/logout/', views.logout_view, name='logout'),
    path('auth/password-reset/', views.password_reset_request_view, name='password_reset'),
    path('auth/password-reset/confirm/<str:uidb64>/<str:token>/', views.password_reset_confirm_view, name='password_reset_confirm'),
    path('auth/role-redirect/', views.role_redirect_view, name='role_redirect'),
    path('auth/profile/', views.profile_view, name='profile'),
    path('auth/profile/edit/', views.edit_profile_view, name='edit_profile'),
    path('my-contributions/', views.my_contributions_view, name='my_contributions'),

    # Exact Role Dashboards
    path('student-dashboard/', views.student_dashboard_view, name='student_dashboard'),
    path('teacher-dashboard/', views.teacher_dashboard_view, name='teacher_dashboard'),
    path('admin-dashboard/', views.admin_dashboard_view, name='admin_dashboard'),

    # Admin Management routes
    path('administration/students/', views.admin_students_list, name='admin_students_list'),
    path('administration/students/register/', views.admin_register_student, name='admin_register_student'),
    path('administration/students/<str:student_id>/edit/', views.admin_edit_student, name='admin_edit_student'),
    path('administration/students/<str:student_id>/toggle-status/', views.admin_toggle_user_status, name='admin_toggle_student_status'),
    path('administration/students/<str:student_id>/reset-password/', views.admin_reset_password, name='admin_reset_student_password'),

    path('administration/teachers/', views.admin_teachers_list, name='admin_teachers_list'),
    path('administration/teachers/register/', views.admin_register_teacher, name='admin_register_teacher'),
    path('administration/teachers/<str:teacher_id>/edit/', views.admin_edit_teacher, name='admin_edit_teacher'),
    path('administration/teachers/<str:teacher_id>/toggle-status/', views.admin_toggle_user_status, name='admin_toggle_teacher_status'),

    # Public Academic Profiles
    path('profiles/faculty/<str:username>/', views.public_teacher_profile, name='teacher_public_profile'),
    path('profiles/student/<str:username>/', views.public_student_profile, name='student_public_profile'),
]
