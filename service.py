"""Application boundary: validate inputs, load evidence, calculate, serialize."""
import re
from datetime import date
from decimal import Decimal
from calculator import Card, Rule, recommend
from privacy import InputError, safe_text
from records import decimal_text
from merchant_search import matching_evidence


def which_card(store, *, amount, category, today, state=None, question=None):
    question = safe_text(question, maximum=120) if question else None
    amount = Decimal(decimal_text(amount))
    category = safe_text(category).lower() if category is not None else None
    if state is not None and not isinstance(state, dict):
        raise InputError("Invalid cap and activation state")
    cards = {c["id"]: Card(c["name"], c["issuer"]) for c in store.cards()}
    all_records = store.records(today=today)
    matches = matching_evidence(store, question, cards, all_records, today)
    records = [r for r in all_records if r["kind"] == "rule"]
    requested = sorted({r["data"]["category"] for r in records
                        if question and re.search(r"(?<!\w)" + re.escape(r["data"]["category"]) + r"(?!\w)", question, re.I)})
    aliases = {"groceries": r"grocer(?:y|ies)|supermarkets?", "dining": r"dining|restaurants?",
               "drugstores": r"drugstores?|pharmac(?:y|ies)", "streaming": r"streaming",
               "entertainment": r"entertainment", "gas stations": r"gas(?: stations?)?|gasoline", "ev charging": r"ev charging"}
    if question:
        requested = sorted(set(requested) | {name for name, pattern in aliases.items()
                           if re.search(r"\b(?:" + pattern + r")\b", question, re.I)})
    # A stated category is a scenario, never proof of a merchant's issuer coding.
    interpreted = category or (requested[0] if len(requested) == 1 else None)
    question_note = ""
    if question and category is None:
        question_note = ("You asked about " + ", ".join(requested) + ". " if requested else "The merchant or purchase description does not establish issuer category coding. ")
        question_note += "Confirm the merchant category to narrow this comparison. "
    rules, spend, activation, eligibility = [], {}, {}, {}
    for record in records:
        data = record["data"]
        card = cards[record["card_id"]]
        rule = Rule(card=card, category=data["category"], rate=Decimal(data["rate"]),
                    base_rate=Decimal(data["base_rate"]), source_url=data["source_url"],
                    effective_date=date.fromisoformat(data["effective_date"]) if data["effective_date"] else None,
                    last_checked_date=date.fromisoformat(data["last_checked_date"]),
                    earning_cap=Decimal(data["earning_cap"]) if data["earning_cap"] is not None else None,
                    cap_period=data["cap_period"], activation_required=data["activation_required"],
                    cap_known=data["cap_known"], eligibility_details=data.get("eligibility_details"))
        rules.append(rule)
        key = (card.name, card.issuer, rule.category)
        values = (state or {}).get(str(record["id"]), {})
        if not isinstance(values, dict) or set(values) - {"used", "activated", "eligible"}:
            raise InputError("Invalid cap and activation state")
        if values.get("eligible") is not None:
            if type(values["eligible"]) is not bool:
                raise InputError("Eligibility must be true or false")
            eligibility[key] = values["eligible"]
        if values.get("used") is not None:
            spend[key] = Decimal(decimal_text(values["used"]))
        if values.get("activated") is not None:
            if type(values["activated"]) is not bool:
                raise InputError("Activation must be true or false")
            activation[key] = values["activated"]
    computed = recommend(rules, amount, interpreted, today=today, spend=spend, activation=activation, eligibility=eligibility)
    rows = []
    for result, record in zip(computed["results"], records):
        rows.append({"record_id": record["id"], "card_id": record["card_id"],
                     "card": {"name": result["rule"].card.name, "issuer": result["rule"].card.issuer},
                     "minimum": str(result["minimum"]), "maximum": str(result["maximum"]),
                     "conditions": result["conditions"] + (["Confirm merchant category coding"] if category is None and interpreted and result["rule"].rate != result["rule"].base_rate else []),
                     "flags": sorted(set(result["flags"] + record["flags"])),
                     "evidence": record["data"]})
    winner = computed["winner"]
    covered = {record["card_id"] for record in records}
    missing = [{"name": card.name, "issuer": card.issuer} for card_id, card in cards.items() if card_id not in covered]
    if missing:
        winner = None
    # Storage also detects changes in effective dates/activation details.
    if winner and any(row["flags"] for row in rows if row["card"] == {"name": winner.name, "issuer": winner.issuer}):
        winner = None
    comparisons = []
    for card_id, card in cards.items():
        entries = [r for r in rows if r["card_id"] == card_id]
        if not entries:
            continue
        relevant = [r for r in entries if interpreted is None or r["evidence"]["category"] in (interpreted, "all purchases")]
        if not relevant:
            relevant = entries
        comparisons.append({"card_id": card_id, "card": {"name": card.name, "issuer": card.issuer},
                            "minimum": str(max(Decimal(r["minimum"]) for r in entries)),
                            "maximum": str(max(Decimal(r["maximum"]) for r in entries)),
                            "conditions": sorted({c for r in relevant for c in r["conditions"]}),
                            "flags": sorted({f for r in entries for f in r["flags"]}),
                            "evidence": [r["evidence"] for r in relevant]})
    comparisons.sort(key=lambda r: (-Decimal(r["minimum"]), -Decimal(r["maximum"]), r["card"]["name"]))
    eligible = [r for r in comparisons if not set(r["flags"]) - {"unknown effective date"}]
    best = max((Decimal(r["minimum"]) for r in eligible), default=Decimal(0))
    leaders = [r["card"] for r in eligible if Decimal(r["minimum"]) == best and best > 0]
    if category is None and interpreted:
        winner = None
    scope = (f"Comparing {len(comparisons)} of {len(cards)} cards using available cash-back rules. "
             "Points, miles and cards without supported rules are not ranked. " if missing else "")
    return {"matching_offers": matches, "comparisons": comparisons, "leaders": leaders, "interpreted_category": interpreted,
            "winner": {"name": winner.name, "issuer": winner.issuer} if winner else None,
            "conditional": computed["conditional"] or winner is None,
            "results": rows, "amount": str(amount), "category": category, "missing_rules": missing,
            "message": ("Matching offers or source mentions are shown above. They are not included in cash-back totals; confirm applicability before choosing a card. " if matches else "") + question_note + scope + ("Amounts assume the cited terms apply to your card. Review the conditions and sources below." if rows else "No supported cash-back rules are available yet. Imported reference documents alone cannot calculate rewards.")}
