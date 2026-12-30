"""Answers check-parity.mjs with the real Python app, using a temporary database for each case."""
from datetime import date
import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from privacy import InputError  # noqa: E402
from records import record_flags, validate_record  # noqa: E402
from service import which_card  # noqa: E402
from storage import Store  # noqa: E402


def attempt(action):
    try:
        return {"ok": action()}
    except InputError as error:
        return {"error": str(error)}


work = json.load(sys.stdin)
answers = []
with tempfile.TemporaryDirectory() as folder:
    for number, case in enumerate(work["cases"]):
        store, today = Store(f"{folder}/{number}.sqlite3"), date.fromisoformat(case["today"])
        for card in case["cards"]:
            store.save_card({"name": card["name"], "issuer": card["issuer"]})
        for record in case["records"]:
            store.add_record(record["card_id"], record["kind"], record["data"])
        answers.append({"flags": [r["flags"] for r in store.records(today=today)],
                        "asks": [attempt(lambda: which_card(store, today=today, **ask)) for ask in case["asks"]]})
json.dump({"cases": answers, "records": [attempt(lambda: validate_record(r["kind"], r["data"])) for r in work["records"]]}, sys.stdout)
