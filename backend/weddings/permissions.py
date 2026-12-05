"""Gallery-level access control.

Every admin endpoint resolves its objects through the helpers here instead of
looking them up by primary key directly. That distinction matters: a
photographer who guesses another studio's folder or person id must not be able
to read or edit it, and a plain `get_object_or_404(Folder, id=...)` would
happily hand it over.

Missing access is reported as 404 rather than 403 on purpose — a photographer
shouldn't be able to probe which ids exist in someone else's gallery.
"""

from django.http import Http404
from rest_framework import permissions

from .models import Folder, Person, Photo, Wedding


class IsSuperAdmin(permissions.BasePermission):
    """Owner-only endpoints, e.g. managing photographer accounts."""

    message = "Doar administratorul poate face asta."

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and getattr(request.user, "is_superadmin", False)
        )


def visible_weddings(user, queryset=None):
    """The galleries `user` is allowed to work with."""
    qs = Wedding.objects.all() if queryset is None else queryset
    if getattr(user, "is_superadmin", False):
        return qs
    return qs.filter(owner=user)


def _first_or_404(queryset):
    obj = queryset.first()
    if obj is None:
        raise Http404
    return obj


def get_wedding_or_404(user, wedding_id, queryset=None):
    return _first_or_404(visible_weddings(user, queryset).filter(id=wedding_id))


def get_folder_or_404(user, folder_id):
    allowed = visible_weddings(user).values("id")
    return _first_or_404(Folder.objects.filter(id=folder_id, wedding__in=allowed))


def get_person_or_404(user, person_id, queryset=None):
    qs = Person.objects.all() if queryset is None else queryset
    allowed = visible_weddings(user).values("id")
    return _first_or_404(qs.filter(id=person_id, wedding__in=allowed))


def get_photo_or_404(user, photo_id, wedding_id=None):
    allowed = visible_weddings(user).values("id")
    qs = Photo.objects.filter(id=photo_id, wedding__in=allowed)
    if wedding_id is not None:
        qs = qs.filter(wedding_id=wedding_id)
    return _first_or_404(qs)
