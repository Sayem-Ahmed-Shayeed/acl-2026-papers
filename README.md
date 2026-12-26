# ACL 2026 Paper Downloader

Download official PDFs for ACL 2026 accepted main-conference long and short papers. The downloader matches the conference’s accepted titles to ACL Anthology records. This repository contains the downloader and tests, not the PDFs.

## Browse the papers

- [ACL 2026 accepted papers](https://2026.aclweb.org/program/accepted_papers/)
- [ACL Anthology: long papers](https://aclanthology.org/volumes/2026.acl-long/)
- [ACL Anthology: short papers](https://aclanthology.org/volumes/2026.acl-short/)

Use the Anthology volume pages to browse papers and download individual PDFs without running the script. Workshops and other proceedings volumes are outside the downloader’s scope.

## Download

Requires Python 3.8+ and internet access. No Python packages are needed. Run these commands from the repository root:

```sh
# Check title matches against live sources without downloading PDFs.
python3 download_acl2026.py --check

# Download to the generated acl2026-pdfs directory without opening a browser.
python3 download_acl2026.py --no-browser
```

Use `--output` to choose another directory. Allow several gigabytes for a full download. Rerun with the same output directory to resume. The script skips existing files that pass basic PDF header and end-marker checks. It does not overwrite incomplete files. If it reports one, move that file aside before rerunning.

The downloader writes `acl2026-missing.html` in the output directory. Review it for unmatched titles and failed or deferred downloads. If the Anthology returns HTTP 429 or 503, the script stops new PDF requests. Wait before rerunning. `--check` checks title matching only, not whether local files are present.

## Tests

```sh
python3 -m unittest -v
```

The tests run offline.
