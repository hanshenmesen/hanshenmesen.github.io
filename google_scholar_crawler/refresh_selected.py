"""Refresh only the Scholar links in Selected research. Run from the repository root."""
from datetime import datetime
from html.parser import HTMLParser
import os
from pathlib import Path
import re
import subprocess
from urllib.parse import parse_qs, urlencode, urlsplit
from zoneinfo import ZoneInfo

PROFILE = 'Ep1bwMsAAAAJ'
URL = f'https://scholar.google.com/citations?user={PROFILE}&hl=en&pagesize=100'
LINK = re.compile(r'<a class="scholar-citation" data-scholar-id="([\w-]+)" [^>]+>(<svg .*?</svg>).*?</a>')


class ScholarRows(HTMLParser):
    """Keep explicit blank citation cells distinct from incomplete or invalid rows."""

    def __init__(self):
        super().__init__()
        self.rows = {}
        self.paper = None
        self.citation = None

    def handle_starttag(self, tag, attrs):
        if tag == 'tr':
            self.paper = None
        if tag != 'a':
            return
        attrs = dict(attrs)
        classes = attrs.get('class', '').split()
        url = urlsplit(attrs.get('href', ''))
        params = parse_qs(url.query)
        if 'gsc_a_at' in classes:
            key = params.get('citation_for_view', [''])[0]
            if key.startswith(PROFILE + ':'):
                self.paper = key.split(':', 1)[1]
        if self.paper and 'gsc_a_ac' in classes:
            self.citation = url, params.get('cites', [''])[0], []

    def handle_data(self, text):
        if self.citation is not None:
            self.citation[2].append(text)

    def handle_endtag(self, tag):
        if tag == 'a' and self.citation is not None:
            url, cluster, parts = self.citation
            self.citation = None
            count = ''.join(parts).strip().replace(',', '')
            if self.paper in self.rows:
                raise ValueError('Duplicate Scholar ID')
            if not count and not url.geturl():
                self.rows[self.paper] = None
            elif (url.hostname in (None, 'scholar.google.com') and url.path == '/scholar'
                  and re.fullmatch('[0-9]+', cluster) and re.fullmatch('[1-9][0-9]*', count)):
                self.rows[self.paper] = (int(count), cluster)
        if tag == 'tr':
            self.paper = self.citation = None


def refresh(page, profile, date):
    if 'g-recaptcha' in profile or 'id="captcha-form"' in profile:
        raise ValueError('Scholar verification required')
    parser = ScholarRows()
    parser.feed(profile)
    parser.close()
    start = page.index('id="research"')
    end = page.index('</section>', start)
    selected = page[start:end]
    keys = [m[1] for m in LINK.finditer(selected)]
    if not keys or len(set(keys)) != len(keys) or len(keys) != page.count('data-scholar-id='):
        raise ValueError('Unexpected Selected research markup')
    if not set(keys).issubset(parser.rows):
        raise ValueError('Incomplete Scholar response. Keeping previous counts.')

    def update(link):
        key, icon = link.groups()
        row = parser.rows[key]
        if row is None:
            if f'citation_for_view={PROFILE}:{key}"' not in link[0] or '<strong>' in link[0]:
                raise ValueError(f'Missing previous count for {key}')
            print(f'{key}: no citation count displayed')
            return link[0]
        count, cluster = row
        print(f'{key}: {count} citations')
        if f'cites={cluster}"' in link[0] and f'<strong>{count}</strong>' in link[0]:
            return link[0]
        tooltip = f'Google Scholar · Cited by {count} · {date}'
        return (f'<a class="scholar-citation" data-scholar-id="{key}" '
                f'href="https://scholar.google.com/scholar?oi=bibs&amp;hl=en&amp;oe=ASCII&amp;cites={cluster}" '
                f'target="_blank" rel="noopener noreferrer" title="{tooltip}" aria-label="{tooltip}">'
                f'{icon}Cited by <strong>{count}</strong> <span aria-hidden="true">↗</span></a>')

    return page[:start] + LINK.sub(update, selected) + page[end:]


def fetch_profile():
    # The optional provider returns the original Scholar HTML, parsed identically.
    key = os.environ.get('SERPAPI_KEY')
    url = URL
    if key:
        url = 'https://serpapi.com/search.html?' + urlencode({
            'engine': 'google_scholar_author', 'author_id': PROFILE, 'hl': 'en',
            'num': 100, 'output': 'html', 'api_key': key,
        })
    print('Source: Google Scholar' + (' via SerpApi' if key else ' (direct)'))
    # Pass the URL via stdin so that credentials stay out of process arguments.
    result = subprocess.run(
        ['curl', '-fsS', '--max-time', '30', '--config', '-'],
        input=f'url = "{url}"\n'.encode(), stdout=subprocess.PIPE,
    )
    result.check_returncode()
    return result.stdout.decode('utf-8', errors='replace')


if __name__ == '__main__':
    path = Path('index.html')
    html = fetch_profile()
    stamp = datetime.now(ZoneInfo('Asia/Shanghai')).strftime('%d %b %Y')
    source = path.read_text(encoding='utf-8')
    updated = refresh(source, html, stamp)
    if source != updated:
        path.write_text(updated, encoding='utf-8')
