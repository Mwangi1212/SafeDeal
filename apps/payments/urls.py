from django.urls import path

from . import views

urlpatterns = [
    path("transactions/<str:reference>/pay/", views.StartPaymentView.as_view(), name="deal-pay"),
    path("transactions/<str:reference>/pay-from-wallet/", views.PayFromWalletView.as_view(), name="deal-pay-wallet"),
    path("payments/<uuid:pk>/", views.PaymentStatusView.as_view(), name="payment-status"),
    path("payments/<uuid:pk>/simulate/", views.SimulatePaymentView.as_view(), name="payment-simulate"),
    path("payments/<uuid:pk>/reverse/", views.ReversePaymentView.as_view(), name="payment-reverse"),
    path("payments/callbacks/<str:secret>/stk/", views.StkCallbackView.as_view(), name="mpesa-stk-callback"),
    path("payments/callbacks/<str:secret>/b2c/result/", views.B2cResultView.as_view(), name="mpesa-b2c-result"),
    path("payments/callbacks/<str:secret>/b2c/timeout/", views.B2cTimeoutView.as_view(), name="mpesa-b2c-timeout"),
    path("payments/callbacks/<str:secret>/reversal/result/", views.ReversalResultView.as_view(),
         name="mpesa-reversal-result"),
    path("payments/callbacks/<str:secret>/reversal/timeout/", views.ReversalTimeoutView.as_view(),
         name="mpesa-reversal-timeout"),
]
