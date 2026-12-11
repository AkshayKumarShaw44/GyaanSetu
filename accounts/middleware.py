from django.shortcuts import redirect
from django.contrib import messages
from django.urls import reverse
from django.utils.functional import SimpleLazyObject
from .models import User

SESSION_KEY = '_auth_user_id'


class AnonymousUser:
    """Represents an unauthenticated user session."""
    id = None
    pk = None
    username = ''
    is_active = False
    is_staff = False
    is_superuser = False
    role = 'anonymous'

    @property
    def is_authenticated(self):
        return False

    @property
    def is_anonymous(self):
        return True

    @property
    def is_student(self):
        return False

    @property
    def is_teacher(self):
        return False

    @property
    def is_admin_user(self):
        return False

    def get_full_name(self):
        return ''

    def get_short_name(self):
        return ''

    def __str__(self):
        return 'AnonymousUser'

    def __eq__(self, other):
        return isinstance(other, self.__class__)

    def __hash__(self):
        return 1


def get_user_from_request(request):
    """Retrieves user instance from active session."""
    if not hasattr(request, '_cached_user'):
        user_id = request.session.get(SESSION_KEY)
        if user_id:
            try:
                user = User.objects.filter(pk=user_id, is_active=True).first()
                request._cached_user = user if user else AnonymousUser()
            except Exception:
                request._cached_user = AnonymousUser()
        else:
            request._cached_user = AnonymousUser()
    return request._cached_user


def login_user(request, user):
    """Authenticates and starts session for given user."""
    request.session[SESSION_KEY] = str(user.pk)
    request.session.modified = True
    request._cached_user = user


def logout_user(request):
    """Flushes session and logs out user."""
    request.session.flush()
    request._cached_user = AnonymousUser()


class AuthenticationMiddleware:
    """Populates request.user on every incoming HTTP request."""
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request.user = SimpleLazyObject(lambda: get_user_from_request(request))
        return self.get_response(request)


class RoleSecurityMiddleware:
    """
    Server-side role authorization and session integrity middleware.
    Prevents URL tampering and ensures only authorized roles access role-specific paths.
    """
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        path = request.path

        # Protect administrative paths
        if path.startswith('/admin-dashboard/') or path.startswith('/administration/') or '/administration/' in path:
            if not request.user.is_authenticated:
                messages.warning(request, "Please log in with administrative credentials.")
                return redirect(f"{reverse('accounts:login')}?next={path}")
            if not (getattr(request.user, 'role', '') == 'admin' or getattr(request.user, 'is_superuser', False)):
                messages.error(request, "Access denied. Administrator privileges required.")
                return redirect('core:unauthorized')

        # Protect faculty paths
        elif path.startswith('/teacher-dashboard/') or path.startswith('/faculty/') or '/faculty/' in path:
            if not request.user.is_authenticated:
                messages.warning(request, "Please log in with faculty credentials.")
                return redirect(f"{reverse('accounts:login')}?next={path}")
            if getattr(request.user, 'role', '') != 'teacher':
                messages.error(request, "Access denied. Faculty credentials required.")
                return redirect('core:unauthorized')

        # Protect student dashboard path
        elif path.startswith('/student-dashboard/'):
            if not request.user.is_authenticated:
                messages.warning(request, "Please log in to access your student dashboard.")
                return redirect(f"{reverse('accounts:login')}?next={path}")
            if getattr(request.user, 'role', '') != 'student':
                messages.error(request, "Access denied. Student portal access only.")
                return redirect('core:unauthorized')

        # Initialize session tracking for viewed questions to prevent duplicate view counts
        if 'viewed_questions' not in request.session:
            request.session['viewed_questions'] = []

        response = self.get_response(request)
        return response
