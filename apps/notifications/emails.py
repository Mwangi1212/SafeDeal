"""Emails about deals: the seller's invitation, and cancellations.

Rules:
  * Emails are sent only AFTER the database change is saved (callers use
    transaction.on_commit), so a change that is rolled back never emails.
  * Each kind of email goes to each address at most once per deal: an
    EmailLog row is written first, and its unique constraint makes a second
    attempt a no-op, however many times a status is updated.
  * A failure to send is logged and recorded on the EmailLog row; it never
    breaks the deal itself.
"""
import logging

from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.db import IntegrityError, transaction
from django.template.loader import render_to_string

from .models import EmailLog

logger = logging.getLogger(__name__)

INVITATION = "seller_invitation"
CANCELLED = "deal_cancelled"


def _send(kind, deal, to, subject, template, context):
    """Send one email unless this kind already went to this address for this deal.
    Returns True when the email was handed to the mail server."""
    to = (to or "").strip().lower()
    if not to:
        return False
    try:
        with transaction.atomic():
            log = EmailLog.objects.create(kind=kind, transaction=deal, to=to)
    except IntegrityError:
        logger.info("Not sending %s for %s to %s again.", kind, deal.reference, to)
        return False

    context = {**context, "deal": deal, "site_url": settings.SITE_URL}
    text = render_to_string(f"notifications/emails/{template}.txt", context)
    html = render_to_string(f"notifications/emails/{template}.html", context)
    message = EmailMultiAlternatives(subject, text, settings.DEFAULT_FROM_EMAIL, [to])
    message.attach_alternative(html, "text/html")
    try:
        message.send(fail_silently=False)
    except Exception as error:  # mail server down, credentials wrong…
        logger.exception("Could not send %s email for %s.", kind, deal.reference)
        EmailLog.objects.filter(pk=log.pk).update(error=str(error)[:300])
        return False
    EmailLog.objects.filter(pk=log.pk).update(sent=True)
    return True


def invitation_url(deal):
    return f"{settings.SITE_URL}/deal/{deal.invite_token}"


def send_invitation(deal_id):
    """Email the seller a buyer invited."""
    from django.utils import timezone

    from apps.transactions.models import SellerInvitation

    invitation = SellerInvitation.objects.select_related("transaction__created_by").filter(
        transaction_id=deal_id).first()
    if invitation is None or invitation.transaction.status != "pending_acceptance":
        return
    deal = invitation.transaction
    buyer = deal.created_by.get_full_name() or "A buyer"
    url = invitation_url(deal)
    context = {"invitation": invitation, "buyer_name": buyer, "url": url}
    if _send(INVITATION, deal, invitation.email,
             f"{buyer} invited you to a protected deal on SafeDeal", "seller_invitation", context):
        SellerInvitation.objects.filter(pk=invitation.pk).update(emailed_at=timezone.now())


def send_cancellation(deal_id):
    """Tell everyone on a deal (and an invited seller who never joined) that
    it was cancelled."""
    from apps.transactions.models import Transaction

    deal = Transaction.objects.select_related("buyer", "seller", "created_by").filter(pk=deal_id).first()
    if deal is None or deal.status != "cancelled":
        return
    recipients = {}
    for user in (deal.buyer, deal.seller, deal.created_by):
        if user is not None and user.email:
            recipients[user.email.lower()] = user.first_name
    invitation = getattr(deal, "seller_invitation", None)  # reverse one-to-one: missing = None
    if invitation and not deal.seller_id:
        recipients.setdefault(invitation.email.lower(), invitation.name.split(" ")[0])
    for email, first_name in recipients.items():
        _send(CANCELLED, deal, email, f"Deal {deal.reference} has been cancelled", "deal_cancelled",
              {"first_name": first_name})
