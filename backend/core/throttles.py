from rest_framework.throttling import SimpleRateThrottle


class _IPThrottle(SimpleRateThrottle):
    def get_cache_key(self, request, view):
        return self.cache_format % {"scope": self.scope, "ident": self.get_ident(request)}


class LoginThrottle(_IPThrottle):
    scope = "login"


class OTPThrottle(_IPThrottle):
    scope = "otp"


class OnboardingThrottle(_IPThrottle):
    scope = "onboarding"


class PublicThrottle(_IPThrottle):
    scope = "public"


class BridgeThrottle(_IPThrottle):
    scope = "bridge"
