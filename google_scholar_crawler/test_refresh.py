import unittest
from pathlib import Path
from refresh_selected import PROFILE, LINK, refresh


class ScholarTest(unittest.TestCase):
    def setUp(self):
        self.page = Path("index.html").read_text(encoding="utf-8")
        self.links = list(LINK.finditer(self.page))
        self.assertEqual(len(self.links), 4)

    def row(self, key, count="21", profile=PROFILE):
        return (f'<tr><td><a class="gsc_a_at" href="/citations?citation_for_view={profile}:{key}">Paper</a></td>'
                f'<td><a class="gsc_a_ac gs_ibl" href="/scholar?cites=12345">{count}</a></td></tr>')

    def test_only_matching_publication_changes(self):
        for target in self.links:
            updated = refresh(self.page, self.row(target[1]), "01 Jan 2027")
            self.assertIn('Cited by <strong>21</strong>', updated)
            self.assertIn('cites=12345"', updated)
            self.assertEqual(refresh(updated, self.row(target[1]), "02 Jan 2027"), updated)
            for other in self.links:
                if other != target:
                    self.assertIn(other[0], updated)

    def test_bad_response_is_not_published(self):
        key = self.links[1][1]
        for invalid in ['Verifying...', self.row(key, ''), self.row(key, '0'),
                        self.row(key, profile='unrelated'), self.row('unknown')]:
            with self.assertRaises(ValueError):
                refresh(self.page, invalid, "01 Jan 2027")
