from django.urls import path

from . import views

urlpatterns = [
    path("wallet/", views.WalletView.as_view(), name="wallet"),
    path("wallet/history/", views.HistoryView.as_view(), name="wallet-history"),
    path("wallet/deposit/", views.DepositView.as_view(), name="wallet-deposit"),
    path("wallet/withdraw/", views.WithdrawView.as_view(), name="wallet-withdraw"),
]
