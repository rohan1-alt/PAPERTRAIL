# Papertrail

**Find the revisions that matter in a research paper, assignment or report.** Compare two drafts, review changes one by one, and save a standalone report. Runs locally with Python 3.12, FastAPI and a bundled React interface.

![Papertrail document upload workspace](docs/workspace.png)

## Start in a few minutes

Install Python 3.12 and extract the entire project. Internet access is needed for the initial dependency installation. The built UI is included. No Node.js, API key, database or model download is needed to use it.

**Windows** — Double-click **START-WINDOWS.bat**. It creates a local virtual environment on first launch and opens [Papertrail](http://127.0.0.1:8000). Keep the terminal open. Press Ctrl+C to stop. If the browser stays closed, open the link manually.

**macOS or Linux** — From the folder containing this README, run

~~~bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python run.py
~~~

**Manual Windows setup** — In PowerShell, use

~~~powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe run.py
~~~

If port 8000 is occupied, run the environment's Python with `-m uvicorn app:app --port 8010` and open http://127.0.0.1:8010. After changing requirements, reinstall them manually.

## A two-minute walkthrough

1. Click **Try sample comparison**. This runs the actual comparison engine on two synthetic Word documents in examples/.
2. Open **Numbers**. The example AUC rises from 0.590 to 0.645, a difference of +0.055. Recall changes from 62% to 71%, a gain of nine percentage points.
3. Check **References** for the removed citation and bibliography entry. Open **Figures** to inspect both charts.
4. Mark individual changes reviewed and select **Only unreviewed**. A change can carry several tags, so filter counts overlap.
5. Save the entire review as a portable HTML file or JSON. For a PDF, use **Print / PDF** and select **Save as PDF**. All exports include review status and all changes, regardless of filters. Save before leaving the review.

![Side-by-side highlights and review checklist](docs/review.png)

## What the engine compares

| Input | Content and presentation | Coverage boundaries |
| --- | --- | --- |
| Searchable PDF | PyMuPDF text blocks, page numbers, font, size, color, detected ruled tables and embedded raster images | No OCR or vector chart interpretation. Columns and line wrapping can change block boundaries. |
| Word DOCX | Body paragraphs, style names, selected direct font attributes, alignment, top-level table rows and inline pictures | Accept tracked edits first. Headers, footers, notes, floating objects and nested layouts may be skipped. Convert legacy DOC files to DOCX. |
| UTF-8 LaTeX | Paragraphs, section commands, common emphasis commands, simple tabular rows, captions, graphics paths, cite keys and inline bibitems | Source only. No compilation, macro expansion or access to external images, included files or BibTeX databases. |

### How to interpret a change

- The extractor normalizes whitespace. Exact matches are reserved first, including repeated passages. Moving an unchanged block generally produces no alert.
- RapidFuzz ranks remaining blocks of the same category with numerical values masked. A greedy one-to-one match uses a similarity cutoff of 47 out of 100 and favors nearby positions on ties. Substantial rewrites can appear as a removal and addition. Similar passages and rows can be paired incorrectly.
- A longest-common-subsequence comparison highlights changed tokens. Signed decimals, percentages and scientific notation are compared in matched text and table rows. A single simple replacement can also show a signed difference. Dates and section numbers can trigger alerts. Check the units yourself.
- Reference checks recognize common English bibliography headings, bracketed numerical citations and selected LaTeX citation commands. Renumbering can trigger false positives. The engine cannot verify whether a source supports a claim.
- Image fingerprints and thumbnails help identify replacements. Changes in encoding may trigger alerts. The engine cannot read values off a chart. Table comparison is row-based. Styling checks compare extracted attributes within the same format and can miss shifts in emphasis or layout.
- Review prompts use deterministic rules, including a negation check. They suggest where to investigate. They cannot establish factual correctness or statistical significance.

## Local operation and limits

The browser sends files to the FastAPI process on your computer. There are no external analysis requests or saved comparison history. Multipart handling can use temporary disk storage. Exported reports contain source excerpts, filenames and sometimes images. Handle them like your originals.

Use trusted inputs on localhost. Each upload is limited to 12 MiB. Limits per document include 100 PDF pages, 60 images, 1,500 blocks, 350,000 extracted characters and 30,000 characters per block. Expanded DOCX archives are limited to 50 MB and 2,000 entries. Split long files into corresponding sections.

## Development

| Path | Responsibility |
| --- | --- |
| app.py | FastAPI routes and static assets |
| extract.py | Document readers and normalized blocks |
| compare.py | Alignment, token diffs and review rules |
| web/main.jsx | React source |
| static/ | HTML, editable CSS and compiled JavaScript |
| tests/ | API, extractor and browser checks |

Activate your virtual environment first. Run the following from the repository root.

~~~bash
python -m pip install -r requirements-dev.txt
python -m pytest -q
~~~

To edit the React interface use Node.js 24. Run `npm ci` and `npm run build` inside web/. Commit the updated static/app.js with JSX changes.

For end-to-end testing install Playwright with `python -m pip install playwright`, then run `python -m playwright install chromium`. Start `python -m uvicorn app:app --port 8741` and run `python tests/browser.py` in a second activated terminal. Set CAPTURE=1 to refresh README screenshots. GitHub Actions runs the suite on pushes and pull requests.

### Local API

~~~bash
curl -F "original=@examples/Original.docx" -F "revised=@examples/Revised.docx" http://127.0.0.1:8000/api/compare
~~~

The response includes files, block counts, warnings and changes. Each change contains a stable ID within that response, source locations, before and after data, highlighted spans, tags and review guidance. GET /api/demo returns the example comparison. GET /api/health checks availability.

## Publish on GitHub

Create an empty repository named PAPERTRAIL. From the extracted project folder, run the following after replacing YOUR_USERNAME. Commit the folder contents including .github, LICENSE and static/app.js.

~~~bash
git init -b main
git add .
git commit -m "Build Papertrail local document comparison and revision reports"
git remote add origin https://github.com/YOUR_USERNAME/PAPERTRAIL.git
git push -u origin main
~~~

GitHub Pages alone cannot run the Python backend.

## License

[GNU AGPL v3](LICENSE). Bundled browser dependency notices are in [THIRD_PARTY_NOTICES.txt](THIRD_PARTY_NOTICES.txt). See [CONTRIBUTING.md](CONTRIBUTING.md) and [SECURITY.md](SECURITY.md).
