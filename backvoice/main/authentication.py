from rest_framework.authentication import BaseAuthentication
from rest_framework.exceptions import AuthenticationFailed

from .models import UserToken


class UnespVoiceTokenAuthentication(BaseAuthentication):
    """Token authentication supporting `Authorization: Token <key>` and `Bearer <key>`."""

    def authenticate(self, request):
        auth_header = request.headers.get("Authorization", "").strip()
        if not auth_header:
            return None

        parts = auth_header.split()
        if len(parts) != 2 or parts[0].lower() not in {"token", "bearer"}:
            return None

        key = parts[1].strip()
        try:
            token = UserToken.objects.select_related("user", "user__org").get(key=key)
        except UserToken.DoesNotExist as exc:
            raise AuthenticationFailed("Invalid or expired authentication token.") from exc

        return (token.user, token)
