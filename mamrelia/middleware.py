from django.conf import settings
from django.contrib.auth.models import User
from django.shortcuts import redirect
from django.utils import timezone
from django.utils.cache import add_never_cache_headers


def brand(request):
    return {"demo": settings.DEMO, "today": timezone.localdate()}


class PrivatePages:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        add_never_cache_headers(response)
        response["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        response["Content-Security-Policy"] = (
            "default-src 'self'; base-uri 'none'; script-src 'self'; "
            "style-src 'self'; object-src 'none'; frame-ancestors 'none'; form-action 'self'"
        )
        return response


class Access:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if not request.user.is_authenticated and request.path not in ("/anmelden/", "/einrichten/"):
            return redirect("login" if User.objects.exists() else "setup")
        return self.get_response(request)
