"""
Authentication and profile API.

Security notes
--------------
* Login uses Django sessions. `login()` rotates the session key, which
  prevents session-fixation attacks.
* Signing in takes two steps: password, then a 6-digit code emailed to the
  account (see otp.py). Sign-up likewise ends with an emailed code, which
  proves the address. Nobody is signed in until a code has been accepted.
* DRF normally skips CSRF checks for anonymous requests. Login, register and
  password-reset are anonymous by nature, so they are wrapped in
  `csrf_protect` to stop other websites from submitting them on a user's
  behalf ("login CSRF").
* "Continue with Google" (google.py) signs in without the emailed code:
  Google has already checked the person. Staff accounts can't use it.
* Sensitive endpoints are rate-limited (see DEFAULT_THROTTLE_RATES).
* Error messages for login and password reset are deliberately generic, so
  they do not reveal which email addresses have accounts.
"""
from django.conf import settings
from django.contrib.auth import authenticate, login, logout, update_session_auth_hash
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect, ensure_csrf_cookie
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from . import google, otp, services
from .models import User
from .serializers import (
    CodeSerializer,
    GoogleCredentialSerializer,
    GoogleSignupSerializer,
    LoginSerializer,
    PasswordChangeSerializer,
    PasswordResetConfirmSerializer,
    PasswordResetRequestSerializer,
    ProfileUpdateSerializer,
    RegisterSerializer,
    UserSerializer,
)


class HealthView(APIView):
    """Lightweight check that the API is up."""

    permission_classes = [AllowAny]

    def get(self, request):
        return Response({"status": "ok", "service": "safedeal-api"})


@method_decorator(ensure_csrf_cookie, name="dispatch")
class CsrfView(APIView):
    """Sets the csrftoken cookie. The React app calls this once on start-up."""

    permission_classes = [AllowAny]

    def get(self, request):
        return Response({"detail": "CSRF cookie set."})


@method_decorator(ensure_csrf_cookie, name="dispatch")
class SessionView(APIView):
    """Who is signed in? Used by the React app on start-up.

    Always 200 (never 401) so a logged-out visitor is a normal answer, not an
    error.
    """

    permission_classes = [AllowAny]

    def get(self, request):
        if request.user.is_authenticated:
            return Response({"is_authenticated": True, "user": UserSerializer(request.user).data})
        # Halfway through sign-in/sign-up? Tell the code page what to show.
        pending = otp.get_pending(request)
        return Response({
            "is_authenticated": False,
            "user": None,
            "pending_verification": otp.describe_pending(pending) if pending else None,
        })


class AnonymousAuthView(APIView):
    """Base for anonymous auth endpoints: CSRF-protected and rate-limited."""

    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"

    @method_decorator(csrf_protect)
    def dispatch(self, request, *args, **kwargs):
        return super().dispatch(request, *args, **kwargs)


def code_error_response(error):
    """Turn an otp.CodeError into an API answer the frontend can show."""
    if isinstance(error, otp.EmailNotSent):
        code = status.HTTP_503_SERVICE_UNAVAILABLE
    elif isinstance(error, (otp.Locked, otp.ResendTooSoon, otp.TooManyRequests)):
        code = status.HTTP_429_TOO_MANY_REQUESTS
    else:
        code = status.HTTP_400_BAD_REQUEST
    body = {"detail": error.message}
    if error.retry_after:
        body["retry_after"] = error.retry_after
    return Response(body, status=code)


class RegisterView(AnonymousAuthView):
    """Create the account, then email a code to prove the address is theirs.

    The new user is NOT signed in here. They are signed in by VerifyCodeView
    once they type the code.
    """

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        user = services.register_user(
            email=data["email"],
            password=data["password"],
            first_name=data["first_name"],
            last_name=data["last_name"],
            phone_number=data["phone_number"],
            role=data["role"],
        )
        if data.get("referral_code"):
            # Who invited them. An unknown code is simply ignored.
            inviter = User.objects.filter(share_code=data["referral_code"], is_active=True).first()
            if inviter:
                User.objects.filter(pk=user.pk).update(referred_by=inviter)
        try:
            otp.issue_code(user, otp.Purpose.VERIFY_EMAIL)
        except otp.CodeError as error:
            # Could not email the code: undo the whole sign-up (the request
            # runs in one database transaction) so they can simply try again.
            transaction.set_rollback(True)
            return code_error_response(error)
        otp.start_pending(request, user, otp.Purpose.VERIFY_EMAIL)
        return Response(
            {"verification": otp.describe_pending(otp.Pending(user, otp.Purpose.VERIFY_EMAIL))},
            status=status.HTTP_201_CREATED,
        )


class LoginView(AnonymousAuthView):
    """Step 1 of 2: check the password, then email a sign-in code."""

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = authenticate(
            request,
            email=serializer.validated_data["email"],
            password=serializer.validated_data["password"],
        )
        if user is None:
            # Same message for "no such email", "wrong password" and "inactive".
            return Response(
                {"detail": "Invalid email or password."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        otp.start_pending(request, user, otp.Purpose.LOGIN)
        try:
            # Pressing "Log in" twice reuses the code already sent, if still valid.
            otp.issue_code(user, otp.Purpose.LOGIN, reuse_recent=True)
        except otp.CodeError as error:
            otp.clear_pending(request)
            return code_error_response(error)
        pending = otp.Pending(user, otp.Purpose.LOGIN)
        return Response({"otp_required": True, "verification": otp.describe_pending(pending)})


class PendingCodeView(AnonymousAuthView):
    """Base for the code endpoints: they act on the "halfway" session only."""

    throttle_scope = "otp"

    def no_pending(self):
        return Response(
            {"detail": "Your verification session has ended. Please log in again.", "code": "no_pending"},
            status=status.HTTP_400_BAD_REQUEST,
        )


class VerifyCodeView(PendingCodeView):
    """Step 2 of 2: accept the emailed code and sign the user in."""

    def post(self, request):
        pending = otp.get_pending(request)
        if pending is None:
            return self.no_pending()
        serializer = CodeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            otp.check_code(pending.user, pending.purpose, serializer.validated_data["code"])
        except otp.CodeError as error:
            if isinstance(error, otp.Locked):
                otp.clear_pending(request)
            return code_error_response(error)
        otp.clear_pending(request)
        login(request, pending.user, backend="django.contrib.auth.backends.ModelBackend")
        return Response({"user": UserSerializer(pending.user).data})


class ResendCodeView(PendingCodeView):
    def post(self, request):
        pending = otp.get_pending(request)
        if pending is None:
            return self.no_pending()
        try:
            otp.issue_code(pending.user, pending.purpose)
        except otp.CodeError as error:
            return code_error_response(error)
        return Response({
            "detail": "We have sent you a new code.",
            "verification": otp.describe_pending(pending),
        })


class CancelCodeView(PendingCodeView):
    """Abandon the halfway state (e.g. "use a different account")."""

    def post(self, request):
        otp.clear_pending(request)
        return Response(status=status.HTTP_204_NO_CONTENT)


# --- Continue with Google (see google.py) ------------------------------------

def google_profile_data(profile):
    return {"email": profile.email, "first_name": profile.first_name, "last_name": profile.last_name}


def sign_in(request, user):
    otp.clear_pending(request)
    google.clear_signup(request)
    login(request, user, backend="django.contrib.auth.backends.ModelBackend")
    return Response({"user": UserSerializer(user).data})


class GoogleConfigView(APIView):
    """The public client ID for Google's button, or null to hide the button."""

    permission_classes = [AllowAny]

    def get(self, request):
        return Response({"client_id": settings.GOOGLE_CLIENT_ID if google.is_enabled() else None})


class GoogleSignInView(AnonymousAuthView):
    """Check Google's token, then sign in (no emailed code) or start sign-up."""

    def post(self, request):
        serializer = GoogleCredentialSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            profile = google.verify_token(serializer.validated_data["credential"])
            user = google.find_or_link(profile)
        except google.GoogleAuthError as error:
            return Response({"detail": str(error)}, status=status.HTTP_400_BAD_REQUEST)
        if user is not None:
            return sign_in(request, user)
        otp.clear_pending(request)
        google.start_signup(request, profile)
        return Response({"needs_signup": True, "profile": google_profile_data(profile)})


class GoogleSignupView(AnonymousAuthView):
    """New Google users: GET shows what Google told us; POST adds role and
    phone, creates the account and signs them in."""

    def no_signup(self):
        return Response(
            {"detail": "Your Google sign-up has expired. Please continue with Google again.", "code": "no_pending"},
            status=status.HTTP_400_BAD_REQUEST,
        )

    def get(self, request):
        profile = google.get_signup(request)
        return Response({"profile": google_profile_data(profile)}) if profile else self.no_signup()

    def post(self, request):
        profile = google.get_signup(request)
        if profile is None:
            return self.no_signup()
        serializer = GoogleSignupSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            user = google.create_account(profile, **serializer.validated_data)
        except google.GoogleAuthError as error:
            return Response({"detail": str(error)}, status=status.HTTP_400_BAD_REQUEST)
        response = sign_in(request, user)
        response.status_code = status.HTTP_201_CREATED
        return response


class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        logout(request)  # deletes the session server-side
        return Response(status=status.HTTP_204_NO_CONTENT)


class ProfileView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(UserSerializer(request.user).data)

    def patch(self, request):
        serializer = ProfileUpdateSerializer(request.user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(UserSerializer(request.user).data)


class PasswordChangeView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"

    def post(self, request):
        serializer = PasswordChangeSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        request.user.set_password(serializer.validated_data["new_password"])
        request.user.save(update_fields=["password"])
        # Changing the password invalidates other sessions; keep this one.
        update_session_auth_hash(request, request.user)
        return Response({"detail": "Your password has been changed."})


class PasswordResetRequestView(AnonymousAuthView):
    throttle_scope = "password_reset"

    def post(self, request):
        serializer = PasswordResetRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        services.send_password_reset_email(serializer.validated_data["email"])
        # Same answer whether or not the account exists.
        return Response({
            "detail": "If an account exists for that email, we have sent a link to reset the password.",
        })


class PasswordResetConfirmView(AnonymousAuthView):
    def post(self, request):
        serializer = PasswordResetConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            services.reset_password(**serializer.validated_data)
        except services.InvalidResetLink:
            return Response(
                {"detail": "This reset link is invalid or has expired. Please request a new one."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        except DjangoValidationError as exc:
            return Response({"new_password": list(exc.messages)}, status=status.HTTP_400_BAD_REQUEST)
        return Response({"detail": "Your password has been reset. You can now log in."})
