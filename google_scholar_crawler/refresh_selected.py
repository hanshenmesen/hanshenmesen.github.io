"""Refresh only the Scholar links in Selected research. Run from the repository root."""
from datetime import datetime
from html.parser import HTMLParser
from pathlib import Path
import re
import subprocess
from urllib.parse import parse_qs, urlsplit
from zoneinfo import ZoneInfo

PROFILE = 'Ep1bwMsAAAAJ'
URL = f'https://scholar.google.com/citations?user={PROFILE}&hl=en&pagesize=100'
LINK = re.compile(r'<a class="scholar-citation" data-scholar-id="([\w-]+)" [^>]+>(<svg .*?</svg>).*?</a>')


class ScholarRows(HTMLParser):
    """Associate a count and citation cluster with the profile's stable publication ID."""
    def __init__(self):
        super().__init__()
        self.rows = {}
        self.paper = None
        self.cluster = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        classes = attrs.get('class', '').split()
        if tag == 'tr':
            self.paper = None
        if tag != 'a':
            return
        url = urlsplit(attrs.get('href', ''))
        params = parse_qs(url.query)
        if 'gsc_a_at' in classes:
            key = params.get('citation_for_view', [''])[0]
            if key.startswith(PROFILE + ':'):
                self.paper = key.split(':')[1]
        if self.paper and 'gsc_a_ac' in classes and url.path == '/scholar':
            value = params.get('cites', [''])[0]
            if re.fullmatch('[0-9]+', value):
                self.cluster = value

    def handle_data(self, text):
        count = text.strip().replace(',', '')
        if self.paper and self.cluster and re.fullmatch('[1-9][0-9]*', count):
            self.rows[self.paper] = (int(count), self.cluster)

    def handle_endtag(self, tag):
        if tag == 'a':
            self.cluster = None
        if tag == 'tr':
            self.paper = None


def refresh(page, profile, date):
    parser = ScholarRows()
    parser.feed(profile)
    matched = set()

    def update(link):
        key, icon = link.groups()
        if key not in parser.rows:
            return link[0]
        matched.add(key)
        count, cluster = parser.rows[key]
        print(f'{key}: {count} citations')
        if f'cites={cluster}"' in link[0] and f'<strong>{count}</strong>' in link[0]:
            return link[0]
        tooltip = f'Google Scholar · Cited by {count} · {date}'
        return (f'<a class="scholar-citation" data-scholar-id="{key}" '
                f'href="https://scholar.google.com/scholar?oi=bibs&amp;hl=en&amp;oe=ASCII&amp;cites={cluster}" '
                f'target="_blank" rel="noopener noreferrer" title="{tooltip}" aria-label="{tooltip}">'
                f'{icon}Cited by <strong>{count}</strong> <span aria-hidden="true">↗</span></a>')

    result = LINK.sub(update, page)
    if not matched:
        raise ValueError('No selected papers with usable counts. Keeping the previous page.')
    return result


if __name__ == '__main__':
    path = Path('index.html')
    html = subprocess.check_output(['curl', '-fsSL', '--max-time', '30', URL]).decode('utf-8', errors='replace')
    stamp = datetime.now(ZoneInfo('Asia/Shanghai')).strftime('%d %b %Y')
    source = path.read_text(encoding='utf-8')
    updated = refresh(source, html, stamp)
    if source != updated:
        path.write_text(updated, encoding='utf-8')
