"""Read-only Gmail offer import. Raw messages never reach disk or logs."""
import argparse
from datetime import datetime
from email import policy
from email.parser import BytesParser
from html.parser import HTMLParser
import hashlib
import imaplib
import json
import os
from pathlib import Path
import re
import ssl
import fcntl
import unicodedata
from zoneinfo import ZoneInfo

from extraction import extract_document
from privacy import InputError, safe_text
from storage import Store

MAX_BYTES = 2 * 1024 * 1024
SOURCE = 'https://mail.google.com/'


class TextHTML(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts, self.hidden = [], 0
        self.remote_images = 0

    def handle_starttag(self, tag, attrs):
        if tag in ('script', 'style', 'head'):
            self.hidden += 1
        if tag == 'img' and not self.hidden:
            attrs = dict(attrs)
            if attrs.get('alt'):
                self.parts.append('\n' + attrs['alt'] + '\n')
            if attrs.get('src', '').startswith(('https:', 'http:', '//')):
                self.remote_images += 1
        if tag in ('br', 'p', 'div', 'tr', 'li'):
            self.parts.append('\n')

    def handle_endtag(self, tag):
        if tag in ('script', 'style', 'head'):
            self.hidden = max(0, self.hidden - 1)
        if tag in ('p', 'div', 'tr', 'li'):
            self.parts.append('\n')

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)


def sanitize(text):
    # Remove forwarded headers, greetings, identifiers and personalized URLs
    # before any storage or external extraction. Do not fetch links or images.
    text = unicodedata.normalize('NFKC', text)
    text = ''.join(c for c in text if not unicodedata.category(c).startswith('C') or c in '\n\t\r')
    text = re.sub(r'https?://\S+', '[link removed]', text)
    text = re.sub(r'\b[^\s<>@]+@[^\s<>@]+\.[^\s<>@]+\b', '[email removed]', text)
    text = re.sub(r'(?:\d[\s\W_]*){12,}', '[identifier removed] ', text)
    lines = []
    for line in text.splitlines():
        if re.search(r'(?i)^\s*(?:from|to|cc|bcc|sent|date|reply-to)\s*:|^\s*(?:dear|hello|hi)\b|\b(?:ending|last four|account|member id|cvv|cvc|cid|pin|password|passcode|security code|card number)\b', line):
            continue
        line = re.sub(r'(?i)(?:[*x•]{2,}\s*)\d{4}\b', '[identifier removed]', line)
        if line.strip():
            lines.append(line.strip())
    return safe_text('\n'.join(lines), maximum=60000)


def email_text(raw):
    from email_content import parse_email
    return parse_email(raw)['text']


def initialize(store):
    with store.connection() as db:
        db.execute('''CREATE TABLE IF NOT EXISTS gmail_imports (
            message_key TEXT PRIMARY KEY, checked_on TEXT NOT NULL, status TEXT NOT NULL,
            data TEXT NOT NULL)''')
        db.execute('CREATE TABLE IF NOT EXISTS gmail_runs (week TEXT PRIMARY KEY)')


def inbox(store):
    initialize(store)
    with store.connection() as db:
        return [dict(row, data=json.loads(row['data'])) for row in db.execute(
            'SELECT * FROM gmail_imports ORDER BY checked_on DESC, message_key')]


def import_message(store, key, raw, today, client=None, source=SOURCE):
    initialize(store)
    with store.connection() as db:
        prior = db.execute('SELECT status,data FROM gmail_imports WHERE message_key=?', (key,)).fetchone()
    if prior and prior['status'] != 'retry' and (json.loads(prior['data']).get('parser_version') == 3 or json.loads(prior['data']).get('drafts')):
        return 'duplicate'
    try:
        from email_content import parse_email
        parsed = parse_email(raw)
        text = parsed['text']
    except (ValueError, TypeError, LookupError):
        data = {'text': '', 'drafts': [], 'notes': ['Email could not be safely imported. Review it in Gmail.'], 'card_id': None}
        status = 'needs review'
    else:
        cards = store.cards()
        matching = [c for c in cards if re.search(r'(?<!\w)' + re.escape(c['name']) + r'(?!\w)', text, re.I)]
        card_id = matching[0]['id'] if len(matching) == 1 else None
        try:
            result = {'drafts': [], 'notes': []} if parsed['skip_ai'] else extract_document(text=text, url=source, last_checked_date=today.isoformat(), client=client)
        except ValueError:
            # Retry transient/provider failures on the next run; no raw error logged.
            result = {'drafts': [], 'notes': ['Extraction failed; will retry on the next scan.']}
            status = 'retry'
        else:
            status = 'needs review'
        drafts = [d for d in result['drafts'] if d['kind'] == 'offer']
        for draft in drafts:
            draft['data']['effective_date'] = draft['data']['effective_date'] or None
        notes = parsed['notes'] + result['notes'] + ['Confirm card, dates and activation before saving. Email receipt is not an offer effective date.']
        if any(d['kind'] != 'offer' for d in result['drafts']):
            notes.append('Reward rules were found but not imported by this offer scanner. Review the email separately.')
        if card_id is None:
            notes.append('Card could not be matched uniquely; select it during review.')
        category = ('Offer drafts' if drafts else 'Account notification' if parsed['skip_ai'] else
                    'Offer notification' if re.search(r'\boffers?\b|cash.?back|statement credit', text, re.I) else 'No specific offer found')
        if category == 'Offer notification':
            notes.insert(0, 'Offers were announced, but complete merchant terms were not available. Check your issuer and paste terms or upload a redacted screenshot.')
        data = {'text': text, 'drafts': drafts, 'notes': notes, 'card_id': card_id, 'source_url': source, 'title': parsed['title'], 'category': category}
        notes.append('Personalized links, headers and identifier lines were removed. Check the original email for any missing conditions.')
    data['parser_version'] = 3
    # Save one atomic queue entry. No unreviewed extraction becomes a reward rule.
    with store.connection() as db:
        db.execute('INSERT OR REPLACE INTO gmail_imports VALUES (?,?,?,?)',
                   (key, today.isoformat(), status, json.dumps(data)))
    return status


def accept_draft(store, key, index, card_id, edited=None):
    from records import validate_record
    initialize(store)
    with store.connection() as db:
        db.execute('BEGIN IMMEDIATE')
        row = db.execute('SELECT data FROM gmail_imports WHERE message_key=?', (key,)).fetchone()
        if not row or type(index) is not int or index < 0:
            raise InputError('Unknown email draft')
        data = json.loads(row['data'])
        if index >= len(data['drafts']):
            raise InputError('Unknown email draft')
        draft = data['drafts'][index]
        if draft.get('saved_record_id'):
            return draft['saved_record_id']
        if type(card_id) is not int or not db.execute('SELECT id FROM cards WHERE id=?', (card_id,)).fetchone():
            raise InputError('Select a card')
        validated = validate_record('offer', edited if edited is not None else draft['data'])
        validated['source_url'] = data.get('source_url', SOURCE)
        validated['last_checked_date'] = db.execute('SELECT checked_on FROM gmail_imports WHERE message_key=?', (key,)).fetchone()[0]
        cursor = db.execute('INSERT INTO records(card_id,kind,data) VALUES (?, ?, ?)', (card_id, 'offer', json.dumps(validated)))
        draft['saved_record_id'] = cursor.lastrowid
        status = 'reviewed' if all(d.get('saved_record_id') for d in data['drafts']) else 'needs review'
        db.execute('UPDATE gmail_imports SET data=?,status=? WHERE message_key=?', (json.dumps(data), status, key))
        return cursor.lastrowid


def scan(store, today, client=None, connect=imaplib.IMAP4_SSL):
    username = os.environ.get('GMAIL_IMPORT_USERNAME', '').strip()
    secret = os.environ.get('GMAIL_IMPORT_SECRET', '').replace(' ', '')
    if not username or not secret:
        raise InputError('Configure GMAIL_IMPORT_USERNAME and GMAIL_IMPORT_SECRET')
    initialize(store)
    counts = {'imported': 0, 'duplicate': 0, 'retry': 0}
    with connect('imap.gmail.com', 993, ssl_context=ssl.create_default_context(), timeout=30) as mail:
        mail.login(username, secret)
        if mail.select('INBOX', readonly=True)[0] != 'OK':
            raise InputError('Could not open offers Inbox')
        validity = mail.response('UIDVALIDITY')[1][0]
        status, result = mail.uid('search', None, 'ALL')
        if status != 'OK':
            raise InputError('Could not search offers Inbox')
        for uid in result[0].split():
            key = hashlib.sha256(username.casefold().encode() + b':' + validity + b':' + uid).hexdigest()
            with store.connection() as db:
                old = db.execute('SELECT status,data FROM gmail_imports WHERE message_key=?', (key,)).fetchone()
            if old and old['status'] != 'retry' and (json.loads(old['data']).get('parser_version') == 3 or json.loads(old['data']).get('drafts')):
                counts['duplicate'] += 1
                continue
            # Bound each run; don't mark the week complete while a backlog remains.
            if counts['imported'] + counts['retry'] >= 50:
                counts['backlog'] = True
                break
            status, size_data = mail.uid('fetch', uid, '(RFC822.SIZE)')
            size = re.search(rb'RFC822.SIZE (\d+)', b' '.join(p for p in size_data if isinstance(p, bytes)))
            if status != 'OK' or not size:
                raise InputError('Could not read email size')
            if int(size.group(1)) > MAX_BYTES:
                with store.connection() as db:
                    db.execute('INSERT OR REPLACE INTO gmail_imports VALUES (?,?,?,?)', (key, today.isoformat(), 'needs review', json.dumps({'text':'','drafts':[], 'card_id':None,'notes':['Email exceeds size limit. Review in Gmail.']})))
                counts['imported'] += 1
                continue
            status, parts = mail.uid('fetch', uid, '(X-GM-MSGID BODY.PEEK[])')
            if status != 'OK':
                raise InputError('Could not read offer email')
            raw = b''.join(p[1] for p in parts if isinstance(p, tuple))
            metadata = b' '.join(p[0] for p in parts if isinstance(p, tuple))
            gmail_id = re.search(rb'X-GM-MSGID (\d+)', metadata)
            source = SOURCE + ('mail/#all/' + format(int(gmail_id.group(1)), 'x') if gmail_id else '')
            from privacy import source_url
            try:
                source_url(source)
            except InputError:
                source = SOURCE
            outcome = import_message(store, key, raw, today, client, source)
            counts['retry' if outcome == 'retry' else 'imported'] += 1
    return counts


def run(store, now, *, force=False, scanner=scan):
    if now.tzinfo is None:
        raise InputError('A timezone-aware clock is required')
    if not force and now.weekday() == 0 and now.hour < 8:
        return {'status': 'not due'}
    initialize(store)
    week = now.strftime('%G-W%V')
    # OS lock is released on crash; failures remain retryable without duplicate saves.
    with open(str(store.path) + '.gmail-lock', 'a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return {'status': 'already running'}
        with store.connection() as db:
            if not force and db.execute('SELECT 1 FROM gmail_runs WHERE week=?', (week,)).fetchone():
                return {'status': 'already scanned'}
        counts = scanner(store, now.date())
        if not counts.get('retry') and not counts.get('backlog'):
            with store.connection() as db:
                db.execute('INSERT OR IGNORE INTO gmail_runs VALUES (?)', (week,))
        return {'status': 'scanned', **counts}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--database', default='data/benefits.sqlite3')
    parser.add_argument('--now', action='store_true', help='Scan now even if this week already completed')
    args = parser.parse_args()
    try:
        from config import load_env
        load_env()
        result = run(Store(args.database), datetime.now(ZoneInfo(os.environ.get('DIGEST_TIMEZONE', 'America/Los_Angeles'))), force=args.now)
        print(json.dumps(result))
    except Exception:
        print('Gmail import failed. Check local configuration and connectivity; email content was not logged.')
        raise SystemExit(1) from None


if __name__ == '__main__':
    main()
