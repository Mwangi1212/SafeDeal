from rest_framework import serializers

from .models import Account, Journal

# Accounts a user sees in their history, in plain words.
USER_ACCOUNTS = {
    Account.ESCROW: "Protected",
    Account.INCOMING: "Being allocated",
    Account.RELEASE_PENDING: "Pending release",
    Account.REFUND_PENDING: "Pending refund",
    Account.AVAILABLE: "Available",
    Account.WITHDRAWAL_PENDING: "Withdrawing",
}


class HistorySerializer(serializers.ModelSerializer):
    """One ledger journal as the signed-in user sees it: what happened, and
    how it changed each of their own buckets."""

    label = serializers.CharField(source="get_kind_display")
    deal = serializers.SerializerMethodField()
    changes = serializers.SerializerMethodField()

    class Meta:
        model = Journal
        fields = ["id", "kind", "label", "memo", "deal", "changes", "created_at"]

    def get_deal(self, journal):
        deal = journal.transaction
        return {"reference": deal.reference, "title": deal.title} if deal else None

    def get_changes(self, journal):
        user = self.context["request"].user
        changes = {}
        for entry in journal.entries.all():  # prefetched
            if entry.user_id == user.pk and entry.account in USER_ACCOUNTS:
                changes[entry.account] = changes.get(entry.account, 0) + entry.amount
        return [
            {"account": account, "label": USER_ACCOUNTS[account], "amount": f"{amount:.2f}"}
            for account, amount in changes.items() if amount
        ]
