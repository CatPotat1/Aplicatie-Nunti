from django.conf import settings
from rest_framework import serializers

from .models import AdminUser

# Long enough for any passphrase, short enough that a pasted blob can't be used
# to hammer the hasher. No strength rules — see AUTH_PASSWORD_VALIDATORS.
PASSWORD_MAX_LENGTH = 128


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, trim_whitespace=False)


def billing_payload(user):
    """Everything the UI needs to answer "can I start a gallery, and if not,
    why not" — sent both with the account and with the 402 that blocks a
    create, so the paywall page never has to guess."""
    return {
        "status": user.billing_status,
        "wedding_credits": user.wedding_credits,
        "subscription_until": (
            user.subscription_until.isoformat() if user.subscription_until else None
        ),
        "subscription_active": user.subscription_active,
        "can_create_wedding": user.can_create_wedding,
        "contact_email": settings.BILLING_CONTACT_EMAIL,
    }


class AdminUserSerializer(serializers.ModelSerializer):
    weddings_count = serializers.IntegerField(read_only=True)
    billing = serializers.SerializerMethodField()

    class Meta:
        model = AdminUser
        fields = [
            "id", "email", "full_name", "role", "is_active", "date_joined",
            "weddings_count", "billing", "theme",
        ]
        read_only_fields = ["id", "date_joined", "theme"]

    def get_billing(self, obj):
        return billing_payload(obj)


class PhotographerCreateSerializer(serializers.ModelSerializer):
    password = serializers.CharField(
        write_only=True, trim_whitespace=False, max_length=PASSWORD_MAX_LENGTH
    )

    class Meta:
        model = AdminUser
        fields = ["id", "email", "full_name", "password"]

    def validate_email(self, value):
        value = AdminUser.objects.normalize_email(value)
        if AdminUser.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError("Există deja un cont cu acest email.")
        return value

    def create(self, validated_data):
        return AdminUser.objects.create_user(
            email=validated_data["email"],
            password=validated_data["password"],
            full_name=validated_data.get("full_name", ""),
            role=AdminUser.ROLE_PHOTOGRAPHER,
        )


class PasswordChangeSerializer(serializers.Serializer):
    current_password = serializers.CharField(write_only=True, trim_whitespace=False)
    new_password = serializers.CharField(
        write_only=True, trim_whitespace=False, max_length=PASSWORD_MAX_LENGTH
    )

    def validate_current_password(self, value):
        if not self.context["request"].user.check_password(value):
            raise serializers.ValidationError("Parola actuală este greșită.")
        return value


class ThemeSerializer(serializers.Serializer):
    theme = serializers.ChoiceField(choices=AdminUser.THEME_CHOICES)


class BillingGrantSerializer(serializers.Serializer):
    """The administrator's controls over one photographer's access.

    Every field is optional and they compose: `wedding_credits` and
    `subscription_until` set a value outright, `add_credits` and `add_months`
    are the one-click grants used after a payment lands. Setting comes first,
    so "put it back to 0 and give 1" in a single call does what it reads like.
    """

    wedding_credits = serializers.IntegerField(required=False, min_value=0, max_value=10000)
    add_credits = serializers.IntegerField(required=False, min_value=-10000, max_value=10000)
    subscription_until = serializers.DateField(required=False, allow_null=True)
    add_months = serializers.IntegerField(required=False, min_value=1, max_value=120)

    def validate(self, attrs):
        if not attrs:
            raise serializers.ValidationError("Nu ai trimis nicio modificare.")
        return attrs


class PasswordResetSerializer(serializers.Serializer):
    """Used by the owner to set a photographer's password without knowing the
    old one — for when someone forgets theirs."""

    new_password = serializers.CharField(
        write_only=True, trim_whitespace=False, max_length=PASSWORD_MAX_LENGTH
    )


