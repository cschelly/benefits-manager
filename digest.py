"""Weekly email job. Only --send-due/--watch send; preview is the default."""
import argparse
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal
from email.message import EmailMessage
import os
import re
import smtplib
import ssl
import time
from zoneinfo import ZoneInfo
from privacy import InputError, safe_text
from service import which_card
from storage import Store


@dataclass(frozen=True)
class MailConfig:
    host: str
    port: int
    sender: str
    recipient: str
    username: str = ""
    secret: str = ""

    def __post_init__(self):
        if not self.host or not 1 <= self.port <= 65535:
            raise InputError("Configure SMTP host and port")
        for address in (self.sender, self.recipient):
            if not re.fullmatch(r"[^\s<>@,;]+@[^\s<>@,;]+\.[^\s<>@,;]+", address):
                raise InputError("Configure a single sender and recipient email address")
            safe_text(address, maximum=254)
        if bool(self.username) != bool(self.secret):
            raise InputError("Configure both SMTP username and secret")

    @classmethod
    def from_env(cls):
        try:
            return cls(os.environ.get("SMTP_HOST", ""), int(os.environ.get("SMTP_PORT", "465")),
                       os.environ.get("DIGEST_FROM", ""), os.environ.get("DIGEST_TO", ""),
                       os.environ.get("SMTP_USERNAME", ""), os.environ.get("SMTP_SECRET", ""))
        except ValueError:
            raise InputError("Email configuration is incomplete or invalid") from None


def render_digest(store, today):
    records = store.records(today=today)
    cards = {c["id"]: c for c in store.cards()}
    lines = ["Your weekly card-benefits digest", today.isoformat(), "",
             "Check the conditions before purchase. Offers are tracked separately and are not added to cash-back estimates.", ""]
    from gmail_import import inbox
    pending = sum(1 for mail in inbox(store) if not mail["data"]["drafts"] or any(
        not draft.get("saved_record_id") for draft in mail["data"]["drafts"]))
    if pending:
        lines.extend([f"Gmail: {pending} imported emails need review in Offers & Rules → Gmail offer inbox.", ""])
    categories = sorted({r["data"]["category"] for r in records if r["kind"] == "rule"})
    if categories:
        lines.extend(["CASH-BACK COMPARISON", "Example purchase: $100. Cap usage and activation are unknown."])
    card_comparisons = {}
    for category in categories:
        result = which_card(store, amount="100", category=category, today=today)
        lines.append("\n" + category + (" — conditional" if result["conditional"] else ""))
        if result["winner"]:
            lines.append("Strongest guaranteed return in supplied rules: " + result["winner"]["name"])
        for row in result["results"]:
            key = (row["card"]["name"], row["card"]["issuer"])
            card_comparisons.setdefault(key, []).append(
                f"{category}: ${row['minimum']}–${row['maximum']}" +
                ((" (" + "; ".join(row["conditions"]) + ")") if row["conditions"] else "") +
                ((" [Review: " + ", ".join(row["flags"]) + "]") if row["flags"] else "")
            )
    for (name, issuer), details in sorted(card_comparisons.items()):
        lines.append(name + " / " + issuer + ": " + " · ".join(details))
    lines.extend(["", "OFFERS & SOURCE RECORDS"])
    if not records:
        lines.append("No saved rules or offers yet.")
    by_card = {}
    unique_records = set()
    for record in records:
        data = record["data"]
        # Multiple identical captures for one card are one digest detail. Distinct
        # source records and differing terms remain visible with their own citation.
        identity = (record["card_id"], record["kind"], tuple(sorted(data.items())))
        if identity in unique_records:
            continue
        unique_records.add(identity)
        by_card.setdefault(record["card_id"], []).append(record)
    for card_id, card_records in by_card.items():
        card = cards[card_id]
        lines.extend(["", card["name"] + " / " + card["issuer"]])
        shared = {}
        for record in card_records:
            data = record["data"]
            if record["kind"] == "rule":
                rate = format((Decimal(data["rate"]) * 100).normalize(), "f")
                base = format((Decimal(data["base_rate"]) * 100).normalize(), "f")
                detail = f"{data['category']}: {rate}% cash back (base {base}%)"
                cap = "Unknown" if not data["cap_known"] else "Uncapped" if data["earning_cap"] is None else "$" + data["earning_cap"] + " / " + data["cap_period"]
                shared.setdefault(("Eligible-spend cap", cap), None)
            else:
                detail = data["title"]
            lines.append("• " + detail)
            if record["kind"] == "offer":
                expiry = data["expires_on"]
                lines.append("  Expires: " + (expiry or "Unknown"))
                if expiry and today.isoformat() <= expiry <= (today + timedelta(days=7)).isoformat():
                    lines.append("  EXPIRING WITHIN SEVEN DAYS")
                lines.append("  Terms: " + data["terms"])
            if record["flags"]:
                shared.setdefault(("Review", ", ".join(record["flags"])), None)
            shared.setdefault(("Source", data["source_url"]), None)
            activation = {True: "Required", False: "Not required", None: "Unknown"}[data["activation_required"]]
            shared.setdefault(("Activation", activation + ". " + data["activation_details"]), None)
            shared.setdefault(("Effective", (data["effective_date"] or "Unknown; verify applicability") +
                               " · Last checked: " + data["last_checked_date"]), None)
        for (label, value) in shared:
            lines.append("  " + label + ": " + value)
    result = "\n".join(lines)
    # Validate the complete outbound body too. No input or provider errors logged.
    return safe_text(result, maximum=200000)


def smtp_send(config, body):
    message = EmailMessage()
    message["Subject"] = "Your weekly card-benefits digest"
    message["From"] = config.sender
    message["To"] = config.recipient
    message.set_content(body)
    from email_design import render_email
    message.add_alternative(render_email(body), subtype="html")
    with smtplib.SMTP_SSL(config.host, config.port, context=ssl.create_default_context(), timeout=30) as smtp:
        if config.username:
            smtp.login(config.username, config.secret)
        refused = smtp.send_message(message)
        if refused:
            raise RuntimeError("Email delivery was not accepted")


def send_due(store, now, config, send=smtp_send):
    if now.tzinfo is None:
        raise InputError("Scheduler requires a timezone-aware clock")
    # Monday at 09:00; if the process was offline, catch up later in that week.
    if now.weekday() == 0 and now.hour < 9:
        return "not due"
    year, week, _ = now.isocalendar()
    key = f"{year}-W{week:02d}"
    body = render_digest(store, now.date())
    with store.connection() as db:
        db.execute("CREATE TABLE IF NOT EXISTS digest_runs (week TEXT PRIMARY KEY, status TEXT NOT NULL)")
        inserted = db.execute("INSERT OR IGNORE INTO digest_runs(week,status) VALUES (?, 'sending')", (key,)).rowcount
        if not inserted:
            status = db.execute("SELECT status FROM digest_runs WHERE week=?", (key,)).fetchone()[0]
            return "already sent" if status == "sent" else "delivery uncertain; inspect mailbox before retrying"
    # Claim is committed before external side effects, preventing concurrent sends.
    try:
        send(config, body)
    except Exception:
        with store.connection() as db:
            db.execute("UPDATE digest_runs SET status='uncertain' WHERE week=?", (key,))
        return "delivery uncertain; inspect mailbox before retrying"
    with store.connection() as db:
        db.execute("UPDATE digest_runs SET status='sent' WHERE week=?", (key,))
    return "sent"


def digest_enabled():
    """The weekly email is on unless DIGEST_ENABLED is explicitly turned off."""
    return os.environ.get("DIGEST_ENABLED", "").strip().lower() not in {"false", "0", "no", "off"}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--database", default="data/benefits.sqlite3")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--send-due", action="store_true")
    mode.add_argument("--watch", action="store_true")
    args = parser.parse_args()
    try:
        from config import load_env
        load_env()
        timezone = ZoneInfo(os.environ.get("DIGEST_TIMEZONE", "America/Los_Angeles"))
        store = Store(args.database)
        if not args.send_due and not args.watch:
            print(render_digest(store, datetime.now(timezone).date()))
            return
        # Disabling the email leaves the Gmail import below running.
        config = MailConfig.from_env() if digest_enabled() else None
        while True:
            # The existing hourly LaunchAgent checks imports from Monday 08:00,
            # then the digest from 09:00. Each job owns its weekly deduplication.
            if os.environ.get("GMAIL_IMPORT_USERNAME") and os.environ.get("GMAIL_IMPORT_SECRET"):
                try:
                    from gmail_import import run as import_gmail
                    imported = import_gmail(store, datetime.now(timezone))
                    if imported["status"] == "scanned":
                        print("Gmail scan: " + str(imported.get("imported", 0)) + " emails queued; " + str(imported.get("retry", 0)) + " retries.", flush=True)
                except Exception:
                    print("Gmail scan failed; will retry on the next scheduler check.", flush=True)
            if config:
                status = send_due(store, datetime.now(timezone), config)
                if status not in ("not due", "already sent"):
                    print(status, flush=True)
            if not args.watch:
                return
            time.sleep(60)
    except KeyboardInterrupt:
        return
    except Exception:
        print("Digest job could not run. Check configuration and local database.", flush=True)
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
