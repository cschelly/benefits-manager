"""Conservative validation for user-supplied text; never echo rejected input."""
import re
import unicodedata
from urllib.parse import urlsplit


class InputError(ValueError):
    pass


def safe_text(value, *, maximum=120):
    if not isinstance(value, str):
        raise InputError("Expected text")
    value = unicodedata.normalize("NFKC", value).strip()
    if not value or len(value) > maximum:
        raise InputError("Text is empty or too long")
    if any(unicodedata.category(c).startswith("C") and c not in "\n\t" for c in value):
        raise InputError("Unsupported text characters")
    # Reject long digit sequences even when spaces or punctuation separate them.
    # No checksum is used: incomplete or mistyped credentials are also unwanted.
    if re.search(r"(?:\d[\s\W_]*){12,}", value):
        raise InputError("Remove sensitive payment information before submitting")
    if re.search(r"\b(?:cvv|cvc|cid|pin|password|passcode|security\s+code|card\s+number|account\s+number)\b", value, re.I):
        raise InputError("Remove sensitive payment information before submitting")
    return value


def card_fields(payload):
    if not isinstance(payload, dict) or set(payload) != {"name", "issuer"}:
        raise InputError("Only name and issuer are accepted")
    result = {key: safe_text(payload[key]) for key in ("name", "issuer")}
    # Names/issuers do not need digits. Offers will use the broader safe_text guard.
    if any(any(c.isnumeric() for c in value) for value in result.values()):
        raise InputError("Use card names and issuers without digits")
    if any("\n" in value or "\t" in value for value in result.values()):
        raise InputError("Card names and issuers must use a single line")
    return result


def source_url(value):
    value = safe_text(value, maximum=2048)
    try:
        parsed = urlsplit(value)
        valid = parsed.scheme == "https" and parsed.hostname and not parsed.username and not parsed.password
    except ValueError:
        valid = False
    if not valid:
        raise InputError("Provide an HTTPS source URL without credentials")
    return value
