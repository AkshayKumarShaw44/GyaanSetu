def auth_user(request):
    """
    Context processor providing 'user' variable to all templates,
    matching Django's standard auth context processor behavior.
    """
    user = getattr(request, 'user', None)
    return {
        'user': user,
    }
