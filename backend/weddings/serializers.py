from rest_framework import serializers

from .models import Folder, Person, Photo, Review, Wedding, ZipImportJob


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
    owner_name = serializers.CharField(source="owner.display_name", read_only=True, default=None)

    class Meta:
        model = Wedding
        fields = [
            "id", "slug", "title", "photographer_name", "photographer_url",
            "wedding_date", "cover_photo", "cover_photo_url", "public_path",
            "owner", "owner_name",
            "landing_tab", "expires_at", "created_at", "photos_count", "people_count",
        ]
        read_only_fields = ["id", "slug", "created_at"]

    def validate_owner(self, value):
        """Reassigning a gallery is the owner's call alone — a photographer
        could otherwise hand their own gallery to someone else, or grab one."""
        self._require_superadmin("Doar administratorul poate schimba fotograful.")
        return value

    def validate_expires_at(self, value):
        """How long a gallery stays online is a commercial decision, so it sits
        with the studio owner rather than the photographer delivering it."""
        self._require_superadmin("Doar administratorul poate schimba data de expirare.")
        return value

    def _require_superadmin(self, message):
        request = self.context.get("request")
        if request and not getattr(request.user, "is_superadmin", False):
            raise serializers.ValidationError(message)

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
    # Which photo the displayed crop was taken from, so the admin UI can mark
    # it as selected in the person's photo grid.
    cover_photo_id = serializers.IntegerField(source="representative_face.photo_id", read_only=True)

    class Meta:
        model = Person
        fields = [
            "id", "wedding", "name", "order", "is_manual", "cover_image_url",
            "cover_photo_id", "representative_locked",
            "photos_count", "quality_score", "auto_hidden", "visibility",
        ]
        read_only_fields = [
            "id", "wedding", "is_manual", "quality_score", "auto_hidden",
            "representative_locked",
        ]

    def get_cover_image_url(self, obj):
        field = obj.cover_image_field()
        return media_url(self.context.get("request"), field) if field else None

    def get_photos_count(self, obj):
        # Prefer the annotation when the queryset provides it — falling back to
        # a per-object count would be an N+1 across a gallery full of people.
        annotated = getattr(obj, "photo_total", None)
        return annotated if annotated is not None else obj.person_photos.count()


class FolderSerializer(serializers.ModelSerializer):
    cover_photo_url = serializers.SerializerMethodField()
    photos_count = serializers.SerializerMethodField()

    class Meta:
        model = Folder
        fields = [
            "id", "wedding", "title", "kind", "order",
            "cover_photo", "cover_photo_url", "photos_count",
        ]
        read_only_fields = ["id", "wedding", "kind"]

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


class ReviewSerializer(serializers.ModelSerializer):
    class Meta:
        model = Review
        fields = ["id", "author_name", "social_url", "body", "created_at"]
        read_only_fields = ["id", "created_at"]

    def validate_author_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Spune-ne cum te cheamă.")
        return value

    def validate_body(self, value):
        value = value.strip()
        if len(value) < 10:
            raise serializers.ValidationError("Scrie câteva cuvinte în plus (minim 10 caractere).")
        return value


class ZipImportJobSerializer(serializers.ModelSerializer):
    class Meta:
        model = ZipImportJob
        fields = ["id", "original_filename", "status", "total_images", "processed_images", "error", "created_at"]
