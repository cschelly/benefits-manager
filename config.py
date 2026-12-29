"""Read local configuration as data, never as executable shell code."""

import os
from pathlib import Path


KEYS = frozenset({
    "GMAIL_IMPORT_USERNAME", "GMAIL_IMPORT_SECRET",
    "ANTHROPIC_API_KEY", "ANTHROPIC_MODEL", "SMTP_HOST", "SMTP_PORT",
    "SMTP_USERNAME", "SMTP_SECRET", "DIGEST_FROM", "DIGEST_TO", "DIGEST_TIMEZONE",
    "DIGEST_ENABLED",
})


def load_env(path=None, environ=None):
    """Load supported keys without overriding exported variables or logging values.

    Supports blank lines, comments, KEY=value and matching outer quotes.
    Values are literal: no interpolation, escapes, or command substitution.
    Validate the whole file before changing the environment.
    """
    target = os.environ if environ is None else environ
    path = Path(path) if path is not None else Path(__file__).with_name(".env")
    try:
        content = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return
    except (OSError, UnicodeError):
        raise ValueError("Could not read local configuration") from None
    parsed = {}
    for line in content.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        key, separator, value = line.partition("=")
        key, value = key.strip(), value.strip()
        if not separator or key not in KEYS or key in parsed or "\x00" in value:
            raise ValueError("Invalid local configuration")
        if value[:1] in {"'", '"'}:
            if len(value) < 2 or value[-1] != value[0]:
                raise ValueError("Invalid local configuration")
            value = value[1:-1]
        parsed[key] = value
    for key, value in parsed.items():
        target.setdefault(key, value)
