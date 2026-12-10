"""In-app notifications: "the buyer accepted your deal", "your payment is
secured", "a dispute was opened". One row per person per event.

Other apps never create rows directly: they call services.notify(), so the
wording rules (short title, optional body, an in-app link) stay in one place.
"""
from django.conf import settings
from django.db import models


class Notification(models.Model):
    class Kind(models.TextChoices):
        DEAL = "deal", "Transaction"
        DISPUTE = "dispute", "Dispute"
        WALLET = "wallet", "Wallet"
        ACCOUNT = "account", "Account"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications")
    kind = models.CharField(max_length=10, choices=Kind.choices)
    title = models.CharField(max_length=140)
    body = models.CharField(max_length=500, blank=True)
    # A path inside the app ("/transactions/SD-ABC"), never an outside URL.
    link = models.CharField(max_length=200, blank=True)
    read_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-pk"]
        indexes = [models.Index(fields=["user", "read_at"], name="notification_unread_idx")]

    def __str__(self):
        return f"{self.user} · {self.title}"

    @property
    def is_read(self):
        return self.read_at is not None


class EmailLog(models.Model):
    """One row per email SafeDeal sends about a deal. The unique constraint
    stops the same email (kind) going to the same address twice for one
    deal, however many times the code that triggers it runs."""

    kind = models.CharField(max_length=30)
    transaction = models.ForeignKey(
        "transactions.Transaction", on_delete=models.CASCADE, related_name="email_logs",
    )
    to = models.EmailField()
    sent = models.BooleanField(default=False)
    error = models.CharField(max_length=300, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["kind", "transaction", "to"], name="one_email_per_kind_deal_address"),
        ]

    def __str__(self):
        return f"{self.kind} · {self.transaction_id} · {self.to}"
