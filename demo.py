"""Explicit fictional demo data. Never fetched or represented as real card terms."""
from datetime import date


def seed_demo(store, today=None):
    today = today or date.today()
    store.seed()
    cards = {(c["name"], c["issuer"]): c["id"] for c in store.cards()}
    common = {"effective_date": today.isoformat(), "last_checked_date": today.isoformat(),
              "cap_known": True, "activation_details": "Fictional demo terms", "cap_period": None,
              "earning_cap": None, "activation_required": False}
    fixtures = [
        (cards[("Garden Rewards", "Fictional Grove")], "rule", {**common,
         "source_url": "https://grove.invalid/fictional-terms", "category": "groceries",
         "rate": "0.05", "base_rate": "0.01", "earning_cap": "500", "cap_period": "calendar month",
         "activation_required": True, "activation_details": "Activate the fictional grocery bonus"}),
        (cards[("Everyday Rewards", "Fictional Harbor")], "rule", {**common,
         "source_url": "https://harbor.invalid/fictional-terms", "category": "all purchases",
         "rate": "0.02", "base_rate": "0.02"}),
    ]
    existing = store.records(today=today)
    for card_id, kind, data in fixtures:
        if not any(r["card_id"] == card_id and r["kind"] == kind and r["data"]["source_url"] == data["source_url"] for r in existing):
            store.add_record(card_id, kind, data)
