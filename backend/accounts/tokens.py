"""Custom JWT serializers embedding tenant and role claims."""

from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from rest_framework_simplejwt.tokens import Token


class LogistiQTokenObtainPairSerializer(TokenObtainPairSerializer):
    """Add role, email, and organization_id claims to JWT payloads."""

    @classmethod
    def get_token(cls, user) -> Token:
        token = super().get_token(user)
        token["email"] = user.email
        token["full_name"] = user.full_name
        token["role"] = user.role
        token["organization_id"] = str(user.organization_id) if user.organization_id else None
        return token
