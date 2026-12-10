"""
M-Pesa Daraja API client (Safaricom).

SafeDeal uses three Daraja APIs:

  STK Push ("Lipa na M-Pesa Online")
      The buyer pays into the deal. SafeDeal asks Safaricom to show an
      M-Pesa PIN prompt on the buyer's phone; the buyer enters their PIN and
      the money goes to SafeDeal's paybill / till (the escrow account).
      Safaricom then calls our callback URL with the result.

  STK Push Query
      Asks Safaricom for the result of an STK Push. Used when the callback
      has not arrived (for example on a laptop, which Safaricom can't reach).

  B2C ("Business to Customer")
      SafeDeal sends money from its account to a phone number: the seller
      when a deal completes, or the buyer when a deal is refunded.

All amounts are whole Kenyan shillings: M-Pesa does not handle cents.

Configuration comes from settings (see .env.example, "M-Pesa"):
  MPESA_ENV                    "sandbox" (test system) or "production"
  MPESA_CONSUMER_KEY/SECRET    from the app on developer.safaricom.co.ke
  MPESA_SHORTCODE, MPESA_PASSKEY   the paybill/till that receives payments
  MPESA_B2C_SHORTCODE, MPESA_B2C_INITIATOR, MPESA_B2C_SECURITY_CREDENTIAL
                               the account and API user that send payouts
"""
import base64
import logging
from datetime import datetime
from zoneinfo import ZoneInfo

import requests
from django.conf import settings
from django.core.cache import cache

logger = logging.getLogger(__name__)

BASE_URLS = {
    "sandbox": "https://sandbox.safaricom.co.ke",
    "production": "https://api.safaricom.co.ke",
}
TIMEOUT_SECONDS = 30
NAIROBI = ZoneInfo("Africa/Nairobi")

# STK Push result codes SafeDeal treats specially. Any other non-zero code is
# a failure whose description Safaricom provides.
RESULT_SUCCESS = 0
RESULT_CANCELLED_BY_USER = 1032
RESULT_TIMEOUT = 1037
# STK Query answers with this error code, or with result code 4999, while the
# buyer hasn't finished yet. Neither is an answer.
QUERY_STILL_PROCESSING = "500.001.1001"
RESULT_STILL_PROCESSING = 4999

# What Safaricom's result codes mean, in words a buyer understands. Safaricom's
# own descriptions ("The initiator information is invalid") confuse people.
RESULT_MESSAGES = {
    1: "There isn't enough money in that M-Pesa account (or Fuliza limit) for this payment.",
    1001: "Another M-Pesa payment is in progress on this phone. Wait a minute and try again.",
    1019: "The M-Pesa prompt expired before it was answered. Please try again.",
    1025: "M-Pesa could not show the prompt on this phone. Please try again.",
    1032: "The M-Pesa prompt was cancelled on the phone.",
    1037: "The phone didn't answer: it may be off, out of network or the prompt timed out. Please try again.",
    2001: "The M-Pesa PIN entered was wrong. Please try again with the correct PIN.",
    9999: "M-Pesa could not show the prompt on this phone. Please try again.",
}


class MpesaError(Exception):
    """Daraja could not be reached or refused the request. The message is
    safe to show to the user."""


def result_message(result_code, safaricom_desc=""):
    """A clear sentence for an STK Push result code."""
    return RESULT_MESSAGES.get(result_code) or safaricom_desc or "M-Pesa did not complete the payment."


def _refusal_message(data):
    """Turn Daraja's refusal of a request into a sentence for the user, and
    log the details staff need to fix SafeDeal's settings."""
    raw = str(data.get("errorMessage") or data.get("ResponseDescription") or "")
    lowered = raw.lower()
    if "credential" in lowered or "merchant does not exist" in lowered or "invalid businessshortcode" in lowered:
        logger.error(
            "M-Pesa refused SafeDeal's paybill details (%s). MPESA_SHORTCODE and MPESA_PASSKEY must belong "
            "together: for the sandbox, 174379 and the passkey shown on the Daraja simulator (M-Pesa Express). "
            "Also check MPESA_ENV matches the keys (sandbox keys only work with MPESA_ENV=sandbox).", raw)
        return "M-Pesa did not accept SafeDeal's paybill details, so no prompt was sent. Staff have been alerted."
    if "access token" in lowered:
        logger.error("M-Pesa rejected the access token (%s). Check MPESA_CONSUMER_KEY/SECRET and MPESA_ENV.", raw)
        return "M-Pesa did not accept SafeDeal's app keys, so no prompt was sent. Staff have been alerted."
    if "callback" in lowered:
        logger.error("M-Pesa refused the callback URL (%s). It must be a public https:// address; "
                     "set MPESA_CALLBACK_BASE_URL or SITE_URL.", raw)
        return "M-Pesa did not accept SafeDeal's settings, so no prompt was sent. Staff have been alerted."
    if "phone" in lowered or "partya" in lowered:
        return "M-Pesa did not accept that phone number. Use a Safaricom number, e.g. 0712 345 678."
    if "amount" in lowered:
        return "M-Pesa did not accept that amount."
    logger.warning("M-Pesa refused a request: %s", data)
    return raw or "M-Pesa could not send the payment request. Please try again."


def stk_configured():
    return bool(settings.MPESA_CONSUMER_KEY and settings.MPESA_CONSUMER_SECRET
                and settings.MPESA_SHORTCODE and settings.MPESA_PASSKEY)


def reversal_configured():
    return stk_configured() and bool(
        settings.MPESA_REVERSAL_INITIATOR and settings.MPESA_REVERSAL_SECURITY_CREDENTIAL
    )


def b2c_configured():
    return stk_configured() and bool(
        settings.MPESA_B2C_SHORTCODE and settings.MPESA_B2C_INITIATOR and settings.MPESA_B2C_SECURITY_CREDENTIAL
    )


def msisdn(phone_e164):
    """'+254712345678' -> '254712345678', the form Daraja expects. Only
    Kenyan mobile numbers can use M-Pesa."""
    number = (phone_e164 or "").lstrip("+")
    if not (number.startswith("254") and len(number) == 12 and number[3] in "17"):
        raise MpesaError("M-Pesa needs a Kenyan mobile number, e.g. 0712 345 678.")
    return number


def _url(path):
    return BASE_URLS[settings.MPESA_ENV] + path


def access_token():
    """An OAuth token for the Daraja API. Tokens last one hour; we keep each
    one (in Django's cache) for a little less than that."""
    cache_key = f"mpesa-token-{settings.MPESA_ENV}-{settings.MPESA_CONSUMER_KEY[:8]}"
    token = cache.get(cache_key)
    if token:
        return token
    try:
        response = requests.get(
            _url("/oauth/v1/generate?grant_type=client_credentials"),
            auth=(settings.MPESA_CONSUMER_KEY, settings.MPESA_CONSUMER_SECRET),
            timeout=TIMEOUT_SECONDS,
        )
        if response.status_code in (400, 401, 403):
            logger.error("M-Pesa refused the consumer key/secret (HTTP %s). Check MPESA_CONSUMER_KEY, "
                         "MPESA_CONSUMER_SECRET and that MPESA_ENV (%s) matches them.",
                         response.status_code, settings.MPESA_ENV)
            raise MpesaError("M-Pesa did not accept SafeDeal's app keys, so no prompt was sent. "
                             "Staff have been alerted.")
        response.raise_for_status()
        data = response.json()
    except (requests.RequestException, ValueError):
        logger.exception("M-Pesa: could not get an access token.")
        raise MpesaError("M-Pesa is not reachable right now. Please try again in a few minutes.") from None
    token = data["access_token"]
    cache.set(cache_key, token, max(60, int(data.get("expires_in", 3599)) - 120))
    return token


def _post(path, payload):
    try:
        response = requests.post(
            _url(path), json=payload, timeout=TIMEOUT_SECONDS,
            headers={"Authorization": f"Bearer {access_token()}"},
        )
        data = response.json()
    except (requests.RequestException, ValueError):
        logger.exception("M-Pesa: request to %s failed.", path)
        raise MpesaError("M-Pesa is not reachable right now. Please try again in a few minutes.") from None
    if response.status_code >= 400 and "errorCode" not in data:
        logger.error("M-Pesa %s answered %s: %s", path, response.status_code, data)
        raise MpesaError(_refusal_message(data))
    return data


def _timestamp():
    return datetime.now(NAIROBI).strftime("%Y%m%d%H%M%S")


def _stk_password(timestamp):
    raw = f"{settings.MPESA_SHORTCODE}{settings.MPESA_PASSKEY}{timestamp}"
    return base64.b64encode(raw.encode()).decode()


def stk_push(*, phone, amount, account_reference, description, callback_url):
    """Show the M-Pesa PIN prompt on `phone`. Returns Safaricom's
    MerchantRequestID and CheckoutRequestID, which identify this payment in
    the callback and in stk_query()."""
    timestamp = _timestamp()
    data = _post("/mpesa/stkpush/v1/processrequest", {
        "BusinessShortCode": settings.MPESA_SHORTCODE,
        "Password": _stk_password(timestamp),
        "Timestamp": timestamp,
        "TransactionType": settings.MPESA_TRANSACTION_TYPE,
        "Amount": int(amount),
        "PartyA": msisdn(phone),
        "PartyB": settings.MPESA_SHORTCODE,
        "PhoneNumber": msisdn(phone),
        "CallBackURL": callback_url,
        "AccountReference": account_reference[:12],
        "TransactionDesc": description[:13],
    })
    if str(data.get("ResponseCode")) != "0":
        logger.warning("M-Pesa STK Push refused: %s", data)
        raise MpesaError(_refusal_message(data))
    return {"merchant_request_id": data["MerchantRequestID"], "checkout_request_id": data["CheckoutRequestID"]}


def stk_query(checkout_request_id):
    """The result of an STK Push. Returns None while the buyer hasn't
    finished, else {"result_code": int, "result_desc": str}."""
    timestamp = _timestamp()
    data = _post("/mpesa/stkpushquery/v1/query", {
        "BusinessShortCode": settings.MPESA_SHORTCODE,
        "Password": _stk_password(timestamp),
        "Timestamp": timestamp,
        "CheckoutRequestID": checkout_request_id,
    })
    if data.get("errorCode") == QUERY_STILL_PROCESSING or "ResultCode" not in data:
        return None
    try:
        code = int(data["ResultCode"])
    except (TypeError, ValueError):
        return None
    if code == RESULT_STILL_PROCESSING:
        return None
    return {"result_code": code, "result_desc": data.get("ResultDesc", "")}


def b2c_payment(*, originator_id, phone, amount, remarks, occasion, result_url, timeout_url):
    """Send `amount` from SafeDeal's B2C account to `phone`. `originator_id`
    is our own unique ID for this payout; Safaricom's result callback
    carries it back. Returns Safaricom's ConversationID."""
    data = _post("/mpesa/b2c/v3/paymentrequest", {
        "OriginatorConversationID": originator_id,
        "InitiatorName": settings.MPESA_B2C_INITIATOR,
        "SecurityCredential": settings.MPESA_B2C_SECURITY_CREDENTIAL,
        "CommandID": "BusinessPayment",
        "Amount": int(amount),
        "PartyA": settings.MPESA_B2C_SHORTCODE,
        "PartyB": msisdn(phone),
        "Remarks": remarks[:100],
        "QueueTimeOutURL": timeout_url,
        "ResultURL": result_url,
        "Occasion": occasion[:100],
    })
    if str(data.get("ResponseCode")) != "0":
        logger.warning("M-Pesa B2C refused: %s", data)
        raise MpesaError(data.get("errorMessage") or data.get("ResponseDescription") or "M-Pesa refused the payout.")
    return data.get("ConversationID", "")


def reversal(*, receipt, amount, remarks, result_url, timeout_url):
    """Send the M-Pesa payment with this receipt number back to the phone it
    came from. Reversals are all or nothing: `amount` is the full amount
    paid. Returns Safaricom's ConversationID; the result arrives later at
    `result_url`, in the same form as a B2C result."""
    data = _post("/mpesa/reversal/v1/request", {
        "Initiator": settings.MPESA_REVERSAL_INITIATOR,
        "SecurityCredential": settings.MPESA_REVERSAL_SECURITY_CREDENTIAL,
        "CommandID": "TransactionReversal",
        "TransactionID": receipt,
        "Amount": int(amount),
        "ReceiverParty": settings.MPESA_SHORTCODE,
        "RecieverIdentifierType": "11",  # sic: Daraja's own spelling
        "ResultURL": result_url,
        "QueueTimeOutURL": timeout_url,
        "Remarks": remarks[:100],
        "Occasion": "Reversal",
    })
    if str(data.get("ResponseCode")) != "0":
        logger.warning("M-Pesa reversal refused: %s", data)
        raise MpesaError(data.get("errorMessage") or data.get("ResponseDescription")
                         or "M-Pesa refused the reversal.")
    return data.get("ConversationID", "")


# --- Reading Safaricom's callbacks ------------------------------------------

def parse_stk_callback(body):
    """The parts of an STK Push callback SafeDeal uses."""
    callback = body["Body"]["stkCallback"]
    items = {item.get("Name"): item.get("Value") for item in (callback.get("CallbackMetadata") or {}).get("Item", [])}
    return {
        "checkout_request_id": callback["CheckoutRequestID"],
        "result_code": int(callback["ResultCode"]),
        "result_desc": callback.get("ResultDesc", ""),
        "amount": items.get("Amount"),
        "receipt": items.get("MpesaReceiptNumber") or "",
        "phone": str(items.get("PhoneNumber") or ""),
    }


def parse_b2c_result(body):
    """The parts of a B2C result callback SafeDeal uses."""
    result = body["Result"]
    return {
        "originator_conversation_id": result.get("OriginatorConversationID", ""),
        "conversation_id": result.get("ConversationID", ""),
        "result_code": int(result.get("ResultCode", -1)),
        "result_desc": result.get("ResultDesc", ""),
        "receipt": result.get("TransactionID") or "",
    }
