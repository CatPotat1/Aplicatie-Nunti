from django.urls import path

from .views import (
    CsrfView,
    LoginView,
    LogoutView,
    MeView,
    PasswordChangeView,
    PhotographerBillingView,
    PhotographerDetailView,
    PhotographerListCreateView,
    PhotographerPasswordResetView,
    ThemeView,
)

app_name = "accounts"

urlpatterns = [
    path("csrf/", CsrfView.as_view(), name="csrf"),
    path("login/", LoginView.as_view(), name="login"),
    path("logout/", LogoutView.as_view(), name="logout"),
    path("me/", MeView.as_view(), name="me"),
    path("password/", PasswordChangeView.as_view(), name="password-change"),
    path("theme/", ThemeView.as_view(), name="theme"),
    path("photographers/", PhotographerListCreateView.as_view(), name="photographer-list"),
    path("photographers/<int:user_id>/", PhotographerDetailView.as_view(), name="photographer-detail"),
    path(
        "photographers/<int:user_id>/billing/",
        PhotographerBillingView.as_view(),
        name="photographer-billing",
    ),
    path(
        "photographers/<int:user_id>/password/",
        PhotographerPasswordResetView.as_view(),
        name="photographer-password-reset",
    ),
]
