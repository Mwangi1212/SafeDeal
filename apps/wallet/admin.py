"""The ledger, read-only for staff. Nothing here can be added, changed or
deleted: money records change only through apps/wallet/services.py."""
from django.contrib import admin

from .models import Journal, LedgerEntry


class EntryInline(admin.TabularInline):
    model = LedgerEntry
    fields = ["account", "user", "transaction", "amount"]
    readonly_fields = fields
    extra = 0
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Journal)
class JournalAdmin(admin.ModelAdmin):
    list_display = ["created_at", "kind", "transaction", "user", "memo"]
    list_filter = ["kind"]
    search_fields = ["transaction__reference", "memo", "entries__user__email"]
    readonly_fields = [f.name for f in Journal._meta.fields]
    inlines = [EntryInline]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(LedgerEntry)
class LedgerEntryAdmin(admin.ModelAdmin):
    list_display = ["journal", "account", "user", "transaction", "amount"]
    list_filter = ["account"]
    search_fields = ["user__email", "transaction__reference"]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
