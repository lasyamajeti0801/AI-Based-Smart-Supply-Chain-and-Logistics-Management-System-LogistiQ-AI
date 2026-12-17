"""Authentication API views for registration, login, and profile retrieval."""

from drf_spectacular.utils import extend_schema
from organizations.mixins import TenantScopedMixin
from rest_framework import permissions, serializers, status, viewsets
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from accounts.models import User, UserRole
from accounts.permissions import IsOrgAdminOrSuperAdmin, get_role_capabilities
from accounts.serializers import LoginSerializer, RegisterSerializer, UserProfileSerializer
from accounts.tokens import LogistiQTokenObtainPairSerializer


def _token_pair_for_user(user) -> dict[str, str]:
    refresh = LogistiQTokenObtainPairSerializer.get_token(user)
    return {
        "access": str(refresh.access_token),
        "refresh": str(refresh),
    }


class RegisterView(APIView):
    permission_classes = [permissions.AllowAny]

    @extend_schema(request=RegisterSerializer, responses={201: UserProfileSerializer})
    def post(self, request: Request) -> Response:
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        return Response(
            {
                "user": UserProfileSerializer(user).data,
                "tokens": _token_pair_for_user(user),
            },
            status=status.HTTP_201_CREATED,
        )


class LoginView(APIView):
    permission_classes = [permissions.AllowAny]

    @extend_schema(request=LoginSerializer, responses={200: UserProfileSerializer})
    def post(self, request: Request) -> Response:
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data["user"]
        return Response(
            {
                "user": UserProfileSerializer(user).data,
                "tokens": _token_pair_for_user(user),
            },
            status=status.HTTP_200_OK,
        )


class MeView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(responses={200: UserProfileSerializer})
    def get(self, request: Request) -> Response:
        return Response(UserProfileSerializer(request.user).data)


class LogoutSerializer(serializers.Serializer):
    refresh = serializers.CharField()


class LogoutView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(request=LogoutSerializer, responses={200: dict})
    def post(self, request: Request) -> Response:
        serializer = LogoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            token = RefreshToken(serializer.validated_data["refresh"])
            token.blacklist()
        except TokenError:
            return Response(
                {"detail": "Invalid or expired refresh token."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response({"detail": "Successfully logged out."})


class PermissionsSummaryView(APIView):
    """Return the authenticated user's role and resolved capability set."""

    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        return Response(
            {
                "role": request.user.role,
                "organization_id": str(request.user.organization_id)
                if request.user.organization_id
                else None,
                "capabilities": get_role_capabilities(request.user.role),
            }
        )


class OrgUserCreateSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=8)

    class Meta:
        model = User
        fields = ("id", "email", "full_name", "phone", "role", "password", "is_active")
        read_only_fields = ("id",)

    def validate_role(self, value: str) -> str:
        request = self.context.get("request")
        if value == UserRole.SUPER_ADMIN and request and request.user.role != UserRole.SUPER_ADMIN:
            raise serializers.ValidationError("Only Super Admins can assign SUPER_ADMIN role.")
        return value

    def create(self, validated_data: dict) -> User:
        password = validated_data.pop("password")
        return User.objects.create_user(password=password, **validated_data)


class UserManagementViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    """Manage organization users (Org Admin and Super Admin only)."""

    queryset = User.objects.select_related("organization").all()
    permission_classes = [permissions.IsAuthenticated, IsOrgAdminOrSuperAdmin]

    def get_serializer_class(self):
        if self.action in {"create", "update", "partial_update"}:
            return OrgUserCreateSerializer
        return UserProfileSerializer
