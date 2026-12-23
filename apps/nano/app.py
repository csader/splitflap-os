"""Nano (XNO) plugin for Split-Flap Display.

Shows the network's block count from a public Nano node and, when an address
is configured, that account's balance in XNO. Uses the node's JSON-RPC
(https://docs.nano.org/commands/rpc-protocol/); no API key is needed.
"""

import re
from decimal import Decimal

DEFAULT_RPC = 'https://nanoslo.0x.no/proxy'
RAW_PER_XNO = Decimal(10) ** 30
ADDRESS_RE = re.compile(r'^(nano|xrb)_[13][13-9a-km-uw-z]{59}$')


def _rpc(url, payload):
    import json
    import urllib.request
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode(),
        headers={'Content-Type': 'application/json', 'User-Agent': 'SplitFlap/1.0'},
    )
    with urllib.request.urlopen(req, timeout=8) as resp:
        data = json.loads(resp.read().decode())
    if 'error' in data:
        raise ValueError(data['error'])
    return data


def _short_count(n):
    n = int(n)
    if n >= 1_000_000_000:
        return f'{n / 1_000_000_000:.2f}B'
    if n >= 1_000_000:
        return f'{n / 1_000_000:.1f}M'
    if n >= 1_000:
        return f'{n / 1_000:.1f}K'
    return str(n)


def raw_to_xno(raw):
    """Format a raw amount (1 XNO = 10^30 raw) with at most 4 decimals."""
    xno = (Decimal(int(raw)) / RAW_PER_XNO).quantize(Decimal('0.0001'))
    text = format(xno, 'f')
    if '.' in text:
        text = text.rstrip('0').rstrip('.')
    return text


def _fit(cols, *choices):
    """First choice that fits on one row of the display (the last one otherwise)."""
    for text in choices:
        if len(text) <= cols:
            return text
    return choices[-1]


def fetch(settings, format_lines, get_rows, get_cols):
    url = (settings.get('nano_rpc_url') or DEFAULT_RPC).strip()
    account = (settings.get('nano_account') or '').strip().lower()
    rows = get_rows()
    pages = []

    try:
        counts = _rpc(url, {'action': 'block_count'})
        blocks = _short_count(counts['count'])
        if rows == 1:
            pages.append(format_lines(f'XNO {blocks} BLKS'))
        else:
            pages.append(format_lines('NANO NETWORK', f'{blocks} BLOCKS',
                                      f'{_short_count(counts["cemented"])} CONF'))
    except Exception:
        pages.append(format_lines('NANO', 'ERROR', 'API FAIL'))

    if account:
        if not ADDRESS_RE.match(account):
            pages.append(format_lines('NANO WALLET', 'BAD ADDRESS', ''))
        else:
            try:
                bal = _rpc(url, {'action': 'account_balance', 'account': account})
                cols = get_cols()
                amount = raw_to_xno(bal['balance'])
                balance = _fit(cols, f'{amount} XNO', f'{amount.split(".")[0]} XNO', amount)
                pending = int(bal.get('receivable', bal.get('pending', 0)) or 0)
                extra = ''
                if pending:
                    inc = raw_to_xno(pending)
                    extra = _fit(cols, f'+{inc} INCOMING', f'+{inc} IN', f'+{inc.split(".")[0]} IN')
                if rows == 1:
                    pages.append(format_lines(balance))
                else:
                    pages.append(format_lines('NANO WALLET', balance, extra))
            except Exception:
                pages.append(format_lines('NANO WALLET', 'ERROR', 'API FAIL'))

    return pages
