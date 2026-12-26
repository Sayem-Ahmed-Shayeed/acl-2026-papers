import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

from download_acl2026 import (
    accepted_titles,
    anthology_titles,
    download_papers,
    download_pdf,
    match_papers,
    write_checklist,
)


PDF = b"%PDF-1.7\nExample PDF response\n%%EOF\n"


class DownloadTests(unittest.TestCase):
    def test_matches_conference_titles_to_unambiguous_paper_ids(self):
        conference = '''<strong>Navigation</strong>
        <section class="page__content" itemprop="text"><ul>
        <li><p><strong>A &amp; <em>B</em> – Evaluation</strong><br /><em>Authors</em></p></li>
        <li><p><strong>A &amp; <em>B</em> – Evaluation</strong></p></li>
        <li><p><strong>VFA: Empoweing Multilingual MLLMs via Vision-Free Adaptation</strong></p></li>
        <li><p><strong>Ambiguous</strong></p></li>
        <li><p><strong>Not published</strong></p></li>
        </ul></section>'''
        anthology = '''<strong><a href=/2026.acl-long.0/>Volume</a></strong>
        <strong><a class=align-middle href=/2026.acl-long.1/>A &amp; B: <span>Evaluation</span></a></strong>
        <strong><a href="/2026.acl-long.407/">VFA: Empowering Multilingual MLLMs via Vision-Free Adaptation</a></strong>
        <strong><a href=/2026.acl-long.2/>Ambiguous</a></strong>
        <strong><a href=/2026.acl-short.8/>Ambiguous</a></strong>'''
        titles = accepted_titles(conference)
        index = anthology_titles(anthology)
        self.assertEqual(len(titles), 4)
        self.assertNotIn('2026.acl-long.0', index)
        found, missing = match_papers(titles, index)
        self.assertEqual(found, {
            'A & B – Evaluation': '2026.acl-long.1',
            'VFA: Empoweing Multilingual MLLMs via Vision-Free Adaptation': '2026.acl-long.407',
        })
        self.assertEqual(missing, ['Ambiguous', 'Not published'])
        self.assertEqual(match_papers(titles, {})[0], {})

    def test_valid_pdf_is_saved_and_skipped_on_rerun(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'paper.pdf'
            with patch('download_acl2026.urlopen', return_value=io.BytesIO(PDF)):
                self.assertTrue(download_pdf('https://example.org/paper.pdf', path))
            with patch('download_acl2026.urlopen', side_effect=AssertionError('unexpected request')):
                self.assertFalse(download_pdf('https://example.org/paper.pdf', path))
            self.assertEqual(path.read_bytes(), PDF)
            self.assertEqual(list(Path(folder).iterdir()), [path])

    def test_html_and_truncated_pdfs_do_not_leave_files(self):
        for body in (b'<html>Not found</html>', b'%PDF-1.7\ntruncated'):
            with self.subTest(body=body), tempfile.TemporaryDirectory() as folder:
                path = Path(folder) / 'paper.pdf'
                with patch('download_acl2026.urlopen', return_value=io.BytesIO(body)):
                    with self.assertRaises(ValueError):
                        download_pdf('https://example.org/paper.pdf', path)
                self.assertEqual(list(Path(folder).iterdir()), [])

    def test_invalid_existing_file_is_not_overwritten(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'paper.pdf'
            path.write_bytes(b'keep me')
            with patch('download_acl2026.urlopen', side_effect=AssertionError('unexpected request')):
                with self.assertRaises(FileExistsError):
                    download_pdf('https://example.org/paper.pdf', path)
            self.assertEqual(path.read_bytes(), b'keep me')

    def test_rate_limit_stops_later_downloads(self):
        with tempfile.TemporaryDirectory() as folder:
            rate_limit = HTTPError('https://aclanthology.org/2026.acl-long.1.pdf', 429,
                                   'Too Many Requests', {}, None)
            with patch('download_acl2026.urlopen', side_effect=[rate_limit]) as request:
                saved, skipped, missing = download_papers(
                    Path(folder), {'First': '2026.acl-long.1', 'Second': '2026.acl-long.2'}, []
                )
            self.assertEqual(request.call_count, 1)
            self.assertEqual((saved, skipped), (0, 0))
            self.assertEqual([title for title, _, _ in missing], ['First', 'Second'])

    def test_checklist_escapes_titles_and_links_to_search(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'missing.html'
            write_checklist(path, [('A <example> & B', '', 'No proceedings match')])
            report = path.read_text(encoding='utf-8')
            self.assertIn('A &lt;example&gt; &amp; B', report)
            self.assertIn('https://www.google.com/search?q=%22A+%3Cexample%3E+%26+B%22+PDF', report)
            self.assertNotIn('<example>', report)
