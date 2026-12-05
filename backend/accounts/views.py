from django.contrib.auth import authenticate, login, logout, update_session_auth_hash
from django.db.models import Count
from django.http import Http404
from django.middleware.csrf import get_token
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from weddings.permissions import IsSuperAdmin

from .models import AdminUser
from .serializers import (
    AdminUserSerializer,
    BillingGrantSerializer,
    LoginSerializer,
    PasswordChangeSerializer,
    PasswordResetSerializer,
    PhotographerCreateSerializer,
    ThemeSerializer,
)


class CsrfView(APIView):
    """The SPA calls this once (e.g. on load of /login) to receive the
    csrftoken cookie before it POSTs credentials."""

    permission_classes = [permissions.AllowAny]

    def get(self, request):
        get_token(request)
        return Response({"detail": "ok"})


class LoginView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data["email"]
        password = serializer.validated_data["password"]

        # request is passed through so django-axes can track attempts per
        # IP/username and enforce the lockout configured in settings.
        user = authenticate(request=request, username=email, password=password)
        if user is None:
            return Response(
                {"detail": "Email sau parolă incorectă, sau prea multe încercări eșuate."},
                status=status.HTTP_401_UNAUTHORIZED,
            )
        if not user.is_active:
            return Response({"detail": "Cont dezactivat."}, status=status.HTTP_403_FORBIDDEN)

        login(request, user)
        return Response(AdminUserSerializer(user).data)


class LogoutView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        logout(request)
        return Response(status=status.HTTP_204_NO_CONTENT)


class MeView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        return Response(AdminUserSerializer(request.user).data)


class PasswordChangeView(APIView):
    """Anyone can change their own password, owner and photographer alike."""

    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        serializer = PasswordChangeSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)

        request.user.set_password(serializer.validated_data["new_password"])
        request.user.save(update_fields=["password"])
        # Changing the password rotates the session hash, which would log the
        # user out of the tab they're using right now.
        update_session_auth_hash(request, request.user)

        return Response({"detail": "Parola a fost schimbată."})


class ThemeView(APIView):
    """The panel's light/dark setting, saved on the account.

    Everyone sets their own — it's a preference, not a permission, so it takes
    the same shape as changing your own password rather than going through the
    administrator's account endpoints.
    """

    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        serializer = ThemeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        request.user.theme = serializer.validated_data["theme"]
        request.user.save(update_fields=["theme"])
        return Response(AdminUserSerializer(request.user).data)


def _accounts_qs():
    return AdminUser.objects.annotate(weddings_count=Count("weddings", distinct=True))


class PhotographerListCreateView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsSuperAdmin]

    def get(self, request):
        return Response(AdminUserSerializer(_accounts_qs(), many=True).data)

    def post(self, request):
        serializer = PhotographerCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        return Response(
            AdminUserSerializer(_accounts_qs().get(id=user.id)).data,
            status=status.HTTP_201_CREATED,
        )


class PhotographerDetailView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsSuperAdmin]

    def _get(self, user_id):
        user = _accounts_qs().filter(id=user_id).first()
        if user is None:
            raise Http404
        return user

    def patch(self, request, user_id):
        user = self._get(user_id)
        serializer = AdminUserSerializer(user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(AdminUserSerializer(self._get(user_id)).data)

    def delete(self, request, user_id):
        user = self._get(user_id)
        if user.id == request.user.id:
            return Response(
                {"detail": "Nu îți poți șterge propriul cont."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        # Wedding.owner is SET_NULL, so the galleries survive and fall back to
        # being visible only to the owner, who can reassign them.
        user.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class PhotographerBillingView(APIView):
    """Grants a photographer the right to create galleries.

    There is no payment provider wired in: the administrator collects the
    money however they already do and records the result here, either as
    credits (one gallery each) or as a subscription end date. Keeping it a
    single endpoint means the panel's four buttons — +1 nuntă, +1/6/12 luni,
    and the two "set exactly this" fields — all speak the same call.
    """

    permission_classes = [permissions.IsAuthenticated, IsSuperAdmin]

    def post(self, request, user_id):
        user = AdminUser.objects.filter(id=user_id).first()
        if user is None:
            raise Http404

        serializer = BillingGrantSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        if "wedding_credits" in data:
            user.wedding_credits = data["wedding_credits"]
        if "add_credits" in data:
            # Clamped: the field is a PositiveIntegerField, and "take one
            # back" from an account that has none should read as zero rather
            # than blow up.
            user.wedding_credits = max(0, user.wedding_credits + data["add_credits"])
        if "subscription_until" in data:
            user.subscription_until = data["subscription_until"]
        if "add_months" in data:
            user.extend_subscription(data["add_months"])

        user.save(update_fields=["wedding_credits", "subscription_until"])
        return Response(AdminUserSerializer(_accounts_qs().get(id=user.id)).data)


class PhotographerPasswordResetView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsSuperAdmin]

    def post(self, request, user_id):
        user = AdminUser.objects.filter(id=user_id).first()
        if user is None:
            raise Http404
        serializer = PasswordResetSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user.set_password(serializer.validated_data["new_password"])
        user.save(update_fields=["password"])
        return Response({"detail": "Parola a fost resetată."})
