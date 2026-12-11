from functools import wraps
from django.shortcuts import redirect
from django.contrib import messages
from django.core.exceptions import PermissionDenied


def role_required(allowed_roles):
    """Decorator to enforce role-based access control at the view level."""
    if isinstance(allowed_roles, str):
        allowed_roles = [allowed_roles]

    def decorator(view_func):
        @wraps(view_func)
        def _wrapped_view(request, *args, **kwargs):
            if not request.user.is_authenticated:
                messages.warning(request, "Please log in to access this university resource.")
                return redirect('accounts:login')

            user_role = getattr(request.user, 'role', None)
            is_super = getattr(request.user, 'is_superuser', False)

            if is_super or user_role in allowed_roles:
                return view_func(request, *args, **kwargs)

            # Unauthorized role access
            messages.error(request, "You do not have the required permissions to access this page.")
            return redirect('core:unauthorized')
        return _wrapped_view
    return decorator


def admin_required(view_func):
    """Restricts view to University Administrators."""
    return role_required(['admin'])(view_func)


def teacher_required(view_func):
    """Restricts view to Faculty / Teachers."""
    return role_required(['teacher'])(view_func)


def student_required(view_func):
    """Restricts view to Enrolled Students."""
    return role_required(['student'])(view_func)


def faculty_or_admin_required(view_func):
    """Restricts view to Faculty or Administrators (e.g., content verification)."""
    return role_required(['teacher', 'admin'])(view_func)


def anonymous_required(view_func):
    """Prevents already-authenticated users from re-visiting the login screen."""
    @wraps(view_func)
    def _wrapped_view(request, *args, **kwargs):
        if request.user.is_authenticated:
            return redirect('accounts:role_redirect')
        return view_func(request, *args, **kwargs)
    return _wrapped_view
