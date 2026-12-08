def permissions(request):
    """`can_edit` in every template: only the admin may add or change data."""
    user = getattr(request, 'user', None)
    return {'can_edit': bool(user and user.is_authenticated and user.is_superuser)}
