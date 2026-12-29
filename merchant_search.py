"""Local evidence retrieval; document snippets never become calculated rewards."""
import re
from datetime import date

_STOP = set('which card should i use for at on the a an my purchase buy buying shop shopping best rewards offer offers promo promos get me with to do does have'.split())


def matching_evidence(store, question, cards, records, today):
    tokens = [t for t in re.findall(r'\w+', (question or '').casefold()) if t not in _STOP]
    if not tokens:
        return []
    patterns = [re.compile(r'(?<!\w)' + re.escape(t) + r'(?!\w)', re.I) for t in tokens]

    def matches(text):
        return all(p.search(text) for p in patterns)

    found = []
    for record in records:
        if record['kind'] != 'offer':
            continue
        data = record['data']
        if matches(' '.join(data[k] for k in ('merchant', 'title', 'terms'))):
            found.append({'key': f"offer-{record['id']}", 'card': vars(cards[record['card_id']]),
                          'title': data['title'], 'excerpts': [data['terms']],
                          'checked_on': data['last_checked_date'], 'source_label': data['source_url'],
                          'href': data['source_url'], 'flags': record['flags'],
                          'evidence': data, 'kind': 'offer'})
    for doc in store.document_reviews():
        # Keep a small local passage: unrelated merchants elsewhere in a PDF must
        # not jointly match a multiword merchant question.
        lines = doc['text'].splitlines()
        excerpts = []
        for i, line in enumerate(lines):
            if not matches(line):
                continue
            passage = '\n'.join(lines[i:i + 3])[:600]
            if matches(passage) and passage not in excerpts:
                excerpts.append(passage)
        if not excerpts:
            continue
        flags = ['Unverified source excerpt — confirm offer terms, expiry and activation']
        age = (today - date.fromisoformat(doc['checked_on'])).days
        if age > 90:
            flags.append('stale')
        if age < 0:
            flags.append('future check date')
        found.append({'key': doc['source_key'], 'card': vars(cards[doc['card_id']]),
                      'title': doc['title'], 'excerpts': excerpts, 'checked_on': doc['checked_on'],
                      'source_label': doc['source_key'], 'href': '/benefits/offers#source-' + doc['source_key'],
                      'flags': flags + doc['warnings'], 'evidence': None, 'kind': 'document'})
    from gmail_import import inbox
    for mail in inbox(store):
        data = mail['data']
        if data.get('category') not in ('Offer notification', 'Offer drafts'):
            continue
        excerpts = [line[:600] for line in data['text'].splitlines() if matches(line)]
        if not excerpts:
            continue
        card = cards.get(data.get('card_id'))
        flags = ['Unreviewed email — not included in reward estimates', data['category']]
        if (today - date.fromisoformat(mail['checked_on'])).days > 90:
            flags.append('stale')
        found.append({'key': 'gmail-' + mail['message_key'],
                      'card': vars(card) if card else {'name': 'Card needs confirmation', 'issuer': 'Unknown'},
                      'title': data.get('title', 'Email offer notification'), 'excerpts': excerpts,
                      'checked_on': mail['checked_on'], 'source_label': 'Imported Gmail email',
                      'href': '/benefits/offers#gmail-inbox', 'flags': flags,
                      'evidence': None, 'kind': 'notification'})
    found.sort(key=lambda item: (item['kind'] != 'offer', not any(
        re.findall(r'\w+', excerpt.splitlines()[0].casefold()) == tokens
        for excerpt in item['excerpts'])))
    return found
