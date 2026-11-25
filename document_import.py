"""Bounded document parsing. Original bytes are never persisted or sent to a model."""
import base64
import io
import json
import subprocess
import sys
import zipfile
from pathlib import Path
from xml.etree import ElementTree
from privacy import InputError, safe_text

MAX_FILE = 5 * 1024 * 1024
MAX_TEXT = 60000


def parse_bytes(raw, extension):
    if not raw or len(raw) > MAX_FILE:
        raise InputError('Choose a nonempty document under 5 MB')
    if extension == 'txt':
        text = raw.decode('utf-8-sig')
    elif extension == 'pdf':
        from pypdf import PdfReader
        reader = PdfReader(io.BytesIO(raw))
        if reader.is_encrypted or len(reader.pages) > 60:
            raise InputError('Use an unencrypted PDF with at most 60 pages')
        pages = [page.extract_text() or '' for page in reader.pages]
        if any(not page.strip() for page in pages):
            raise InputError('PDF contains unreadable pages. Paste verified text instead')
        text = '\n\n'.join(pages)
    elif extension == 'docx':
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            if sum(i.file_size for i in archive.infolist()) > 20 * 1024 * 1024:
                raise InputError('Expanded document is too large')
            parts = []
            for name in archive.namelist():
                if name.startswith('word/') and name.endswith('.xml') and any(x in name for x in ('document.xml','header','footer','footnotes','endnotes')):
                    root = ElementTree.fromstring(archive.read(name))
                    parts.append('\n'.join(''.join(t.text or '' for t in p.iter('{http://schemas.openxmlformats.org/wordprocessingml/2006/main}t')) for p in root.iter('{http://schemas.openxmlformats.org/wordprocessingml/2006/main}p')))
            text = '\n'.join(parts)
    else:
        raise InputError('Choose a PDF, DOCX, or UTF-8 TXT document')
    return safe_text(text, maximum=MAX_TEXT)


def read_document(encoded, extension):
    if extension not in {'pdf','docx','txt'} or not isinstance(encoded,str) or len(encoded) > 7 * 1024 * 1024:
        raise InputError('Choose a PDF, DOCX, or TXT document under 5 MB')
    try:
        raw = base64.b64decode(encoded, validate=True)
        if len(raw) > MAX_FILE: raise ValueError()
        # Isolate complex file parsing with CPU/memory limits and no diagnostic output.
        process = subprocess.run([sys.executable, str(Path(__file__).resolve()), extension], input=raw,
                                 stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=20)
        if process.returncode: raise ValueError()
        result = json.loads(process.stdout)
        if 'error' in result: raise InputError(result['error'])
        return safe_text(result['text'], maximum=MAX_TEXT)
    except InputError:
        raise
    except Exception:
        raise InputError('Could not read this document safely. Use a text-based document or paste redacted terms') from None


if __name__ == '__main__':
    import resource
    resource.setrlimit(resource.RLIMIT_CPU, (15,15))
    if sys.platform != "darwin":
        resource.setrlimit(resource.RLIMIT_AS, (1024**3,1024**3))
    try:
        print(json.dumps({'text':parse_bytes(sys.stdin.buffer.read(MAX_FILE+1),sys.argv[1])}))
    except InputError as error:
        print(json.dumps({'error':str(error)}))
    except Exception:
        print(json.dumps({'error':'Could not read document. Use an unencrypted text-based PDF, DOCX, or TXT file'}))
