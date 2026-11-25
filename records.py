"""Strict schemas for extracted rule/offer records before persistence."""
from datetime import date
from decimal import Decimal, InvalidOperation
from privacy import InputError, safe_text, source_url

COMMON = {"source_url", "effective_date", "last_checked_date", "earning_cap",
          "cap_period", "cap_known", "activation_required", "activation_details"}
RULE = COMMON | {"category", "rate", "base_rate"}
OFFER = COMMON | {"title", "merchant", "expires_on", "terms"}


def decimal_text(value, maximum="1000000"):
    if not isinstance(value, str) or len(value) > 24:
        raise InputError("Use a decimal string")
    try:
        number = Decimal(value)
    except InvalidOperation:
        raise InputError("Invalid decimal") from None
    if not number.is_finite() or number < 0 or number > Decimal(maximum):
        raise InputError("Decimal outside supported range")
    # Restrict precision to prevent pathological arithmetic or serialization.
    if number.as_tuple().exponent < -6:
        raise InputError("Too many decimal places")
    return format(number, "f")


def iso_date(value):
    try:
        if not isinstance(value, str) or date.fromisoformat(value).isoformat() != value:
            raise ValueError()
    except ValueError:
        raise InputError("Use an ISO calendar date") from None
    return value


def validate_record(kind, payload):
    fields = RULE if kind == "rule" else OFFER if kind == "offer" else None
    optional = {"eligibility_details"} if kind == "rule" else set()
    if fields is None or not isinstance(payload, dict) or not fields <= set(payload) or set(payload) - fields - optional:
        raise InputError("Record fields do not match the required schema")
    result = dict(payload)
    if "eligibility_details" in result:
        result["eligibility_details"] = safe_text(result["eligibility_details"], maximum=2000)
    result["source_url"] = source_url(payload["source_url"])
    for key in ("effective_date", "last_checked_date"):
        result[key] = None if key == "effective_date" and payload[key] is None else iso_date(payload[key])
    if type(payload["cap_known"]) is not bool or payload["activation_required"] not in (True, False, None):
        raise InputError("Invalid cap or activation state")
    if payload["activation_required"] is not None and type(payload["activation_required"]) is not bool:
        raise InputError("Invalid activation state")
    result["activation_details"] = safe_text(payload["activation_details"], maximum=2000)
    if payload["earning_cap"] is not None:
        result["earning_cap"] = decimal_text(payload["earning_cap"])
        result["cap_period"] = safe_text(payload["cap_period"])
        if not payload["cap_known"]:
            raise InputError("Unknown caps cannot have a confirmed amount")
    elif payload["cap_period"] is not None:
        raise InputError("A cap period requires a cap amount")
    if kind == "rule":
        result["category"] = safe_text(payload["category"]).lower()
        for key in ("rate", "base_rate"):
            result[key] = decimal_text(payload[key], "1")
        if Decimal(result["base_rate"]) > Decimal(result["rate"]):
            raise InputError("Base rate cannot exceed category rate")
    else:
        for key in ("title", "merchant", "terms"):
            result[key] = safe_text(payload[key], maximum=4000 if key == "terms" else 120)
        result["expires_on"] = iso_date(payload["expires_on"]) if payload["expires_on"] is not None else None
        if result["expires_on"] and result["effective_date"] and result["expires_on"] < result["effective_date"]:
            raise InputError("Expiry precedes the effective date")
    return result


def record_flags(records, today):
    """Annotate copies without dropping contradictory, stale, or expired sources."""
    output = []
    for record in records:
        item = {**record, "flags": []}
        data = record["data"]
        if (today - date.fromisoformat(data["last_checked_date"])).days > 90:
            item["flags"].append("stale")
        if date.fromisoformat(data["last_checked_date"]) > today:
            item["flags"].append("future check date")
        if data["effective_date"] is None:
            item["flags"].append("unknown effective date")
        elif date.fromisoformat(data["effective_date"]) > today:
            item["flags"].append("not yet effective")
        if record["kind"] == "offer":
            if data["expires_on"] is None:
                item["flags"].append("unknown expiry")
            elif date.fromisoformat(data["expires_on"]) < today:
                item["flags"].append("expired")
        identity = ("category",) if record["kind"] == "rule" else ("merchant", "title")
        ignored = {"source_url", "last_checked_date"}
        terms = {k: v for k, v in data.items() if k not in ignored}
        for other in records:
            if other["kind"] == record["kind"] and other["card_id"] == record["card_id"] and all(other["data"][k] == data[k] for k in identity):
                if {k: v for k, v in other["data"].items() if k not in ignored} != terms:
                    item["flags"].append("conflict")
                    break
        output.append(item)
    return output
