"""Helpers shared by the state enrollment fetchers (tools/state_enrollment/fetch_<st>.py)."""
import html.parser, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from common import RAW  # noqa: E402

def raw(st, name):
    """Cache path for a state's raw download: data/raw/state_enrollment/<ST>/<name>."""
    p = os.path.join(RAW, 'state_enrollment', st, name)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    return p


class _Tables(html.parser.HTMLParser):
    def __init__(self):
        super().__init__(); self.tables, self.row, self.cell = [], None, None
    def handle_starttag(self, tag, attrs):
        if tag == 'table': self.tables.append([])
        elif tag == 'tr' and self.tables: self.row = []; self.tables[-1].append(self.row)
        elif tag in ('td', 'th') and self.row is not None: self.cell = []
    def handle_endtag(self, tag):
        if tag in ('td', 'th') and self.cell is not None:
            self.row.append(' '.join(''.join(self.cell).split())); self.cell = None
    def handle_data(self, data):
        if self.cell is not None: self.cell.append(data)


def html_tables(text):
    """Every <table> in an HTML page as a list of rows (lists of cell text). Parses only; runs nothing."""
    p = _Tables(); p.feed(text)
    return p.tables


def post(url, data, dest=None, refresh=False, headers=None):
    """POST form data (a list of (name, value) pairs) and return the body, cached at dest like common.get."""
    import urllib.parse, urllib.request
    from common import UA
    if dest and os.path.exists(dest) and not refresh:
        with open(dest, 'rb') as f:
            return f.read()
    req = urllib.request.Request(url, data=urllib.parse.urlencode(data).encode(),
                                 headers={'User-Agent': UA, **(headers or {})})
    with urllib.request.urlopen(req, timeout=300) as r:
        body = r.read()
    if dest:
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        with open(dest, 'wb') as f:
            f.write(body)
    return body


class AspNetForm:
    """A cookie session for an ASP.NET WebForms report page (__VIEWSTATE postbacks), sent with the project's own
    User-Agent. Returns raw bytes; reads only the form's hidden fields from what it receives."""

    def __init__(self, url):
        import http.cookiejar, urllib.request
        self.url, self.fields = url, {}
        self.op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        self.page = self._send(None)

    def _send(self, data):
        import re, urllib.parse, urllib.request
        from common import UA
        body = urllib.parse.urlencode(data).encode() if data is not None else None
        req = urllib.request.Request(self.url, data=body, headers={'User-Agent': UA, 'Referer': self.url})
        with self.op.open(req, timeout=600) as r:
            b, self.headers = r.read(), r.headers
        if b'Request Rejected' in b[:2000]:
            raise RuntimeError(f'{self.url} refused the request ("Request Rejected")')
        if 'attachment' not in (self.headers.get('Content-Disposition') or ''):
            s = b.decode('utf-8', 'replace')
            self.fields = dict(re.findall(r'<input type="hidden" name="([^"]+)" id="[^"]*" value="([^"]*)"', s))
        return b

    def post(self, values, event_target=''):
        return self._send({**self.fields, '__EVENTTARGET': event_target, '__EVENTARGUMENT': '', **values})
