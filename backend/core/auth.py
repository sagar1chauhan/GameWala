from rest_framework.authentication import SessionAuthentication


class CsrfSessionAuthentication(SessionAuthentication):
    """Session auth (httpOnly cookie) that ALSO enforces CSRF for anonymous unsafe requests
    (login, OTP, onboarding, checkout). Webhooks / bridge views set `csrf_exempt_api = True`."""

    def authenticate(self, request):
        view = (getattr(request, "parser_context", None) or {}).get("view")
        exempt = getattr(view, "csrf_exempt_api", False)
        user = getattr(request._request, "user", None)
        if user and user.is_active and user.is_authenticated:
            if not exempt:
                self.enforce_csrf(request)
            return (user, None)
        if not exempt and request.method not in ("GET", "HEAD", "OPTIONS", "TRACE"):
            self.enforce_csrf(request)
        return None
