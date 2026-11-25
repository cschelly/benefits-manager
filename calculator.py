"""Deterministic cash-back calculator. All amounts and rates use Decimal."""
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, ROUND_HALF_UP

D = Decimal


@dataclass(frozen=True)
class Card:
    name: str
    issuer: str


@dataclass(frozen=True)
class Rule:
    card: Card
    category: str
    rate: Decimal
    base_rate: Decimal
    source_url: str
    effective_date: date | None
    last_checked_date: date
    earning_cap: Decimal | None
    cap_period: str | None
    activation_required: bool | None
    cap_known: bool = True
    eligibility_details: str | None = None

    def __post_init__(self):
        if not self.source_url.startswith("https://"):
            raise ValueError("An HTTPS source is required")
        if not D(0) <= self.base_rate <= self.rate <= D(1):
            raise ValueError("Invalid cash-back rates")
        if self.earning_cap is not None and (self.earning_cap < 0 or not self.cap_period):
            raise ValueError("Caps require a nonnegative amount and period")


def reward(rule, amount, eligible_spend, activated, matches):
    bonus = amount if rule.earning_cap is None else min(amount, max(D(0), rule.earning_cap - eligible_spend))
    if not matches or (rule.activation_required is not False and not activated):
        bonus = D(0)
    return (bonus * rule.rate + (amount - bonus) * rule.base_rate).quantize(D("0.01"), rounding=ROUND_HALF_UP)


def recommend(rules, amount, category, *, today, spend=None, activation=None, eligibility=None):
    """Unknown state produces bounds, never an assumed best-case winner.

    spend is eligible spend already used in the rule's cap period, keyed by
    (card name, issuer, category). activation uses the same keys.
    """
    if not isinstance(amount, Decimal) or not amount.is_finite() or amount < 0:
        raise ValueError("Amount must be a finite nonnegative Decimal")
    spend, activation, eligibility = spend or {}, activation or {}, eligibility or {}
    results = []
    for rule in rules:
        key = (rule.card.name, rule.card.issuer, rule.category)
        flags = []
        if (today - rule.last_checked_date).days > 90:
            flags.append("stale")
        if rule.last_checked_date > today:
            flags.append("future check date")
        if rule.effective_date is None:
            flags.append("unknown effective date")
        elif rule.effective_date > today:
            flags.append("not yet effective")
        peers = [r for r in rules if (r.card, r.category) == (rule.card, rule.category)]
        if any((r.rate, r.base_rate, r.earning_cap, r.cap_period, r.activation_required, r.cap_known, r.eligibility_details) !=
               (rule.rate, rule.base_rate, rule.earning_cap, rule.cap_period, rule.activation_required, rule.cap_known, rule.eligibility_details) for r in peers):
            flags.append("conflict")
        conditions = []
        flat = rule.rate == rule.base_rate
        matches = [True] if flat or rule.category == "all purchases" else [category == rule.category] if category is not None else [False, True]
        if category is None and not flat and rule.category != "all purchases":
            conditions.append("Confirm merchant category coding")
        used = spend.get(key)
        if used is not None and (not isinstance(used, Decimal) or not used.is_finite() or used < 0):
            raise ValueError("Cap usage must be a finite nonnegative Decimal")
        usage_options = [used or D(0)]
        if rule.earning_cap is not None and used is None:
            usage_options = [D(0), rule.earning_cap]
            conditions.append("Confirm remaining cap for " + rule.cap_period)
        if not rule.cap_known:
            conditions.append("Confirm earning cap and period")
        active_options = [activation.get(key, False)]
        if key in activation and type(activation[key]) is not bool:
            raise ValueError("Activation must be true or false")
        if rule.activation_required is None or (rule.activation_required and key not in activation):
            active_options = [False, True]
            conditions.append("Confirm activation requirements" if rule.activation_required is None else "Confirm activation")
        if rule.eligibility_details:
            status = eligibility.get(key)
            if status is not None and type(status) is not bool:
                raise ValueError("Eligibility must be true or false")
            if status is None:
                matches = [False] + matches
                conditions.append(rule.eligibility_details)
            elif status is False:
                matches = [False]
        values = [reward(rule, amount, u, a, m) for u in usage_options for a in active_options for m in matches]
        if not rule.cap_known:
            values.append((amount * rule.base_rate).quantize(D("0.01"), rounding=ROUND_HALF_UP))
        results.append({"rule": rule, "minimum": min(values), "maximum": max(values),
                        "conditions": conditions, "flags": flags})
    # Preserve every source record, including stale and conflicting records.
    cards = {}
    for result in results:
        cards.setdefault(result["rule"].card, []).append(result)
    winner = None
    for card, entries in cards.items():
        if any(r["flags"] for r in entries):
            continue
        guaranteed = max(r["minimum"] for r in entries)
        if all(guaranteed > other["maximum"] for other in results if other["rule"].card != card):
            winner = card
    return {"winner": winner, "conditional": winner is None or any(r["conditions"] for r in results), "results": results}
