import os
from pathlib import Path
import re
from subprocess import CompletedProcess
import unittest
from unittest.mock import patch
from refresh_selected import PROFILE, LINK, refresh, fetch_profile


class ScholarTest(unittest.TestCase):
    def setUp(self):
        self.page = Path("index.html").read_text(encoding="utf-8")
        self.links = list(LINK.finditer(self.page))
        self.assertTrue(self.links)

    def row(self, key, count="21", profile=PROFILE, cluster="12345"):
        url = f'/scholar?cites={cluster}' if cluster else ''
        return (f'<tr><td><a class="gsc_a_at" href="/citations?citation_for_view={profile}:{key}">Paper</a></td>'
                f'<td><a class="gsc_a_ac gs_ibl" href="{url}">{count}</a></td></tr>')

    def profile(self, target, replacement):
        rows = []
        for link in self.links:
            if link == target:
                rows.append(replacement)
                continue
            count = re.search(r'<strong>([0-9]+)</strong>', link[0])
            cluster = re.search(r'cites=([0-9]+)', link[0])
            rows.append(self.row(link[1], count[1] if count else '', cluster=cluster[1] if cluster else ''))
        return ''.join(rows)

    def test_only_matching_publication_changes(self):
        for target in self.links:
            profile = self.profile(target, self.row(target[1]))
            updated = refresh(self.page, profile, "01 Jan 2027")
            self.assertIn('Cited by <strong>21</strong>', updated)
            self.assertIn('cites=12345"', updated)
            self.assertIn('21 · 01 Jan 2027', updated)
            self.assertEqual(refresh(updated, profile, "02 Jan 2027"), updated)
            self.assertEqual(LINK.sub('', self.page), LINK.sub('', updated))
            for other in self.links:
                if other != target:
                    self.assertIn(other[0], updated)

    def test_bad_or_incomplete_response_is_not_published(self):
        target = next(link for link in self.links if '<strong>' in link[0])
        key = target[1]
        for invalid in ['Verifying...', '', self.row(key, ''), self.row(key, '0'),
                        self.row(key, '', cluster=''), self.row(key, profile='unrelated'),
                        self.row('unknown'), self.row(key, '1x'), self.row(key) * 2,
                        self.row(key) + '<div class="g-recaptcha">']:
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                refresh(self.page, self.profile(target, invalid), "01 Jan 2027")

    @patch.dict(os.environ, {'SERPAPI_KEY': 'test-key'})
    @patch('refresh_selected.subprocess.run')
    def test_provider_requests_real_scholar_html_without_key_in_arguments(self, run):
        run.return_value = CompletedProcess([], 0, b'profile')
        self.assertEqual(fetch_profile(), 'profile')
        self.assertNotIn('test-key', str(run.call_args.args))
        request = run.call_args.kwargs['input'].decode()
        self.assertIn('author_id=' + PROFILE, request)
        self.assertIn('output=html', request)
        self.assertIn('engine=google_scholar_author', request)
