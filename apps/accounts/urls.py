from django.urls import path

from . import views

urlpatterns = [
    path("health/", views.HealthView.as_view(), name="health"),
    # Authentication
    path("auth/csrf/", views.CsrfView.as_view(), name="csrf"),
    path("auth/session/", views.SessionView.as_view(), name="session"),
    path("auth/register/", views.RegisterView.as_view(), name="register"),
    path("auth/login/", views.LoginView.as_view(), name="login"),
    path("auth/logout/", views.LogoutView.as_view(), name="logout"),
    path("auth/code/verify/", views.VerifyCodeView.as_view(), name="code-verify"),
    path("auth/code/resend/", views.ResendCodeView.as_view(), name="code-resend"),
    path("auth/code/cancel/", views.CancelCodeView.as_view(), name="code-cancel"),
    path("auth/google/config/", views.GoogleConfigView.as_view(), name="google-config"),
    path("auth/google/", views.GoogleSignInView.as_view(), name="google-sign-in"),
    path("auth/google/signup/", views.GoogleSignupView.as_view(), name="google-signup"),
    path("auth/password/change/", views.PasswordChangeView.as_view(), name="password-change"),
    path("auth/password/reset/", views.PasswordResetRequestView.as_view(), name="password-reset"),
    path("auth/password/reset/confirm/", views.PasswordResetConfirmView.as_view(), name="password-reset-confirm"),
    # Account
    path("accounts/profile/", views.ProfileView.as_view(), name="profile"),
]
