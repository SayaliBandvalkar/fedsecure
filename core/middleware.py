from django.conf import settings
from django.http import Http404
from django.shortcuts import redirect
from django.urls import reverse
from django.utils.cache import add_never_cache_headers


class AdminOnlyAndNoCacheMiddleware:
    """
    1. Hides the admin panel: anyone who is not the website admin (superuser)
       gets "Page not found" for every /admin/ page. The old admin login
       address (/admin/login/) just sends visitors to the one login page (/login/).
    2. Tells the browser never to keep a copy of the app's pages, so after
       logging out the Back button cannot show the dashboard again.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        admin_root = reverse('admin:index')          # e.g. "/admin/"
        if request.path.startswith(admin_root):
            user = request.user
            is_admin = user.is_active and user.is_superuser
            on_admin_login = request.path == reverse('admin:login')
            if on_admin_login and user.is_anonymous:
                # One login page for everyone: send the old admin login address there.
                return redirect(settings.LOGIN_URL)
            if not is_admin:
                raise Http404()

        response = self.get_response(request)

        # Static files (CSS / JS / images) may be cached; pages may not.
        static_url = settings.STATIC_URL or '/static/'
        if not request.path.startswith(static_url):
            add_never_cache_headers(response)
        return response
