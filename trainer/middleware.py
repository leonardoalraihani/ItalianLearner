from django.conf import settings
from django.contrib.auth.views import redirect_to_login
from django.shortcuts import redirect


class LoginRequiredMiddleware:
    """Require authentication for all pages except OIDC/static health paths."""

    def __init__(self, get_response):
        self.get_response = get_response
        self.exempt_prefixes = (
            "/oidc/",
            "/static/",
            "/auth/",
        )

    def __call__(self, request):
        path = request.path
        if any(path.startswith(prefix) for prefix in self.exempt_prefixes):
            return self.get_response(request)
        if request.user.is_authenticated:
            return self.get_response(request)
        return redirect_to_login(request.get_full_path(), login_url=settings.LOGIN_URL)
