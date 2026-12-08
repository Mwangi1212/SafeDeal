"""
Phone numbers, stored in one standard form: E.164.

E.164 is the international format: "+", the country code, then the number,
with no spaces, e.g. +254712345678. Storing every number the same way means
"0712 345 678" and "+254712345678" are recognised as the same phone, so one
number cannot be used for two accounts by typing it differently.

SafeDeal is a Kenyan service (KES, M-Pesa), so a local number that starts with
0 is read as Kenyan. Numbers from other countries must start with + and the
country code.
"""
import re

from django.core.exceptions import ValidationError

KENYA_CODE = "254"

# E.164: "+", a country code that does not start with 0, 8 to 15 digits in total.
E164 = re.compile(r"^\+[1-9]\d{7,14}$")
# A Kenyan mobile number after +254 is 9 digits starting with 7 or 1
# (Safaricom, Airtel, Telkom… all use 07xx / 01xx locally).
KENYAN_MOBILE = re.compile(r"^\+254[17]\d{8}$")

INVALID_MESSAGE = "Enter a valid phone number, e.g. 0712 345 678 or +254712345678."


def normalize_phone(raw):
    """Return the number in E.164 form, or raise ValidationError.

    >>> normalize_phone("0712 345 678")
    '+254712345678'
    >>> normalize_phone("254712345678")
    '+254712345678'
    >>> normalize_phone("+44 20 7946 0958")
    '+442079460958'
    """
    # Drop the characters people use to make numbers readable.
    number = re.sub(r"[\s\-().]", "", str(raw or ""))
    if not number:
        raise ValidationError("Enter your phone number.")

    if number.startswith("00"):                      # 00 is "+" when dialling abroad
        number = "+" + number[2:]
    elif number.startswith("0") and len(number) == 10:   # Kenyan local: 07xx… / 01xx…
        number = "+" + KENYA_CODE + number[1:]
    elif number.startswith(KENYA_CODE) and len(number) == 12:  # 2547xx… without the +
        number = "+" + number

    if not E164.match(number):
        raise ValidationError(INVALID_MESSAGE)
    if number.startswith("+" + KENYA_CODE) and not KENYAN_MOBILE.match(number):
        raise ValidationError(INVALID_MESSAGE)
    return number
