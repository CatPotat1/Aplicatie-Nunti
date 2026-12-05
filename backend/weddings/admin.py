from django.contrib import admin

from .models import (
    Face,
    Folder,
    FolderPhoto,
    Person,
    PersonPhoto,
    Photo,
    Review,
    Wedding,
    ZipImportJob,
)


class PhotoInline(admin.TabularInline):
    model = Photo
    extra = 0
    fields = ("image", "processing_status", "uploaded_at")
    readonly_fields = ("uploaded_at",)


@admin.register(Wedding)
class WeddingAdmin(admin.ModelAdmin):
    list_display = ("title", "slug", "photographer_name", "created_at")
    prepopulated_fields = {}
    readonly_fields = ("slug", "created_at")
    search_fields = ("title", "photographer_name", "slug")


@admin.register(Photo)
class PhotoAdmin(admin.ModelAdmin):
    list_display = ("id", "wedding", "processing_status", "uploaded_at")
    list_filter = ("processing_status", "wedding")


@admin.register(Face)
class FaceAdmin(admin.ModelAdmin):
    list_display = ("id", "wedding", "photo", "person", "detection_score")
    list_filter = ("wedding",)


@admin.register(Person)
class PersonAdmin(admin.ModelAdmin):
    list_display = ("id", "wedding", "order", "is_manual", "face_count")
    list_filter = ("wedding", "is_manual")


@admin.register(PersonPhoto)
class PersonPhotoAdmin(admin.ModelAdmin):
    list_display = ("id", "person", "photo", "added_manually")


@admin.register(Folder)
class FolderAdmin(admin.ModelAdmin):
    list_display = ("id", "wedding", "title", "order")
    list_filter = ("wedding",)


@admin.register(FolderPhoto)
class FolderPhotoAdmin(admin.ModelAdmin):
    list_display = ("id", "folder", "photo", "order")


@admin.register(ZipImportJob)
class ZipImportJobAdmin(admin.ModelAdmin):
    list_display = ("id", "wedding", "original_filename", "status", "processed_images", "total_images", "created_at")
    list_filter = ("status", "wedding")


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ("id", "wedding", "author_name", "created_at")
    list_filter = ("wedding",)
    search_fields = ("author_name", "body")
