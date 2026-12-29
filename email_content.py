"""Bounded local email rendering and image OCR; no remote resource fetching."""
from email import policy
from email.parser import BytesParser
from pathlib import Path
import subprocess


def image_text(raw):
    executable = Path(__file__).parent / 'data/email-ocr'
    if not executable.exists():
        raise ValueError('Local OCR unavailable')
    result = subprocess.run([str(executable)], input=raw, stdout=subprocess.PIPE,
                            stderr=subprocess.DEVNULL, timeout=20)
    if result.returncode or len(result.stdout) > 240000:
        raise ValueError('Image could not be read')
    return result.stdout.decode('utf-8')


def parse_email(raw, ocr=image_text):
    from gmail_import import MAX_BYTES, TextHTML, sanitize
    if len(raw) > MAX_BYTES:
        raise ValueError('Email exceeds size limit')
    message = BytesParser(policy=policy.default).parsebytes(raw)
    subject = sanitize(str(message.get('Subject', 'Forwarded email')))
    # Security messages aren't offers; don't send these to an extraction service.
    import re
    if re.search(r'(?i)security alert|2.step verification|recovery (?:phone|email)|verification code', subject):
        return {'text': subject, 'title': subject, 'category': 'Account notification',
                'notes': ['Account notification, not sent to AI extraction.'], 'skip_ai': True}
    texts, notes = [subject], []
    images = 0
    remote = 0
    for part in message.walk():
        kind = part.get_content_type()
        if part.is_multipart():
            continue
        if kind in ('text/plain', 'text/html') and part.get_content_disposition() != 'attachment':
            value = part.get_content()
            if kind == 'text/html':
                parser = TextHTML()
                parser.feed(value)
                value = ''.join(parser.parts)
                remote += parser.remote_images
            if value.strip() and value not in texts:
                texts.append(value)
        elif kind in ('image/png', 'image/jpeg', 'image/gif', 'image/webp'):
            images += 1
            if images > 8:
                continue
            try:
                value = ocr(part.get_payload(decode=True) or b'')
                if value.strip():
                    texts.append('Text recognized from an embedded image:\n' + value)
                else:
                    notes.append('An embedded image contained no readable text.')
            except (ValueError, OSError, subprocess.TimeoutExpired):
                notes.append('An embedded image could not be read. Review the original or upload a redacted copy.')
        elif part.get_content_disposition() == 'attachment':
            notes.append('An attachment requires manual review; import a redacted document using document upload.')
    if images:
        notes.append('Embedded images were read locally. OCR can misread amounts or dates; verify the original.')
    if images > 8:
        notes.append('Only the first eight embedded images were processed.')
    if remote:
        notes.append('Remote images were not downloaded. If they contain offer details, supply a redacted screenshot; image descriptions were included when available.')
    text = sanitize('\n\n'.join(texts))
    return {'text': text, 'title': subject, 'category': 'Needs review', 'notes': notes, 'skip_ai': False}
