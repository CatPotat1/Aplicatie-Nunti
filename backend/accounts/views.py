from django.contrib.auth import authenticate, login, logout
from django.middleware.csrf import get_token
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from .serializers import AdminUserSerializer, LoginSerializer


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
