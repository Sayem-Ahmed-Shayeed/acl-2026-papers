#!/usr/bin/env python3
"""Download the official PDFs for ACL 2026's accepted main-conference papers."""

import argparse
from collections import defaultdict
from html import escape, unescape
from http.client import HTTPException
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import NamedTemporaryFile
import time
import unicodedata
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import urlopen


CONFERENCE = 'https://2026.aclweb.org/program/accepted_papers/'
ANTHOLOGY = 'https://aclanthology.org'
OUTPUT = Path(__file__).resolve().with_name('acl2026-pdfs')

# These conference-list variants were checked against the Anthology author lists.
TITLE_ALIASES = {
    'A Game-Theoretica Negotiation Framework for Cross-Cultural Consensus': '2026.acl-long.49',
    'VFA: Empoweing Multilingual MLLMs via Vision-Free Adaptation': '2026.acl-long.407',
    'Efficient Test-Time Scaling of Multi-Step Reasoning by Probing Internal States of Large Language Models': '2026.acl-long.536',
    'A Goal Without a Plan Is Just a Wish: Efficient and Effective Global Planner Training for Long-Horizon Agent Task': '2026.acl-long.597',
    'CʜAIRO: Contextual Hierarchical Analogical Induction and Reasoning Optimization for LLMs': '2026.acl-long.1692',
}


def read_page(url):
    with urlopen(url, timeout=45) as response:
        return response.read().decode('utf-8')


def plain_text(markup):
    return ' '.join(unescape(re.sub(r'<[^>]*>', '', markup)).split())


def accepted_titles(html):
    # shortcut: parse the known page templates, switch to an HTML parser if their markup changes.
    section = re.search(r'<section\b[^>]*class="page__content"[^>]*>(.*?)</section>', html, re.S)
    if not section:
        return []
    titles = re.findall(r'<li>\s*<p>\s*<strong>(.*?)</strong>', section[1], re.S)
    return list(dict.fromkeys(filter(None, map(plain_text, titles))))


def anthology_titles(html):
    return {
        paper_id: plain_text(title)
        for paper_id, title in re.findall(
            r'''<strong>\s*<a\b[^>]*\shref=["']?/(2026\.acl-(?:long|short)\.[1-9]\d*)/["']?[^>]*>(.*?)</a>''',
            html, re.S,
        )
    }


def title_key(title):
    return ''.join(c for c in unicodedata.normalize('NFKC', title).casefold() if c.isalnum())


def match_papers(titles, index):
    by_title = defaultdict(list)
    for paper_id, title in index.items():
        by_title[title_key(title)].append(paper_id)
    found, missing = {}, []
    for title in titles:
        candidates = by_title.get(title_key(title), [])
        alias = TITLE_ALIASES.get(title)
        if len(candidates) == 1:
            found[title] = candidates[0]
        elif not candidates and alias in index:
            found[title] = alias
        else:
            missing.append(title)
    return found, missing


def has_pdf_markers(path):
    with path.open('rb') as file:
        if file.read(5) != b'%PDF-':
            return False
        size = file.seek(0, 2)
        file.seek(max(0, size - 1024))
        return file.read().rstrip().endswith(b'%%EOF')


def download_pdf(url, path):
    if path.exists() or path.is_symlink():
        if path.is_file() and has_pdf_markers(path):
            return False
        raise FileExistsError(f'Existing file is not a complete PDF: {path.name}')

    temporary = None
    try:
        with urlopen(url, timeout=45) as response, NamedTemporaryFile(dir=path.parent, delete=False) as file:
            temporary = Path(file.name)
            shutil.copyfileobj(response, file)
        if not has_pdf_markers(temporary):
            raise ValueError('Response was not a complete PDF')
        # Publish atomically without overwriting a file created by another run.
        path.hardlink_to(temporary)
        return True
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def download_papers(output, found, unmatched):
    missing = [(title, '', 'No unambiguous proceedings match') for title in unmatched]
    unique = {paper_id: title for title, paper_id in found.items()}
    saved = skipped = 0
    paused = False
    for number, (paper_id, title) in enumerate(unique.items(), 1):
        url = f'{ANTHOLOGY}/{paper_id}.pdf'
        path = output / f'{paper_id}.pdf'
        if paused and not path.exists() and not path.is_symlink():
            missing.append((title, url, 'Not attempted after the server asked to slow down. Rerun later.'))
            continue
        try:
            if download_pdf(url, path):
                saved += 1
                time.sleep(0.5)
            else:
                skipped += 1
        except HTTPError as error:
            paused = error.code in (429, 503)
            missing.append((title, url, f'Anthology returned HTTP {error.code}'))
            error.close()
            if paused:
                print(f'Anthology returned HTTP {error.code}. Stopping new requests. Rerun later.', flush=True)
            else:
                time.sleep(0.5)
        except (URLError, HTTPException, TimeoutError, ValueError, FileExistsError) as error:
            missing.append((title, url, str(error)))
            time.sleep(0.5)
        if number % 25 == 0:
            print(f'Checked {number}/{len(unique)}: {saved} downloaded, {skipped} already present', flush=True)
    return saved, skipped, missing


def write_checklist(path, missing):
    rows = []
    for title, url, reason in missing:
        search = 'https://www.google.com/search?' + urlencode({'q': f'"{title}" PDF'})
        official = f' · <a href="{escape(url)}">Retry official PDF</a>' if url else ''
        rows.append(f'<li>{escape(title)} — {escape(reason)} · '
                    f'<a href="{escape(search)}">Search for PDF</a>{official}</li>')
    page = ('<!doctype html>\n<html lang="en"><meta charset="utf-8">\n'
            '<title>ACL 2026 missing PDFs</title>\n<h1>ACL 2026 missing PDFs</h1>\n'
            f'<p>{len(missing)} PDFs to check. Use the official PDF when available.</p>\n'
            '<ol>\n' + '\n'.join(rows) + '\n</ol>\n</html>\n')
    with NamedTemporaryFile(dir=path.parent, mode='w', encoding='utf-8', delete=False) as file:
        temporary = Path(file.name)
        try:
            file.write(page)
            file.close()
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)


def open_in_chrome(path):
    for name in ('google-chrome', 'google-chrome-stable', 'chromium', 'chromium-browser'):
        browser = shutil.which(name)
        if browser:
            subprocess.Popen([browser, '--new-window', path.as_uri()], start_new_session=True,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return
    print('Chrome or Chromium not found. Open the checklist manually.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=OUTPUT, help='directory for PDFs and the checklist')
    parser.add_argument('--check', action='store_true', help='count title matches without downloading PDFs')
    parser.add_argument('--no-browser', action='store_true', help='write the checklist without opening Chrome')
    args = parser.parse_args()

    titles = accepted_titles(read_page(CONFERENCE))
    index = {}
    for track in ('long', 'short'):
        entries = anthology_titles(read_page(f'{ANTHOLOGY}/volumes/2026.acl-{track}/'))
        if not entries:
            raise ValueError(f'No papers found in the Anthology {track}-paper volume')
        index.update(entries)
    found, unmatched = match_papers(titles, index)
    if not found:
        raise ValueError('No accepted titles matched the Anthology. Check the source pages.')
    print(f'{len(titles)} unique listed titles, {len(found)} matched '
          f'({len(set(found.values()))} unique PDFs), {len(unmatched)} unmatched.', flush=True)
    if args.check:
        for title in unmatched:
            print(f'Unmatched: {title}')
        return int(bool(unmatched))

    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    saved, skipped, missing = download_papers(output, found, unmatched)
    checklist = output / 'acl2026-missing.html'
    write_checklist(checklist, missing)
    print(f'Downloaded {saved}, already present {skipped}, missing {len(missing)}. Output: {output}')
    if missing:
        print(f'Checklist: {checklist}', flush=True)
        if not args.no_browser:
            open_in_chrome(checklist)
    return int(bool(missing))


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (OSError, HTTPException, ValueError) as error:
        raise SystemExit(f'ACL downloader: {error}') from None
    except KeyboardInterrupt:
        raise SystemExit('Interrupted. Rerun to resume.') from None
