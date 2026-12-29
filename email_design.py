"""Email-client-friendly presentation of the canonical plain-text digest."""
from html import escape


def render_email(body):
    """Keep every line of evidence; escape all source text before adding markup."""
    sections = []
    rows = []
    title = "This week in benefits"
    def flush():
        if rows:
            sections.append('<table aria-label="Benefit details" width="100%" cellspacing="0" cellpadding="0" style="border-collapse:separate;border-spacing:0;border:1px solid #e5e5e5;border-radius:12px;overflow:hidden;margin:12px 0 24px">' + ''.join(rows) + '</table>')
            rows.clear()
    for line in body.splitlines():
        # The plain-text digest indents details; the table layout does not need it.
        line = line.strip()
        if not line:
            flush()
            continue
        text = escape(line)
        if line in {"CASH-BACK COMPARISON", "OFFERS & SOURCE RECORDS"}:
            flush()
            sections.append(f'<h2 style="font-size:19px;color:#171717;margin:28px 0 12px">{escape(line.title())}</h2>')
        elif line == "EXPIRING WITHIN SEVEN DAYS" or line.startswith("Review:"):
            rows.append(f'<tr><td colspan="2" style="padding:12px;background:#fff2d7;color:#704400;border-bottom:1px solid #e5e5e5;font-weight:bold">{text}</td></tr>')
        elif ': ' in line:
            label, value = line.split(': ', 1)
            value_html = escape(value)
            if label == 'Source' and value.startswith('https://'):
                value_html = f'<a href="{escape(value, quote=True)}" style="color:#171717;word-break:break-all">{value_html}</a>'
            rows.append(f'<tr><th scope="row" align="left" valign="top" style="width:34%;padding:12px;background:#f5f5f5;border-bottom:1px solid #e5e5e5;font-size:13px">{escape(label)}</th><td style="padding:12px;border-bottom:1px solid #e5e5e5;overflow-wrap:anywhere">{value_html}</td></tr>')
        else:
            rows.append(f'<tr><td colspan="2" style="padding:12px;border-bottom:1px solid #e5e5e5;line-height:1.6">{text}</td></tr>')
    flush()
    return '''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Weekly benefits digest</title></head>
<body style="margin:0;background:#fafafa;color:#171717;font-family:-apple-system,BlinkMacSystemFont,Segoe UI,Arial,sans-serif;font-size:14px">
<table role="presentation" width="100%" cellspacing="0" cellpadding="0"><tr><td align="center" style="padding:24px 12px">
<table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="max-width:680px;background:#ffffff;border:1px solid #e5e5e5;border-radius:16px;overflow:hidden">
<tr><td style="background:#262626;padding:32px;color:#ffffff"><p style="font-size:12px;letter-spacing:2px;color:#d4d4d4;margin:0 0 12px">BENEFITS MANAGER / WEEKLY BRIEF</p><h1 style="font-size:28px;letter-spacing:-0.7px;font-weight:600;margin:0">''' + title + '''</h1><p style="line-height:1.6;margin-bottom:0;color:#d4d4d4">Your reward comparisons, offer deadlines, and source checks in one place.</p></td></tr>
<tr><td style="padding:12px 24px">''' + ''.join(sections) + '''</td></tr>
<tr><td style="padding:20px 24px;background:#f5f5f5;font-size:12px;line-height:1.6;color:#737373">Reward ranges are calculated in code. Review category coding, caps, and activation before purchase. Offers are tracked separately from reward estimates.</td></tr>
</table></td></tr></table></body></html>'''
