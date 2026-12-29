"""Loopback-only personal app. No request paths, bodies, or errors are logged."""
import argparse
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import secrets
from demo import seed_demo
from extraction import extract_draft, extract_document, ExtractionError
from document_import import read_document
from privacy import InputError, safe_text
from service import which_card
from storage import Store
from gmail_import import inbox as gmail_inbox, accept_draft

STATIC = Path(__file__).parent / "static"


class AppServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, address, store, extraction_client=None):
        self.store = store
        self.extraction_client = extraction_client
        self.token = secrets.token_urlsafe(32)
        super().__init__(address, Handler)

    def handle_error(self, request, client_address):
        pass  # Never print request data or tracebacks containing user input.


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send_error(self, code, message=None, explain=None):
        # BaseHTTPRequestHandler normally echoes malformed methods in HTML.
        self.reply(code, {"error": "Invalid HTTP request"})

    def reply(self, status, data, content_type="application/json"):
        body = json.dumps(data).encode() if content_type == "application/json" else data
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
        self.end_headers()
        self.wfile.write(body)

    def allowed_host(self):
        return self.headers.get("Host") in {f"127.0.0.1:{self.server.server_port}", f"localhost:{self.server.server_port}"}

    def do_GET(self):
        if not self.allowed_host():
            return self.reply(403, {"error": "Unsupported host"})
        if self.path == "/api/state":
            return self.reply(200, {"cards": self.server.store.cards(),
                                    "document_reviews": self.server.store.document_reviews(),
                                    "gmail_imports": gmail_inbox(self.server.store),
                                    "records": self.server.store.records(today=date.today()), "token": self.server.token})
        files = {"/": ("index.html", "text/html; charset=utf-8"),
                 "/app.js": ("app.js", "text/javascript; charset=utf-8"),
                 "/style.css": ("style.css", "text/css; charset=utf-8")}
        if self.path not in files:
            return self.reply(404, {"error": "Not found"})
        filename, kind = files[self.path]
        self.reply(200, (STATIC / filename).read_bytes(), kind)

    def do_POST(self):
        origin = self.headers.get("Origin")
        allowed_origins = {f"http://localhost:{self.server.server_port}", f"http://127.0.0.1:{self.server.server_port}"}
        if not self.allowed_host() or (origin and origin not in allowed_origins) or not secrets.compare_digest(self.headers.get("X-App-Token", ""), self.server.token):
            return self.reply(403, {"error": "Refresh this local page before submitting"})
        try:
            size = int(self.headers.get("Content-Length", "0"))
            limit = 8 * 1024 * 1024 if self.path == "/api/document-text" else 180000 if self.path == "/api/extract-document" else 24000
            if size < 1 or size > limit or self.headers.get("Content-Type") != "application/json":
                raise InputError("Invalid request size or type")
            payload = json.loads(self.rfile.read(size))
            if not isinstance(payload, dict):
                raise InputError("Expected an object")
            # Inspect the complete payload before dispatch, including ignored fields.
            if self.path != "/api/document-text":
                safe_text(json.dumps(payload, ensure_ascii=False), maximum=limit)
            store = self.server.store
            if self.path == "/api/document-text":
                if set(payload) != {"content", "extension"}: raise InputError("Invalid document request")
                result = {"text":read_document(payload['content'],payload['extension'])}
            elif self.path == "/api/extract-document":
                result = extract_document(text=payload.get('text'),url=payload.get('source_url'),
                    effective_date=payload.get('effective_date'),last_checked_date=payload.get('last_checked_date'),
                    client=self.server.extraction_client)
            elif self.path == "/api/cards":
                result = store.save_card(payload.get("card"), payload.get("id"))
            elif self.path == "/api/cards/delete":
                store.delete_card(payload.get("id"))
                result = {"ok": True}
            elif self.path == "/api/demo":
                seed_demo(store)
                result = {"ok": True}
            elif self.path == "/api/gmail/accept":
                result = {"id": accept_draft(store, payload.get("message_key"), payload.get("index"), payload.get("card_id"), payload.get("data"))}
            elif self.path == "/api/records":
                result = {"id": store.add_record(payload.get("card_id"), payload.get("kind"), payload.get("data"))}
            elif self.path == "/api/extract":
                result = extract_draft(kind=payload.get("kind"), text=payload.get("text"), url=payload.get("source_url"),
                                       effective_date=payload.get("effective_date"), last_checked_date=payload.get("last_checked_date"),
                                       client=self.server.extraction_client)
            elif self.path == "/api/ask":
                result = which_card(store, amount=payload.get("amount"), category=payload.get("category"),
                                    today=date.today(), state=payload.get("state"), question=payload.get("question"))
            else:
                return self.reply(404, {"error": "Not found"})
            self.reply(200, result)
        except (InputError, ExtractionError) as error:
            self.reply(400, {"error": str(error)})
        except (ValueError, TypeError, KeyError):
            self.reply(400, {"error": "Invalid request"})
        except Exception:
            self.reply(500, {"error": "Request could not be completed"})


def main():
    from config import load_env
    try:
        load_env()
    except ValueError:
        raise SystemExit("Could not load local configuration. Check .env formatting.") from None
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--database", default="data/benefits.sqlite3")
    parser.add_argument("--demo", action="store_true")
    args = parser.parse_args()
    store = Store(args.database)
    if args.demo:
        seed_demo(store)
    server = AppServer(("127.0.0.1", args.port), store)
    print(f"Benefits manager: http://127.0.0.1:{server.server_port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
