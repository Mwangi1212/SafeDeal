"""
Serializers validate incoming JSON and shape outgoing JSON.

They never trust the client: fields like is_staff, email-on-update or
date_joined are read-only, so a user cannot grant themselves privileges by
adding extra keys to a request.
"""
from django.contrib.auth import get_user_model, password_validation
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from .phone import normalize_phone

User = get_user_model()

# The roles a person can pick. "" (not chosen yet) is a database state, never a choice.
ROLE_CHOICES = User.Role.choices


def clean_phone(value, *, exclude_user=None):
    """Normalise to E.164 and make sure no other account uses the number.

    The duplicate check runs on the normalised number, so "0712 345 678" and
    "+254712345678" count as the same phone. The database's unique rule backs
    this up if two sign-ups race each other.
    """
    try:
        phone = normalize_phone(value)
    except DjangoValidationError as exc:
        raise serializers.ValidationError(exc.messages)
    taken = User.objects.filter(phone_number=phone)
    if exclude_user is not None:
        taken = taken.exclude(pk=exclude_user.pk)
    if taken.exists():
        raise serializers.ValidationError("An account with this phone number already exists.")
    return phone


class UserSerializer(serializers.ModelSerializer):
    """The signed-in user's account, as returned to the frontend."""

    full_name = serializers.CharField(source="get_full_name", read_only=True)
    role_label = serializers.CharField(source="get_role_display", read_only=True)
    # Can open the admin (superusers only, see config/urls.py).
    is_admin = serializers.BooleanField(source="is_superuser", read_only=True)

    class Meta:
        model = User
        fields = [
            "id", "email", "first_name", "last_name", "full_name", "phone_number",
            "role", "role_label", "date_joined", "last_login", "is_admin",
        ]
        read_only_fields = fields


class RegisterSerializer(serializers.Serializer):
    first_name = serializers.CharField(max_length=150, trim_whitespace=True)
    last_name = serializers.CharField(max_length=150, trim_whitespace=True)
    email = serializers.EmailField()
    # Mandatory: used to identify the account and, later, for SMS codes.
    phone_number = serializers.CharField(max_length=30, error_messages={
        "required": "Enter your phone number.", "blank": "Enter your phone number.",
    })
    role = serializers.ChoiceField(choices=ROLE_CHOICES, error_messages={
        "required": "Choose how you will use SafeDeal.",
        "invalid_choice": "Choose buyer, seller or agent.",
    })
    password = serializers.CharField(write_only=True, trim_whitespace=False)
    password_confirm = serializers.CharField(write_only=True, trim_whitespace=False)
    # The code from an invite or deal link the person arrived through (optional).
    referral_code = serializers.CharField(max_length=12, required=False, allow_blank=True)

    def validate_phone_number(self, value):
        return clean_phone(value)

    def validate_email(self, value):
        email = value.strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise serializers.ValidationError("An account with this email already exists.")
        return email

    def validate(self, attrs):
        if attrs["password"] != attrs["password_confirm"]:
            raise serializers.ValidationError({"password_confirm": "Passwords do not match."})
        # Run Django's password validators (length, common passwords, similarity
        # to the user's own name/email) against an unsaved user instance.
        candidate = User(email=attrs["email"], first_name=attrs["first_name"], last_name=attrs["last_name"])
        try:
            password_validation.validate_password(attrs["password"], user=candidate)
        except DjangoValidationError as exc:
            raise serializers.ValidationError({"password": list(exc.messages)})
        return attrs


class GoogleCredentialSerializer(serializers.Serializer):
    credential = serializers.CharField(max_length=4096, error_messages={
        "required": "Google did not send a sign-in token. Please try again.",
        "blank": "Google did not send a sign-in token. Please try again.",
    })


class GoogleSignupSerializer(serializers.Serializer):
    """What a new Google user adds: Google gives us neither role nor phone."""

    first_name = serializers.CharField(max_length=150, trim_whitespace=True)
    last_name = serializers.CharField(max_length=150, trim_whitespace=True)
    phone_number = serializers.CharField(max_length=30, error_messages={
        "required": "Enter your phone number.", "blank": "Enter your phone number.",
    })
    role = serializers.ChoiceField(choices=ROLE_CHOICES, error_messages={
        "required": "Choose how you will use SafeDeal.",
        "invalid_choice": "Choose buyer, seller or agent.",
    })

    def validate_phone_number(self, value):
        return clean_phone(value)


class CodeSerializer(serializers.Serializer):
    """The 6-digit emailed code. Spaces are allowed ("123 456")."""

    code = serializers.CharField(max_length=12, trim_whitespace=True, error_messages={
        "required": "Enter the 6-digit code.", "blank": "Enter the 6-digit code.",
    })


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, trim_whitespace=False)

    def validate_email(self, value):
        return value.strip().lower()


class ProfileUpdateSerializer(serializers.ModelSerializer):
    """Fields a user may change about themselves. Email changes need a
    verification flow, so email is deliberately not editable yet.

    The role can be set here only while it is still empty (accounts from
    before roles existed). Once chosen it is fixed: changes go through a
    reviewed request, never through this endpoint."""

    phone_number = serializers.CharField(max_length=30, error_messages={"blank": "Enter your phone number."})
    role = serializers.ChoiceField(choices=ROLE_CHOICES, error_messages={
        "invalid_choice": "Choose buyer, seller or agent.",
    })

    class Meta:
        model = User
        fields = ["first_name", "last_name", "phone_number", "role"]
        extra_kwargs = {
            "first_name": {"required": True, "allow_blank": False},
            "last_name": {"required": True, "allow_blank": False},
        }

    def validate_phone_number(self, value):
        return clean_phone(value, exclude_user=self.instance)

    def validate_role(self, value):
        if self.instance.role and value != self.instance.role:
            raise serializers.ValidationError(
                "Your role is already set. Contact support if it needs to change."
            )
        return value


class PasswordChangeSerializer(serializers.Serializer):
    current_password = serializers.CharField(write_only=True, trim_whitespace=False)
    new_password = serializers.CharField(write_only=True, trim_whitespace=False)

    def validate_current_password(self, value):
        if not self.context["request"].user.check_password(value):
            raise serializers.ValidationError("Your current password is incorrect.")
        return value

    def validate(self, attrs):
        user = self.context["request"].user
        if attrs["current_password"] == attrs["new_password"]:
            raise serializers.ValidationError({"new_password": "Choose a password different from your current one."})
        try:
            password_validation.validate_password(attrs["new_password"], user=user)
        except DjangoValidationError as exc:
            raise serializers.ValidationError({"new_password": list(exc.messages)})
        return attrs


class PasswordResetRequestSerializer(serializers.Serializer):
    email = serializers.EmailField()

    def validate_email(self, value):
        return value.strip().lower()


class PasswordResetConfirmSerializer(serializers.Serializer):
    uid = serializers.CharField()
    token = serializers.CharField()
    new_password = serializers.CharField(write_only=True, trim_whitespace=False)
