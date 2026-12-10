"""How the seller got the item to the buyer.

One Shipment per deal, created when the seller marks it dispatched. It is
the evidence both sides (and a dispute reviewer) rely on: how it was sent,
the courier and tracking number, and when it was dispatched and delivered.
"""
from django.conf import settings
from django.db import models


class Shipment(models.Model):
    class Method(models.TextChoices):
        COURIER = "courier", "Courier or parcel service"
        IN_PERSON = "in_person", "Handed over in person"
        DIGITAL = "digital", "Digital delivery or service"

    transaction = models.OneToOneField(
        "transactions.Transaction", on_delete=models.CASCADE, related_name="shipment",
    )
    method = models.CharField(max_length=10, choices=Method.choices)
    courier = models.CharField(max_length=80, blank=True)
    tracking_number = models.CharField(max_length=80, blank=True)
    note = models.CharField(max_length=500, blank=True)
    dispatched_at = models.DateTimeField(auto_now_add=True)
    delivered_at = models.DateTimeField(null=True, blank=True)
    delivered_marked_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+",
    )

    def __str__(self):
        return f"{self.transaction.reference} · {self.get_method_display()}"
