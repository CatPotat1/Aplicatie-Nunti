from rest_framework import serializers

from .models import Folder, Person, Photo, Wedding, ZipImportJob


def media_url(request, field_file):
    if not field_file:
        return None
    try:
        url = field_file.url
    except ValueError:
        return None
    return request.build_absolute_uri(url) if request is not None else url


class WeddingSerializer(serializers.ModelSerializer):
    photos_count = serializers.IntegerField(read_only=True)
    people_count = serializers.IntegerField(read_only=True)
    cover_photo_url = serializers.SerializerMethodField()
    public_path = serializers.SerializerMethodField()

    class Meta:
        model = Wedding
        fields = [
            "id", "slug", "title", "photographer_name", "photographer_url",
            "wedding_date", "cover_photo", "cover_photo_url", "public_path",
            "created_at", "photos_count", "people_count",
        ]
        read_only_fields = ["id", "slug", "created_at"]

    def get_cover_photo_url(self, obj):
        request = self.context.get("request")
        if obj.cover_photo_id:
            return media_url(request, obj.cover_photo.thumbnail or obj.cover_photo.image)
        first = obj.photos.first()
        if first:
            return media_url(request, first.thumbnail or first.image)
        return None

    def get_public_path(self, obj):
        return f"/nunta/{obj.slug}"

    def validate_cover_photo(self, value):
        if value is not None and self.instance is not None and value.wedding_id != self.instance.id:
            raise serializers.ValidationError("Poza de copertă trebuie să facă parte din această nuntă.")
        return value


class PhotoSerializer(serializers.ModelSerializer):
    image_url = serializers.SerializerMethodField()
    thumbnail_url = serializers.SerializerMethodField()
    folder_ids = serializers.SerializerMethodField()

    class Meta:
        model = Photo
        fields = [
            "id", "wedding", "image_url", "thumbnail_url", "width", "height",
            "processing_status", "processing_error", "uploaded_at", "folder_ids",
        ]

    def get_image_url(self, obj):
        return media_url(self.context.get("request"), obj.image)

    def get_thumbnail_url(self, obj):
        return media_url(self.context.get("request"), obj.thumbnail or obj.image)

    def get_folder_ids(self, obj):
        return [f.id for f in obj.folders.all()]


class PersonSerializer(serializers.ModelSerializer):
    cover_image_url = serializers.SerializerMethodField()
    photos_count = serializers.SerializerMethodField()

    class Meta:
        model = Person
        fields = ["id", "wedding", "order", "is_manual", "cover_image_url", "photos_count"]

    def get_cover_image_url(self, obj):
        field = obj.cover_image_field()
        return media_url(self.context.get("request"), field) if field else None

    def get_photos_count(self, obj):
        return obj.person_photos.count()


class FolderSerializer(serializers.ModelSerializer):
    cover_photo_url = serializers.SerializerMethodField()
    photos_count = serializers.SerializerMethodField()

    class Meta:
        model = Folder
        fields = ["id", "wedding", "title", "order", "cover_photo", "cover_photo_url", "photos_count"]
        read_only_fields = ["id", "wedding"]

    def validate_cover_photo(self, value):
        if value is not None and self.instance is not None and value.wedding_id != self.instance.wedding_id:
            raise serializers.ValidationError("Poza de copertă trebuie să facă parte din această nuntă.")
        return value

    def get_cover_photo_url(self, obj):
        request = self.context.get("request")
        if obj.cover_photo_id:
            return media_url(request, obj.cover_photo.thumbnail or obj.cover_photo.image)
        first_fp = obj.folder_photos.select_related("photo").order_by("created_at", "id").first()
        if first_fp:
            photo = first_fp.photo
            return media_url(request, photo.thumbnail or photo.image)
        return None

    def get_photos_count(self, obj):
        return obj.folder_photos.count()


class ZipImportJobSerializer(serializers.ModelSerializer):
    class Meta:
        model = ZipImportJob
        fields = ["id", "original_filename", "status", "total_images", "processed_images", "error", "created_at"]
