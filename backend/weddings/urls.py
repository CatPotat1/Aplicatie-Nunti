from django.urls import path

from . import views

app_name = "weddings"

urlpatterns = [
    # --- Admin ---
    path("admin/weddings/", views.WeddingListCreateView.as_view(), name="wedding-list"),
    path("admin/weddings/<int:wedding_id>/", views.WeddingDetailView.as_view(), name="wedding-detail"),
    path("admin/weddings/<int:wedding_id>/photos/", views.WeddingPhotosView.as_view(), name="wedding-photos"),
    path(
        "admin/weddings/<int:wedding_id>/photos/status/",
        views.WeddingPhotoStatusView.as_view(),
        name="wedding-photo-status",
    ),
    path(
        "admin/weddings/<int:wedding_id>/reviews/",
        views.WeddingReviewsView.as_view(),
        name="wedding-reviews",
    ),
    path("admin/reviews/<int:review_id>/", views.ReviewDetailView.as_view(), name="review-detail"),
    path(
        "admin/weddings/<int:wedding_id>/zip-imports/",
        views.WeddingZipImportsView.as_view(),
        name="wedding-zip-imports",
    ),
    path("admin/weddings/<int:wedding_id>/people/", views.WeddingPeopleView.as_view(), name="wedding-people"),
    path(
        "admin/weddings/<int:wedding_id>/people/reorder/",
        views.PeopleReorderView.as_view(),
        name="people-reorder",
    ),
    path(
        "admin/weddings/<int:wedding_id>/people/manual/",
        views.PersonManualCreateView.as_view(),
        name="person-manual-create",
    ),
    path("admin/people/<int:person_id>/", views.PersonDetailView.as_view(), name="person-detail"),
    path("admin/people/<int:person_id>/photos/", views.PersonPhotosView.as_view(), name="person-photos"),
    path("admin/weddings/<int:wedding_id>/folders/", views.WeddingFoldersView.as_view(), name="wedding-folders"),
    path(
        "admin/weddings/<int:wedding_id>/folders/reorder/",
        views.FoldersReorderView.as_view(),
        name="folders-reorder",
    ),
    path("admin/folders/<int:folder_id>/", views.FolderDetailView.as_view(), name="folder-detail"),
    path("admin/folders/<int:folder_id>/photos/", views.FolderPhotosView.as_view(), name="folder-photos"),
    path(
        "admin/folders/<int:folder_id>/photos/reorder/",
        views.FolderPhotosReorderView.as_view(),
        name="folder-photos-reorder",
    ),
    path(
        "admin/folders/<int:folder_id>/photos/<int:photo_id>/",
        views.FolderPhotoToggleView.as_view(),
        name="folder-photo-toggle",
    ),
    # --- Public ---
    path("public/weddings/<slug:slug>/", views.PublicWeddingDetailView.as_view(), name="public-wedding-detail"),
    path(
        "public/weddings/<slug:slug>/reviews/",
        views.PublicReviewCreateView.as_view(),
        name="public-review-create",
    ),
    path(
        "public/weddings/<slug:slug>/photos/",
        views.PublicWeddingPhotosView.as_view(),
        name="public-wedding-photos",
    ),
    path(
        "public/weddings/<slug:slug>/photos/zip/",
        views.PublicWeddingPhotosZipView.as_view(),
        name="public-wedding-photos-zip",
    ),
    path(
        "public/weddings/<slug:slug>/people/<int:person_id>/photos/",
        views.PublicPersonPhotosView.as_view(),
        name="public-person-photos",
    ),
    path(
        "public/weddings/<slug:slug>/people/<int:person_id>/photos/zip/",
        views.PublicPersonPhotosZipView.as_view(),
        name="public-person-photos-zip",
    ),
    path(
        "public/weddings/<slug:slug>/folders/<int:folder_id>/photos/",
        views.PublicFolderPhotosView.as_view(),
        name="public-folder-photos",
    ),
    path(
        "public/weddings/<slug:slug>/folders/<int:folder_id>/photos/zip/",
        views.PublicFolderPhotosZipView.as_view(),
        name="public-folder-photos-zip",
    ),
]
